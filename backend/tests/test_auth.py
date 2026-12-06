from fastapi.testclient import TestClient


def test_register_login_me_and_logout(client: TestClient):
    # Register new user using existing frontend form field names
    res = client.post(
        "/api/auth/register",
        json={
            "fullName": "Jane Doe",
            "workEmail": "jane@example.com",
            "password": "Password123!",
            "confirmPassword": "Password123!",
            "workspaceName": "Jane Studio",
            "role": "Freelancer",
            "terms": True,
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["user"]["email"] == "jane@example.com"
    assert "hashed_password" not in body["user"]
    assert "password" not in body["user"]

    # Duplicate registration rejected
    dup = client.post(
        "/api/auth/register",
        json={
            "fullName": "Jane Doe",
            "workEmail": "jane@example.com",
            "password": "Password123!",
            "confirmPassword": "Password123!",
            "workspaceName": "Jane Studio",
            "role": "Freelancer",
            "terms": True,
        },
    )
    assert dup.status_code == 409

    # Invalid login rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "jane@example.com", "password": "WrongPassword123!", "remember": False},
    )
    assert bad_login.status_code == 401

    # Valid login returns JWT and sets cookie
    login = client.post(
        "/api/auth/login",
        json={"email": "jane@example.com", "password": "Password123!", "remember": True},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    assert token

    # Current user works with Bearer token
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["authenticated"] is True
    assert me.json()["user"]["email"] == "jane@example.com"

    # Logout invalidates token
    logout = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert logout.status_code == 200

    # Token is now rejected
    me_after = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_after.status_code == 401


def test_unauthenticated_access_denied(client: TestClient):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/projects").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code == 401

    from datetime import timedelta
    from app.core.security import create_access_token
    expired_token, _, _ = create_access_token("999", expires_delta=timedelta(seconds=-10))
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired_token}"}).status_code == 401

    session_res = client.get("/api/auth/session")
    assert session_res.status_code == 200
    assert session_res.json() == {"authenticated": False, "user": None}


def test_cors_allows_local_dev_ports_and_lan_origin(client: TestClient):
    for origin in ("http://localhost:3000", "http://localhost:3002", "http://10.10.218.124:3002"):
        res = client.options(
            "/api/auth/register",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        assert res.status_code == 200
        assert res.headers.get("access-control-allow-origin") == origin


def test_production_settings_validation_and_database_url_normalization():
    import pytest
    from app.core.config import Settings, normalize_database_url

    assert normalize_database_url("sqlite:///./briefready.db") == "sqlite:///./briefready.db"
    assert normalize_database_url("postgres://u:p@db:5432/app") == "postgresql+psycopg://u:p@db:5432/app"
    assert normalize_database_url("postgresql://u:p@db:5432/app") == "postgresql+psycopg://u:p@db:5432/app"

    weak_prod = Settings(
        ENVIRONMENT="production",
        DEBUG=False,
        SECRET_KEY="change-this-to-a-long-random-secret-key-at-least-32-chars",
        CORS_ORIGINS="https://app.example.com",
    )
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        weak_prod.validate_runtime_settings()

    debug_prod = Settings(
        ENVIRONMENT="production",
        DEBUG=True,
        SECRET_KEY="a" * 48,
        CORS_ORIGINS="https://app.example.com",
    )
    with pytest.raises(RuntimeError, match="DEBUG"):
        debug_prod.validate_runtime_settings()

    wildcard_prod = Settings(
        ENVIRONMENT="production",
        DEBUG=False,
        SECRET_KEY="a" * 48,
        CORS_ORIGINS="*",
    )
    with pytest.raises(RuntimeError, match="CORS_ORIGINS"):
        wildcard_prod.validate_runtime_settings()

    valid_prod = Settings(
        ENVIRONMENT="production",
        DEBUG=False,
        SECRET_KEY="a" * 48,
        CORS_ORIGINS="https://app.example.com",
        MONGODB_URL="mongodb+srv://user:pass@cluster.example.mongodb.net/?retryWrites=true&w=majority",
        MONGODB_DB_NAME="briefready",
    )
    valid_prod.validate_runtime_settings()
    assert valid_prod.cookie_secure is True
    assert valid_prod.docs_enabled is False


def test_security_headers_readiness_cookie_flags_and_rate_limiting(client: TestClient, monkeypatch):
    from app.core.config import get_settings
    from app.core.dependencies import reset_rate_limits

    health = client.get("/health")
    assert health.status_code == 200
    assert health.headers.get("x-content-type-options") == "nosniff"
    assert health.headers.get("x-frame-options") == "DENY"
    assert health.headers.get("referrer-policy") == "strict-origin-when-cross-origin"

    ready = client.get("/health/ready")
    assert ready.status_code == 200
    assert ready.json()["database"] == "ok"

    # Register and verify cookie attributes + no-store auth cache header
    client.post(
        "/api/auth/register",
        json={
            "fullName": "Sec User",
            "workEmail": "sec@example.com",
            "password": "Password123!",
            "confirmPassword": "Password123!",
            "workspaceName": "Sec Studio",
            "role": "Freelancer",
            "terms": True,
        },
    )
    login = client.post(
        "/api/auth/login",
        json={"email": "sec@example.com", "password": "Password123!", "remember": False},
    )
    assert login.status_code == 200
    assert login.headers.get("cache-control") == "no-store"
    set_cookie = login.headers.get("set-cookie", "")
    assert "HttpOnly" in set_cookie
    assert "SameSite=lax" in set_cookie.lower() or "samesite=lax" in set_cookie.lower()

    # Verify rate limiter triggers HTTP 429 with Retry-After when enabled
    reset_rate_limits()
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("AUTH_RATE_LIMIT_PER_MINUTE", "2")
    get_settings.cache_clear()
    try:
        for _ in range(2):
            attempt = client.post(
                "/api/auth/login",
                json={"email": "sec@example.com", "password": "WrongPassword123!", "remember": False},
            )
            assert attempt.status_code == 401
        blocked = client.post(
            "/api/auth/login",
            json={"email": "sec@example.com", "password": "WrongPassword123!", "remember": False},
        )
        assert blocked.status_code == 429
        assert blocked.headers.get("retry-after") is not None
    finally:
        reset_rate_limits()
        monkeypatch.setenv("ENVIRONMENT", "test")
        get_settings.cache_clear()


def _extract_token_from_outbox(email_text: str) -> str:
    import re
    match = re.search(r"token=([A-Za-z0-9\-_]+)", email_text)
    assert match, f"Token not found in email body: {email_text}"
    return match.group(1)


def test_refresh_token_rotation_and_reuse_detection(client: TestClient):
    from app.services.email_service import clear_dev_outbox
    clear_dev_outbox()

    reg = client.post(
        "/api/auth/register",
        json={
            "fullName": "Rotator User",
            "workEmail": "rotator@example.com",
            "password": "Password123!",
            "confirmPassword": "Password123!",
            "workspaceName": "Rotate Studio",
            "role": "Freelancer",
            "terms": True,
        },
    )
    assert reg.status_code == 201

    login = client.post(
        "/api/auth/login",
        json={"email": "rotator@example.com", "password": "Password123!", "remember": True},
    )
    assert login.status_code == 200
    old_refresh = login.cookies.get("briefready_refresh_token")
    assert old_refresh
    access_1 = login.json()["access_token"]

    # Rotate once using HttpOnly cookie
    ref1 = client.post("/api/auth/refresh")
    assert ref1.status_code == 200
    new_refresh = ref1.cookies.get("briefready_refresh_token")
    access_2 = ref1.json()["access_token"]
    assert new_refresh and new_refresh != old_refresh
    assert access_2

    # Replay the ALREADY-ROTATED old_refresh -> reuse detection must revoke entire family + bump token_version
    reuse = client.post("/api/auth/refresh", json={"refresh_token": old_refresh})
    assert reuse.status_code == 401
    assert "reuse" in reuse.json()["detail"].lower()

    # The newer token in the same family must now also be revoked!
    after_reuse = client.post("/api/auth/refresh", json={"refresh_token": new_refresh})
    assert after_reuse.status_code == 401

    # And the active access token from before reuse detection is also invalidated via token_version
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {access_2}"}).status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {access_1}"}).status_code == 401


