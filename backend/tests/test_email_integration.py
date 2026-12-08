from datetime import timedelta
import logging
import re
import smtplib
from urllib.parse import unquote

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings, get_settings
from app.core.dependencies import reset_rate_limits
from app.core.security import hash_opaque_token
from app.database.models import utc_now
from app.services import email_service
from tests.conftest import get_test_sync_db


def _extract_query_token(text_body: str) -> str:
    match = re.search(r"token=([A-Za-z0-9._~%-]+)", text_body)
    assert match is not None, f"Token not found in body:\n{text_body}"
    return unquote(match.group(1))


def test_smtp_configuration_validation():
    missing_host = Settings(EMAIL_PROVIDER="smtp", SMTP_HOST="")
    ok, errors = email_service.validate_smtp_configuration(missing_host)
    assert ok is False
    assert any("SMTP_HOST" in err for err in errors)

    bad_port = Settings(EMAIL_PROVIDER="smtp", SMTP_HOST="smtp.example.com", SMTP_PORT=70000)
    ok_port, errors_port = email_service.validate_smtp_configuration(bad_port)
    assert ok_port is False
    assert any("SMTP_PORT" in err for err in errors_port)

    gmail_missing_creds = Settings(
        EMAIL_PROVIDER="smtp",
        SMTP_HOST="smtp.gmail.com",
        SMTP_PORT=587,
        SMTP_USERNAME="user@gmail.com",
        SMTP_PASSWORD="",
    )
    ok_gmail, errors_gmail = email_service.validate_smtp_configuration(gmail_missing_creds)
    assert ok_gmail is False
    assert any("SMTP_PASSWORD" in err for err in errors_gmail)

    valid_gmail = Settings(
        ENVIRONMENT="production",
        DEBUG=False,
        SECRET_KEY="x" * 48,
        MONGODB_URL="mongodb+srv://u:p@cluster.example.mongodb.net/?retryWrites=true&w=majority",
        CORS_ORIGINS="https://app.example.com",
        EMAIL_PROVIDER="smtp",
        SMTP_HOST="smtp.gmail.com",
        SMTP_PORT=587,
        SMTP_USERNAME="briefready@gmail.com",
        SMTP_PASSWORD="abcdefghijklmnop",
        SMTP_FROM_EMAIL="briefready@gmail.com",
        SMTP_FROM_NAME="BriefReady",
        SMTP_STARTTLS=True,
        FRONTEND_APP_URL="http://app.example.com",
    )
    ok_valid, errors_valid = email_service.validate_smtp_configuration(valid_gmail)
    assert ok_valid is True, errors_valid
    assert errors_valid == []
    valid_gmail.validate_runtime_settings()
    assert valid_gmail.effective_frontend_base_url == "https://app.example.com"


def test_successful_smtp_starttls_connection_and_templates(monkeypatch: pytest.MonkeyPatch):
    captured: dict[str, object] = {"events": [], "messages": []}

    class FakeSMTP:
        def __init__(self, host: str, port: int, timeout: int = 15):
            captured["host"] = host
            captured["port"] = port
            captured["timeout"] = timeout

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def ehlo(self):
            captured["events"].append("ehlo")

        def starttls(self, context=None):
            captured["events"].append("starttls")
            captured["tls_context"] = context

        def login(self, username: str, password: str):
            captured["events"].append("login")
            captured["username"] = username
            captured["password"] = password

        def send_message(self, mime):
            captured["events"].append("send_message")
            captured["messages"].append(mime)

    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("EMAIL_PROVIDER", "smtp")
    monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USERNAME", "sender@gmail.com")
    monkeypatch.setenv("SMTP_PASSWORD", "app-pass-16-chars")
    monkeypatch.setenv("SMTP_FROM_EMAIL", "sender@gmail.com")
    monkeypatch.setenv("SMTP_FROM_NAME", "BriefReady Mailer")
    monkeypatch.setenv("SMTP_STARTTLS", "true")
    monkeypatch.setenv("SMTP_TIMEOUT_SECONDS", "12")
    get_settings.cache_clear()
    try:
        monkeypatch.setattr(email_service.smtplib, "SMTP", FakeSMTP)
        sent = email_service.send_welcome_email(
            "alice@example.com",
            "Alice Wonderland",
            role="Freelancer",
            workspace_name="Wonderland Studio",
        )
        assert sent is True
        assert captured["host"] == "smtp.gmail.com"
        assert captured["port"] == 587
        assert captured["timeout"] == 12
        assert captured["events"] == ["ehlo", "starttls", "ehlo", "login", "send_message"]
        assert captured["username"] == "sender@gmail.com"
        assert captured["tls_context"] is not None
        mime = captured["messages"][0]
        assert "BriefReady Mailer <sender@gmail.com>" in mime["From"]
        assert mime["To"] == "alice@example.com"
        assert mime["Subject"] == "Welcome to BriefReady"
        html_part = mime.get_body(preferencelist=("html",))
        text_part = mime.get_body(preferencelist=("plain",))
        assert html_part is not None and "Alice Wonderland" in html_part.get_content()
        assert text_part is not None and "Wonderland Studio" in text_part.get_content()
    finally:
        monkeypatch.setenv("ENVIRONMENT", "test")
        monkeypatch.setenv("EMAIL_PROVIDER", "console")
        get_settings.cache_clear()


