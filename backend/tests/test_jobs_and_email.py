from fastapi.testclient import TestClient
import pytest

from app.core.config import get_settings
from app.services import email_service


def test_background_jobs_success_failure_and_isolation(
    client: TestClient, auth_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
):
    proj = client.post(
        "/api/projects",
        json={"project_name": "Async Jobs App", "project_description": "Async execution"},
        headers=auth_headers,
    )
    assert proj.status_code == 201
    pid = proj.json()["id"]

    # 1. Queue async AI analysis (runs via Starlette TestClient BackgroundTasks)
    queued = client.post(
        f"/api/analysis/{pid}/async",
        json={"content": "Users must register and receive invoice PDFs by email."},
        headers=auth_headers,
    )
    assert queued.status_code == 202
    job_id = queued.json()["id"]

    status_res = client.get(f"/api/jobs/{job_id}", headers=auth_headers)
    assert status_res.status_code == 200
    assert status_res.json()["status"] == "completed"
    assert status_res.json()["attempts"] == 1
    assert status_res.json()["result_summary"]["project_id"] == pid

    # 2. Queue async brief generation
    brief_q = client.post(f"/api/projects/{pid}/brief/generate/async", headers=auth_headers)
    assert brief_q.status_code == 202
    brief_job = client.get(f"/api/jobs/{brief_q.json()['id']}", headers=auth_headers)
    assert brief_job.status_code == 200 and brief_job.json()["status"] == "completed"

    # 3. Failed background job records error_message rather than silently failing
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("ALLOW_AI_FALLBACK", "false")
    get_settings.cache_clear()
    failed_q = client.post(
        f"/api/analysis/{pid}/async",
        json={"content": "Clients must track live shipment milestones."},
        headers=auth_headers,
    )
    assert failed_q.status_code == 202
    failed_job = client.get(f"/api/jobs/{failed_q.json()['id']}", headers=auth_headers)
    assert failed_job.status_code == 200
    assert failed_job.json()["status"] == "failed"
    assert "GEMINI_API_KEY" in (failed_job.json()["error_message"] or "")

    # 4. Async cleanup job
    clean_q = client.post("/api/jobs/cleanup", headers=auth_headers)
    assert clean_q.status_code == 202
    assert client.get(f"/api/jobs/{clean_q.json()['id']}", headers=auth_headers).json()["status"] == "completed"

    # 5. Listing jobs & cross-user isolation
    jobs_list = client.get(f"/api/jobs?project_id={pid}", headers=auth_headers)
    assert jobs_list.status_code == 200 and len(jobs_list.json()) >= 3

    client.post(
        "/api/auth/register",
        json={
            "fullName": "Other Job User",
            "workEmail": "otherjobs@example.com",
            "password": "Password123!",
            "confirmPassword": "Password123!",
            "workspaceName": "Other WS",
            "role": "Freelancer",
            "terms": True,
        },
    )
    other_login = client.post(
        "/api/auth/login",
        json={"email": "otherjobs@example.com", "password": "Password123!", "remember": False},
    )
    other_headers = {"Authorization": f"Bearer {other_login.json()['access_token']}"}
    assert client.get(f"/api/jobs/{job_id}", headers=other_headers).status_code == 403


def test_email_service_templates_and_smtp_failure_handling(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("EMAIL_PROVIDER", "smtp")
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    get_settings.cache_clear()

    class BrokenSMTP:
        def __init__(self, *args, **kwargs):
            raise ConnectionRefusedError("SMTP unreachable")

    monkeypatch.setattr(email_service.smtplib, "SMTP", BrokenSMTP)
    delivered = email_service.send_password_reset_email(
        "user@example.com", "Test User", "super-secret-reset-token-123"
    )
    assert delivered is False
