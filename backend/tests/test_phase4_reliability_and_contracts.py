import asyncio
from io import BytesIO
from concurrent.futures import ThreadPoolExecutor

from docx import Document as DocxDocument
from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings, get_settings
from app.database.connection import close_mongo_client, get_mongo_db
from app.database.models import ensure_collections_and_indexes
from app.main import ping_mongo
from app.services import ai_service, brief_service, email_service
from app.services.auth_service import refresh_user_session
from app.services.brief_service import render_brief_pdf
from app.services.file_service import resolve_upload_file_path
from tests.conftest import get_test_sync_db


def _register_login(client: TestClient, email: str, role: str) -> tuple[dict[str, str], dict[str, str]]:
    reg = client.post(
        "/api/auth/register",
        json={
            "fullName": f"{role} Tester",
            "workEmail": email,
            "password": "StrongPassword123!",
            "confirmPassword": "StrongPassword123!",
            "workspaceName": "Test WS",
            "role": role,
            "terms": True,
        },
    )
    assert reg.status_code == 201
    login = client.post(
        "/api/auth/login",
        json={"email": email, "password": "StrongPassword123!", "remember": False},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}, dict(login.cookies)


def test_phase4_routes_filters_idor_and_overflow_bounds(
    client: TestClient, auth_headers: dict[str, str]
):
    me = client.get("/api/users/me", headers=auth_headers)
    assert me.status_code == 200
    assert me.json()["email"] == "alice@studio.com"

    created = client.post(
        "/api/projects",
        json={"project_name": "Contract Portal", "project_description": "Verify counts and filters"},
        headers=auth_headers,
    )
    assert created.status_code == 201
    pid = created.json()["id"]

    # Create conversation + run analysis + add ambiguity & conflict via analysis
    conv = client.post(
        f"/api/projects/{pid}/conversations",
        json={
            "original_content": (
                "Users must register and export PDF reports. Page load must be fast and launch ASAP. "
                "Support offline-only mode with real-time live collaboration."
            ),
            "input_type": "text",
        },
        headers=auth_headers,
    )
    assert conv.status_code == 201
    cid = conv.json()["id"]

    convs = client.get(f"/api/projects/{pid}/conversations", headers=auth_headers)
    assert convs.status_code == 200 and len(convs.json()) == 1

    analysis = client.post(
        f"/api/analysis/{pid}",
        json={"conversation_id": cid},
        headers=auth_headers,
    )
    assert analysis.status_code == 200
    a_data = analysis.json()
    req_id = a_data["requirements"][0]["id"]
    amb_id = a_data["ambiguities"][0]["id"]
    conf_id = a_data["conflicts"][0]["id"] if a_data["conflicts"] else None

    # Upload a small spec file so uploaded_files routes are covered
    up = client.post(
        f"/api/projects/{pid}/conversations/upload",
        files={"file": ("scope notes.md", b"# Scope\nUsers must sign in safely.", "text/markdown")},
        headers=auth_headers,
    )
    assert up.status_code == 201
    files_list = client.get(f"/api/projects/{pid}/files", headers=auth_headers)
    assert files_list.status_code == 200 and len(files_list.json()) == 1
    file_id = files_list.json()[0]["id"]

    # Project detail counts + has_brief + latest_conversation_id
    detail = client.get(f"/api/projects/{pid}", headers=auth_headers)
    assert detail.status_code == 200
    d_json = detail.json()
    assert d_json["has_brief"] is False
    assert d_json["latest_conversation_id"] == cid
    assert d_json["counts"]["ambiguities_open"] >= 1

    # Query filters
    conf_reqs = client.get(f"/api/projects/{pid}/requirements?status=confirmed", headers=auth_headers)
    assert conf_reqs.status_code == 200
    assert all(r["status"] == "confirmed" for r in conf_reqs.json())

    open_ambs = client.get(
        f"/api/projects/{pid}/ambiguities?resolution_status=open", headers=auth_headers
    )
    assert open_ambs.status_code == 200 and len(open_ambs.json()) >= 1

    open_confs = client.get(
        f"/api/projects/{pid}/conflicts?resolution_status=open", headers=auth_headers
    )
    assert open_confs.status_code == 200

    # Brief generate + restore 404 on invalid version
    brief = client.post(f"/api/projects/{pid}/brief/generate", headers=auth_headers)
    assert brief.status_code == 200
    assert (
        client.post(f"/api/projects/{pid}/brief/versions/999/restore", headers=auth_headers).status_code
        == 404
    )

    # Queue job & test GET /api/jobs?status=completed
    job_res = client.post(f"/api/projects/{pid}/brief/generate/async", headers=auth_headers)
    assert job_res.status_code == 202
    completed_jobs = client.get("/api/jobs?status=completed", headers=auth_headers)
    assert completed_jobs.status_code == 200
    assert any(j["id"] == job_res.json()["id"] for j in completed_jobs.json())

    # Oversized >64-bit integer ID returns 404 rather than unhandled 500
    huge_id = "9999999999999999999999999"
    assert client.get(f"/api/projects/{huge_id}", headers=auth_headers).status_code == 404

    # Cross-user IDOR isolation across all resource routes
    other_headers, _ = _register_login(client, "intruder-idor@example.com", "Freelancer")
    assert client.get(f"/api/conversations/{cid}", headers=other_headers).status_code == 403
    assert (
        client.put(
            f"/api/conversations/{cid}",
            json={"original_content": "Hacked conversation content override attempt."},
            headers=other_headers,
        ).status_code
        == 403
    )
    assert client.delete(f"/api/conversations/{cid}", headers=other_headers).status_code == 403
    assert client.get(f"/api/ambiguities/{amb_id}", headers=other_headers).status_code == 403
    assert (
        client.post(f"/api/ambiguities/{amb_id}/resolve", headers=other_headers).status_code == 403
    )
    assert client.delete(f"/api/ambiguities/{amb_id}", headers=other_headers).status_code == 403
    if conf_id is not None:
        assert client.get(f"/api/conflicts/{conf_id}", headers=other_headers).status_code == 403
        assert client.post(f"/api/conflicts/{conf_id}/resolve", headers=other_headers).status_code == 403
        assert client.delete(f"/api/conflicts/{conf_id}", headers=other_headers).status_code == 403
    assert client.post(f"/api/requirements/{req_id}/validate", headers=other_headers).status_code == 403
    assert client.delete(f"/api/requirements/{req_id}", headers=other_headers).status_code == 403
    assert (
        client.put(
            f"/api/projects/{pid}/brief",
            json={"executive_summary": "Unauthorized brief edit"},
            headers=other_headers,
        ).status_code
        == 403
    )
    assert client.get(f"/api/projects/{pid}/brief/versions", headers=other_headers).status_code == 403
    assert (
        client.post(f"/api/projects/{pid}/brief/versions/1/restore", headers=other_headers).status_code
        == 403
    )
    assert client.get(f"/api/projects/{pid}/brief/export", headers=other_headers).status_code == 403
    assert client.get(f"/api/projects/{pid}/files", headers=other_headers).status_code == 403
    assert client.get(f"/api/files/{file_id}/download", headers=other_headers).status_code == 403
    assert client.delete(f"/api/files/{file_id}", headers=other_headers).status_code == 403

    # Clean up owner uploaded artifact from disk
    assert client.delete(f"/api/files/{file_id}", headers=auth_headers).status_code == 204

    # Client has BRIEF_GENERATE in Client permissions, so export auto-generates and returns PDF
    reviewer_headers, _ = _register_login(client, "rev-brief@example.com", "Client")
    rev_proj = client.post(
        "/api/projects",
        json={"project_name": "Reviewer Brief Check", "project_description": "No brief yet"},
        headers=reviewer_headers,
    )
    assert rev_proj.status_code == 201
    rev_export = client.get(
        f"/api/projects/{rev_proj.json()['id']}/brief/export", headers=reviewer_headers
    )
    assert rev_export.status_code == 200
    assert rev_export.content[:4] == b"%PDF"