def test_welcome_verification_expiry_and_invalid_tokens(client: TestClient):
    email_service.clear_dev_outbox()
    reg = client.post(
        "/api/auth/register",
        json={
            "fullName": "Nora Designer",
            "workEmail": "nora@example.com",
            "password": "StrongPassword123!",
            "confirmPassword": "StrongPassword123!",
            "workspaceName": "Nora Co",
            "role": "Freelancer",
            "terms": True,
        },
    )
    assert reg.status_code == 201

    outbox = email_service.get_dev_outbox()
    templates = [m.template for m in outbox]
    assert "welcome" in templates
    assert "email_verification" in templates

    welcome_msg = [m for m in outbox if m.template == "welcome"][-1]
    assert "Nora Designer" in welcome_msg.text_body
    assert "BriefReady" in welcome_msg.html_body

    verify_msg = [m for m in outbox if m.template == "email_verification"][-1]
    raw_token = _extract_query_token(verify_msg.text_body)

    # Raw token is NOT stored verbatim in MongoDB (only hashed token is stored)
    db = get_test_sync_db()
    hashed = hash_opaque_token(raw_token)
    token_doc = db["email_verification_tokens"].find_one({"token_hash": hashed})
    assert token_doc is not None
    assert db["email_verification_tokens"].find_one({"token_hash": raw_token}) is None

    # Force expiry and assert 400
    db["email_verification_tokens"].update_one(
        {"id": token_doc["id"]},
        {"$set": {"expires_at": utc_now() - timedelta(minutes=5)}},
    )
    expired_res = client.post("/api/auth/verify-email", json={"token": raw_token})
    assert expired_res.status_code == 400

    # Invalid token rejected
    invalid_res = client.post("/api/auth/verify-email", json={"token": "invalid-token-1234567890"})
    assert invalid_res.status_code == 400

    # Duplicate/resend invalidates old token and issues working token
    resend_res = client.post("/api/auth/resend-verification", json={"email": "nora@example.com"})
    assert resend_res.status_code == 200
    fresh_verify = [m for m in email_service.get_dev_outbox() if m.template == "email_verification"][-1]
    fresh_token = _extract_query_token(fresh_verify.text_body)
    assert fresh_token != raw_token

    ok_res = client.post("/api/auth/verify-email", json={"token": fresh_token})
    assert ok_res.status_code == 200
    # Prevent reuse
    replay_res = client.post("/api/auth/verify-email", json={"token": fresh_token})
    assert replay_res.status_code == 400