def test_forgot_reset_change_password_and_email_verification(client: TestClient, monkeypatch):
    from app.core.config import get_settings
    from app.services.email_service import clear_dev_outbox, get_dev_outbox

    clear_dev_outbox()
    monkeypatch.setenv("REQUIRE_EMAIL_VERIFICATION", "true")
    get_settings.cache_clear()
    try:
        reg = client.post(
            "/api/auth/register",
            json={
                "fullName": "Verify User",
                "workEmail": "verify@example.com",
                "password": "InitialPassword123!",
                "confirmPassword": "InitialPassword123!",
                "workspaceName": "Verify Co",
                "role": "Project Manager",
                "terms": True,
            },
        )
        assert reg.status_code == 201
        assert reg.json()["user"]["email_verified"] is False

        # Login blocked until email verified when REQUIRE_EMAIL_VERIFICATION=true
        blocked = client.post(
            "/api/auth/login",
            json={"email": "verify@example.com", "password": "InitialPassword123!", "remember": False},
        )
        assert blocked.status_code == 403

        # Resend verification sends a fresh token without leaking existence
        client.post("/api/auth/resend-verification", json={"email": "unknown@example.com"})
        client.post("/api/auth/resend-verification", json={"email": "verify@example.com"})
        outbox = get_dev_outbox()
        verify_msg = [m for m in outbox if m.template == "email_verification"][-1]
        verify_token = _extract_token_from_outbox(verify_msg.text_body)

        verified = client.post("/api/auth/verify-email", json={"token": verify_token})
        assert verified.status_code == 200
        # Replay verification token rejected
        assert client.post("/api/auth/verify-email", json={"token": verify_token}).status_code == 400

        # Now login succeeds
        login = client.post(
            "/api/auth/login",
            json={"email": "verify@example.com", "password": "InitialPassword123!", "remember": False},
        )
        assert login.status_code == 200
        token1 = login.json()["access_token"]
        assert login.json()["user"]["email_verified"] is True

        # Change password: reject wrong current password & reuse of same password
        bad_cur = client.put(
            "/api/users/me/password",
            json={"current_password": "WrongPassword123!", "new_password": "ChangedPassword123!"},
            headers={"Authorization": f"Bearer {token1}"},
        )
        assert bad_cur.status_code == 400

        same_pw = client.put(
            "/api/users/me/password",
            json={"current_password": "InitialPassword123!", "new_password": "InitialPassword123!"},
            headers={"Authorization": f"Bearer {token1}"},
        )
        assert same_pw.status_code == 400

        changed = client.put(
            "/api/users/me/password",
            json={
                "current_password": "InitialPassword123!",
                "new_password": "ChangedPassword123!",
                "confirm_password": "ChangedPassword123!",
            },
            headers={"Authorization": f"Bearer {token1}"},
        )
        assert changed.status_code == 200

        # Old JWT is immediately invalidated after password change
        assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token1}"}).status_code == 401

        # Forgot password returns generic 200 even for unknown emails
        fp_unknown = client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
        assert fp_unknown.status_code == 200

        fp = client.post("/api/auth/forgot-password", json={"email": "verify@example.com"})
        assert fp.status_code == 200
        reset_msg = [m for m in get_dev_outbox() if m.template == "password_reset"][-1]
        reset_token = _extract_token_from_outbox(reset_msg.text_body)

        # Reset password succeeds once, rejects reuse, and enables login with new password
        rp = client.post(
            "/api/auth/reset-password",
            json={
                "token": reset_token,
                "new_password": "FinalResetPassword123!",
                "confirm_password": "FinalResetPassword123!",
            },
        )
        assert rp.status_code == 200
        assert client.post(
            "/api/auth/reset-password",
            json={"token": reset_token, "new_password": "AnotherPassword123!"},
        ).status_code == 400

        final_login = client.post(
            "/api/auth/login",
            json={"email": "verify@example.com", "password": "FinalResetPassword123!", "remember": False},
        )
        assert final_login.status_code == 200
    finally:
        monkeypatch.setenv("REQUIRE_EMAIL_VERIFICATION", "false")
        get_settings.cache_clear()