def test_phase4_uploads_pdf_and_edge_cases(client: TestClient, auth_headers: dict[str, str]):
    proj = client.post(
        "/api/projects",
        json={"project_name": "Media & PDF Suite", "project_description": "Uploads"},
        headers=auth_headers,
    )
    assert proj.status_code == 201
    pid = proj.json()["id"]

    # Empty 0-byte upload rejected
    empty_res = client.post(
        f"/api/projects/{pid}/conversations/upload",
        files={"file": ("empty.txt", b"", "text/plain")},
        headers=auth_headers,
    )
    assert empty_res.status_code == 400

    # Chunked oversized stream (> 5 MB) rejected
    big_res = client.post(
        f"/api/projects/{pid}/conversations/upload",
        files={"file": ("huge.txt", b"x" * (5 * 1024 * 1024 + 128), "text/plain")},
        headers=auth_headers,
    )
    assert big_res.status_code == 400

    # CSV and JSON happy-path uploads + sanitized download Content-Disposition
    csv_res = client.post(
        f"/api/projects/{pid}/conversations/upload",
        files={"file": ("req;export \"bad\".csv", b"feature,priority\nSSO Login,high\n", "text/csv")},
        headers=auth_headers,
    )
    assert csv_res.status_code == 201
    assert "SSO Login" in csv_res.json()["extracted_text"]

    json_res = client.post(
        f"/api/projects/{pid}/conversations/upload",
        files={"file": ("spec.json", b'{"requirement": "Audit log export"}', "application/json")},
        headers=auth_headers,
    )
    assert json_res.status_code == 201 and "Audit log export" in json_res.json()["extracted_text"]

    # Valid DOCX in-memory upload
    docx_buf = BytesIO()
    docx = DocxDocument()
    docx.add_paragraph("Users must receive weekly compliance digests.")
    docx.save(docx_buf)
    docx_res = client.post(
        f"/api/projects/{pid}/conversations/upload",
        files={
            "file": (
                "digest.docx",
                docx_buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        headers=auth_headers,
    )
    assert docx_res.status_code == 201
    assert "weekly compliance digests" in docx_res.json()["extracted_text"]

    # Valid PDF in-memory upload generated via ReportLab
    pdf_sample = render_brief_pdf(
        {"project_name": "Café <Alpha> & Résumé"},
        {
            "project_overview": "Overview with <tags> & ampersands & Unicode Café — résumé.",
            "executive_summary": "",
            "problem_statement": "",
            "project_objectives": [],
            "target_users": [],
            "scope": [],
            "out_of_scope": [],
            "functional_requirements": [],
            "non_functional_requirements": [],
            "assumptions": [],
            "constraints": [],
            "dependencies": [],
            "unresolved_questions": [],
            "risks_and_recommendations": [],
        },
    )
    assert pdf_sample[:4] == b"%PDF"
    pdf_up = client.post(
        f"/api/projects/{pid}/conversations/upload",
        files={"file": ("generated_brief.pdf", pdf_sample, "application/pdf")},
        headers=auth_headers,
    )
    assert pdf_up.status_code == 201
    assert "BriefReady Project Brief" in pdf_up.json()["extracted_text"]

    # Download with sanitized header, missing-disk 404, and DELETE /api/files/{file_id}
    files_list = client.get(f"/api/projects/{pid}/files", headers=auth_headers).json()
    csv_file = next(f for f in files_list if f["original_filename"].endswith(".csv"))
    dl = client.get(f"/api/files/{csv_file['id']}/download", headers=auth_headers)
    assert dl.status_code == 200
    assert ';"bad"' not in dl.headers.get("content-disposition", "")

    # Remove one file from disk to verify 404 when missing on disk
    db = get_test_sync_db()
    pdf_file = next(f for f in files_list if f["original_filename"] == "generated_brief.pdf")
    stored_pdf = db["uploaded_files"].find_one({"id": pdf_file["id"]})["stored_filename"]
    resolve_upload_file_path(stored_pdf).unlink(missing_ok=True)
    assert client.get(f"/api/files/{pdf_file['id']}/download", headers=auth_headers).status_code == 404

    assert client.delete(f"/api/files/{csv_file['id']}", headers=auth_headers).status_code == 204
    assert client.delete(f"/api/files/{csv_file['id']}", headers=auth_headers).status_code == 404


def test_phase4_auth_security_csrf_and_concurrent_refresh(
    client: TestClient, auth_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
):
    # 1. /auth/session indicates X-BriefReady-Can-Refresh when only valid refresh cookie exists
    login_res = client.post(
        "/api/auth/login",
        json={"email": "alice@studio.com", "password": "StrongPassword123!", "remember": False},
    )
    assert login_res.status_code == 200
    refresh_cookie = login_res.cookies.get("briefready_refresh_token")
    assert refresh_cookie

    client.cookies.clear()
    client.cookies.set("briefready_refresh_token", refresh_cookie)
    sess = client.get("/api/auth/session")
    assert sess.status_code == 200
    assert sess.json()["authenticated"] is False
    assert sess.headers.get("x-briefready-can-refresh") == "true"

    # 2. /auth/resend-verification ignores logged-out access tokens
    email_service.clear_dev_outbox()
    unverified_headers, _ = _register_login(client, "revoked-resend@example.com", "Freelancer")
    client.post("/api/auth/logout", headers=unverified_headers)
    before_count = len(email_service.get_dev_outbox())
    resend = client.post("/api/auth/resend-verification", headers=unverified_headers)
    assert resend.status_code == 200
    assert len(email_service.get_dev_outbox()) == before_count

    # 3. Password change clears cookies with configured COOKIE_DOMAIN
    monkeypatch.setenv("COOKIE_DOMAIN", ".briefready.test")
    get_settings.cache_clear()
    pw_headers, _ = _register_login(client, "domain-clear@example.com", "Freelancer")
    pw_res = client.put(
        "/api/users/me/password",
        json={
            "currentPassword": "StrongPassword123!",
            "newPassword": "NewStrongPassword456!",
            "confirmPassword": "NewStrongPassword456!",
        },
        headers=pw_headers,
    )
    assert pw_res.status_code == 200
    set_cookie_headers = pw_res.headers.get_list("set-cookie")
    assert any("Domain=.briefready.test" in hdr or "domain=.briefready.test" in hdr.lower() for hdr in set_cookie_headers)
    monkeypatch.delenv("COOKIE_DOMAIN", raising=False)
    get_settings.cache_clear()

    # 4. Runtime settings validation for SameSite=None without Secure and invalid Mongo scheme
    with pytest.raises(RuntimeError):
        Settings(ENVIRONMENT="development", COOKIE_SAMESITE="none", COOKIE_SECURE=False).validate_runtime_settings()
    with pytest.raises(RuntimeError):
        Settings(ENVIRONMENT="development", MONGODB_URL="http://invalid-scheme:27017").validate_runtime_settings()

    # 5. CSRF blocks missing Origin/Referer when COOKIE_SAMESITE="none" and cookie auth is used
    client.cookies.clear()
    monkeypatch.setenv("COOKIE_SAMESITE", "none")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    get_settings.cache_clear()
    csrf_res = client.post(
        "/api/projects",
        json={"project_name": "No Origin Cookie POST", "project_description": "Should block"},
        headers={"Cookie": "briefready_access_token=dummy-cookie-value"},
    )
    assert csrf_res.status_code == 403
    monkeypatch.delenv("COOKIE_SAMESITE", raising=False)
    monkeypatch.delenv("COOKIE_SECURE", raising=False)
    get_settings.cache_clear()

    # 6. Atomic refresh rotation & concurrent reuse race safety
    _, race_cookies = _register_login(client, "race-refresh@example.com", "Freelancer")
    shared_refresh = race_cookies["briefready_refresh_token"]

    async def _run_concurrent_refresh():
        try:
            db = get_mongo_db("briefready_test")
            return await asyncio.gather(
                refresh_user_session(db, shared_refresh),
                refresh_user_session(db, shared_refresh),
                return_exceptions=True,
            )
        finally:
            await close_mongo_client()

    with ThreadPoolExecutor(max_workers=1) as pool:
        results = pool.submit(lambda: asyncio.run(_run_concurrent_refresh())).result()
    successes = [r for r in results if not isinstance(r, Exception)]
    failures = [r for r in results if isinstance(r, Exception)]
    assert len(successes) == 1
    assert len(failures) == 1


def test_phase4_resilience_indexes_and_auto_provider(
    client: TestClient, auth_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
):
    # 1. /health/ready returns 503 when MongoDB ping fails
    import app.main as app_main

    async def _failing_ping() -> bool:
        return False

    monkeypatch.setattr(app_main, "ping_mongo", _failing_ping)
    not_ready = client.get("/health/ready")
    assert not_ready.status_code == 503
    assert not_ready.json()["status"] == "unavailable"
    monkeypatch.setattr(app_main, "ping_mongo", ping_mongo)

    # 2. Verify new Phase 4 compound indexes exist on briefready_test collections
    db = get_test_sync_db()
    assert "ix_requirements_project_id_sort" in db["requirements"].index_information()
    assert "ix_ambiguities_project_status_id" in db["ambiguities"].index_information()
    assert "ix_conflicts_project_status_id" in db["conflicts"].index_information()
    assert "ix_clarification_questions_project_status" in db["clarification_questions"].index_information()
    assert "ix_analysis_runs_project_version" in db["analysis_runs"].index_information()
    assert "ix_uploaded_files_project_created" in db["uploaded_files"].index_information()
    assert "ix_background_jobs_user_created" in db["background_jobs"].index_information()

    # 3. AI_PROVIDER=auto picks OpenAI when only OPENAI_API_KEY is set, and rejects empty payload
    monkeypatch.setenv("AI_PROVIDER", "auto")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai-key")
    monkeypatch.setenv("ALLOW_AI_FALLBACK", "false")
    get_settings.cache_clear()

    def _empty_openai(*_args, **_kwargs):
        return {
            "project_summary": "Empty",
            "requirements": {"functional": [], "non_functional": [], "business": []},
            "missing_requirements": [],
            "ambiguities": [],
            "conflicts": [],
            "clarification_questions": [],
            "assumptions": [],
            "recommendations": [],
        }

    monkeypatch.setattr(ai_service, "_call_openai_compatible", _empty_openai)
    proj = client.post(
        "/api/projects",
        json={"project_name": "Auto Provider Check", "project_description": "Test auto routing"},
        headers=auth_headers,
    ).json()
    res = client.post(
        f"/api/analysis/{proj['id']}",
        json={"content": "Users must manage workspace projects securely."},
        headers=auth_headers,
    )
    assert res.status_code == 503

    # 4. Concurrent _record_brief_version handles DuplicateKeyError cleanly
    monkeypatch.setenv("ALLOW_AI_FALLBACK", "true")
    monkeypatch.setenv("AI_PROVIDER", "deterministic_fallback")
    get_settings.cache_clear()
    client.post(
        f"/api/analysis/{proj['id']}",
        json={"content": "Users must register, log in, and export briefs."},
        headers=auth_headers,
    )
    brief = client.post(f"/api/projects/{proj['id']}/brief/generate", headers=auth_headers).json()

    async def _record_twice():
        try:
            mdb = get_mongo_db("briefready_test")
            await ensure_collections_and_indexes(mdb)
            return await asyncio.gather(
                brief_service._record_brief_version(mdb, brief, change_note="Concurrent A"),
                brief_service._record_brief_version(mdb, brief, change_note="Concurrent B"),
            )
        finally:
            await close_mongo_client()

    with ThreadPoolExecutor(max_workers=1) as pool:
        v_docs = pool.submit(lambda: asyncio.run(_record_twice())).result()
    assert len({d["version_number"] for d in v_docs}) == 2