def test_password_reset_expiry_invalid_duplicate_and_rate_limiting(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    email_service.clear_dev_outbox()
    client.post(
        "/api/auth/register",
        json={
            "fullName": "Reset Tester",
            "workEmail": "reset@example.com",
            "password": "StrongPassword123!",
            "confirmPassword": "StrongPassword123!",
            "workspaceName": "Reset Lab",
            "role": "Client",
            "terms": True,
        },
    )

    # Enumeration protection: unknown email still gets 200 without sending email
    before_count = len(email_service.get_dev_outbox())
    unknown_res = client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
    assert unknown_res.status_code == 200
    assert len(email_service.get_dev_outbox()) == before_count

    # Request reset #1 then duplicate reset #2 -> #1 must be invalidated
    assert client.post("/api/auth/forgot-password", json={"email": "reset@example.com"}).status_code == 200
    token_1 = _extract_query_token(
        [m for m in email_service.get_dev_outbox() if m.template == "password_reset"][-1].text_body
    )
    assert client.post("/api/auth/forgot-password", json={"email": "reset@example.com"}).status_code == 200
    token_2 = _extract_query_token(
        [m for m in email_service.get_dev_outbox() if m.template == "password_reset"][-1].text_body
    )
    assert token_1 != token_2

    assert (
        client.post(
            "/api/auth/reset-password",
            json={"token": token_1, "new_password": "NewPassword123!", "confirm_password": "NewPassword123!"},
        ).status_code
        == 400
    )

    # Expired reset token rejected
    db = get_test_sync_db()
    db["password_reset_tokens"].update_one(
        {"token_hash": hash_opaque_token(token_2)},
        {"$set": {"expires_at": utc_now() - timedelta(minutes=2)}},
    )
    assert (
        client.post(
            "/api/auth/reset-password",
            json={"token": token_2, "new_password": "NewPassword123!", "confirm_password": "NewPassword123!"},
        ).status_code
        == 400
    )

    # Invalid reset token rejected
    assert (
        client.post(
            "/api/auth/reset-password",
            json={
                "token": "nonexistent-reset-token-1234",
                "new_password": "NewPassword123!",
                "confirm_password": "NewPassword123!",
            },
        ).status_code
        == 400
    )

    # Rate limit enforcement on repeated password reset requests
    reset_rate_limits()
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("AUTH_RATE_LIMIT_PER_MINUTE", "2")
    get_settings.cache_clear()
    try:
        assert client.post("/api/auth/forgot-password", json={"email": "reset@example.com"}).status_code == 200
        assert client.post("/api/auth/forgot-password", json={"email": "reset@example.com"}).status_code == 200
        limited = client.post("/api/auth/forgot-password", json={"email": "reset@example.com"})
        assert limited.status_code == 429
    finally:
        monkeypatch.setenv("ENVIRONMENT", "test")
        monkeypatch.setenv("AUTH_RATE_LIMIT_PER_MINUTE", "30")
        get_settings.cache_clear()
        reset_rate_limits()


def test_smtp_auth_failure_timeout_and_safe_logging(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    secret_pw = "super-secret-gmail-app-password"
    secret_token = "ultra-secret-token-value-999"
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("EMAIL_PROVIDER", "smtp")
    monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USERNAME", "sender@gmail.com")
    monkeypatch.setenv("SMTP_PASSWORD", secret_pw)
    monkeypatch.setenv("SMTP_FROM_EMAIL", "sender@gmail.com")
    get_settings.cache_clear()
    caplog.set_level(logging.ERROR, logger="briefready.email")
    try:
        class AuthFailSMTP:
            def __init__(self, *args, **kwargs):
                pass

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def ehlo(self):
                pass

            def starttls(self, context=None):
                pass

            def login(self, user, password):
                raise smtplib.SMTPAuthenticationError(535, b"5.7.8 Username and Password not accepted")

        monkeypatch.setattr(email_service.smtplib, "SMTP", AuthFailSMTP)
        assert email_service.send_password_reset_email("alice@example.com", "Alice", secret_token) is False

        class TimeoutSMTP:
            def __init__(self, *args, **kwargs):
                raise TimeoutError("timed out")

        monkeypatch.setattr(email_service.smtplib, "SMTP", TimeoutSMTP)
        assert email_service.send_verification_email("alice@example.com", "Alice", secret_token) is False

        # Ensure sensitive secrets or raw tokens never appear in logs
        logged_text = "\n".join(rec.getMessage() for rec in caplog.records)
        assert secret_pw not in logged_text
        assert secret_token not in logged_text
    finally:
        monkeypatch.setenv("ENVIRONMENT", "test")
        monkeypatch.setenv("EMAIL_PROVIDER", "console")
        get_settings.cache_clear()


def test_project_notifications_for_create_analysis_and_brief(
    client: TestClient, auth_headers: dict[str, str]
):
    email_service.clear_dev_outbox()

    # Project creation notification
    proj = client.post(
        "/api/projects",
        headers=auth_headers,
        json={"project_name": "Notify Portal", "project_description": "Track deliverables"},
    )
    assert proj.status_code == 201
    pid = proj.json()["id"]
    outbox_after_create = [m for m in email_service.get_dev_outbox() if m.template == "project_notification"]
    assert len(outbox_after_create) == 1
    assert "Project created: Notify Portal" in outbox_after_create[0].subject

    # Preview mode must NOT send duplicate analysis notifications
    prev_res = client.post(
        f"/api/analysis/{pid}/preview",
        headers=auth_headers,
        json={"content": "Clients must sign in with email and export briefs as PDF."},
    )
    assert prev_res.status_code == 200
    assert len([m for m in email_service.get_dev_outbox() if m.template == "project_notification"]) == 1

    # Real analysis sends analysis_completed notification
    an_res = client.post(
        f"/api/analysis/{pid}",
        headers=auth_headers,
        json={"content": "Clients must sign in with email SSO and export briefs as PDF.", "mode": "safe_merge"},
    )
    assert an_res.status_code == 200
    notifs = [m for m in email_service.get_dev_outbox() if m.template == "project_notification"]
    assert len(notifs) == 2
    assert "Requirement analysis ready: Notify Portal" in notifs[-1].subject

    # Brief generation sends brief_generated notification
    brief_res = client.post(f"/api/projects/{pid}/brief/generate", headers=auth_headers)
    assert brief_res.status_code == 200
    notifs_final = [m for m in email_service.get_dev_outbox() if m.template == "project_notification"]
    assert len(notifs_final) == 3
    assert "Project brief generated: Notify Portal" in notifs_final[-1].subject
