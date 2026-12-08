from datetime import timedelta
from io import BytesIO
import zipfile

from fastapi.testclient import TestClient

from app.core.security import generate_opaque_token, hash_opaque_token
from app.database.models import utc_now
from tests.conftest import get_test_sync_db


def _register_and_login(
    client: TestClient,
    *,
    name: str,
    email: str,
    role: str = "Freelancer",
) -> tuple[int, dict[str, str]]:
    reg = client.post(
        "/api/auth/register",
        json={
            "fullName": name,
            "workEmail": email,
            "password": "StrongPassword123!",
            "confirmPassword": "StrongPassword123!",
            "workspaceName": f"{name} Studio",
            "role": role,
            "terms": True,
        },
    )
    assert reg.status_code == 201, reg.text
    login = client.post(
        "/api/auth/login",
        json={"email": email, "password": "StrongPassword123!", "remember": False},
    )
    assert login.status_code == 200, login.text
    body = login.json()
    return body["user"]["id"], {"Authorization": f"Bearer {body['access_token']}"}


def test_project_search_filter_sort_pagination_and_archive(
    client: TestClient, auth_headers: dict[str, str]
):
    for title, desc in (
        ("Zeta Commerce", "Retail store build"),
        ("Alpha Portal", "Internal admin portal"),
        ("Beta Analytics", "Telemetry dashboards"),
    ):
        res = client.post(
            "/api/projects",
            json={"project_name": title, "project_description": desc},
            headers=auth_headers,
        )
        assert res.status_code == 201

    sorted_list = client.get(
        "/api/projects?sort_by=project_name&sort_dir=asc",
        headers=auth_headers,
    )
    assert sorted_list.status_code == 200
    names = [p["project_name"] for p in sorted_list.json()]
    assert names == ["Alpha Portal", "Beta Analytics", "Zeta Commerce"]

    paged = client.get(
        "/api/projects?sort_by=project_name&sort_dir=asc&limit=1&offset=1",
        headers=auth_headers,
    )
    assert paged.status_code == 200
    assert [p["project_name"] for p in paged.json()] == ["Beta Analytics"]

    searched = client.get("/api/projects?q=Portal", headers=auth_headers)
    assert searched.status_code == 200
    assert len(searched.json()) == 1
    alpha_id = searched.json()[0]["id"]

    archived = client.post(f"/api/projects/{alpha_id}/archive", headers=auth_headers)
    assert archived.status_code == 200
    assert archived.json()["project_status"] == "archived"
    assert archived.json()["archived_at"] is not None

    active_only = client.get("/api/projects", headers=auth_headers)
    assert all(p["id"] != alpha_id for p in active_only.json())

    with_archived = client.get("/api/projects?include_archived=true", headers=auth_headers)
    assert any(p["id"] == alpha_id for p in with_archived.json())

    restored = client.post(f"/api/projects/{alpha_id}/unarchive", headers=auth_headers)
    assert restored.status_code == 200
    assert restored.json()["project_status"] == "draft"
    assert restored.json()["archived_at"] is None


def test_requirement_search_criteria_duplicate_protection_and_manual_edit_preservation(
    client: TestClient, auth_headers: dict[str, str]
):
    proj = client.post(
        "/api/projects",
        json={"project_name": "Req Lifecycle", "project_description": "Scope management"},
        headers=auth_headers,
    ).json()
    pid = proj["id"]

    created = client.post(
        f"/api/projects/{pid}/requirements",
        json={
            "requirement_title": "Single sign-on login",
            "requirement_description": "Support SAML 2.0 SSO for enterprise staff.",
            "requirement_type": "functional",
            "category": "Security",
            "priority": "high",
            "status": "unclear",
            "acceptance_criteria": ["Users redirect cleanly to corporate IdP", "JWT session minted under 500ms"],
        },
        headers=auth_headers,
    )
    assert created.status_code == 201
    req = created.json()
    assert len(req["acceptance_criteria"]) == 2

    # Soft duplicate returns duplicate_warning; strict duplicate rejects with 409
    soft_dup = client.post(
        f"/api/projects/{pid}/requirements",
        json={
            "requirement_title": "Single sign-on login",
            "requirement_description": "Duplicate candidate",
            "reject_duplicates": False,
        },
        headers=auth_headers,
    )
    assert soft_dup.status_code == 201
    assert soft_dup.json()["duplicate_warning"] is not None

    strict_dup = client.post(
        f"/api/projects/{pid}/requirements",
        json={
            "requirement_title": "Single sign-on login",
            "requirement_description": "Strict duplicate rejected",
            "reject_duplicates": True,
        },
        headers=auth_headers,
    )
    assert strict_dup.status_code == 409

    # Manual edit flips manually_edited=True & change_history, and survives safe_merge reanalysis
    edited = client.put(
        f"/api/requirements/{req['id']}",
        json={"requirement_description": "Custom manually refined SAML 2.0 flow."},
        headers=auth_headers,
    )
    assert edited.status_code == 200
    assert edited.json()["manually_edited"] is True
    assert len(edited.json()["change_history"]) >= 1

    filtered = client.get(
        f"/api/projects/{pid}/requirements?q=SAML&category=Security&priority=high",
        headers=auth_headers,
    )
    assert filtered.status_code == 200
    assert any(r["id"] == req["id"] for r in filtered.json())

    reanalysis = client.post(
        f"/api/analysis/{pid}",
        json={
            "content": "Users must register and manage billing subscriptions securely with fast responses.",
            "mode": "safe_merge",
        },
        headers=auth_headers,
    )
    assert reanalysis.status_code == 200
    re_reqs = reanalysis.json()["requirements"]
    assert any(r["id"] == req["id"] and "manually refined" in r["requirement_description"] for r in re_reqs)


def test_clarification_edit_reopen_contradiction_and_quality_metrics(
    client: TestClient, auth_headers: dict[str, str]
):
    proj = client.post(
        "/api/projects",
        json={"project_name": "Clarify App", "project_description": "Quality metrics test"},
        headers=auth_headers,
    ).json()
    pid = proj["id"]

    analysis = client.post(
        f"/api/analysis/{pid}",
        json={
            "content": (
                "Users must register and authenticate via Stripe checkout. "
                "The mobile app must work offline without internet yet remain fast for admins."
            )
        },
        headers=auth_headers,
    )
    assert analysis.status_code == 200
    body = analysis.json()
    assert body["quality_metrics"]["clarity_score"] > 0
    assert "Stripe payment gateway API" in body["dependencies"]
    assert any(q["id"] > 0 for q in body["clarification_questions"])

    q_id = body["clarification_questions"][0]["id"]
    ans1 = client.put(
        f"/api/clarifications/{q_id}/answer",
        json={"answer": "All actions run with login required over HTTPS.", "confirm_requirement": True},
        headers=auth_headers,
    )
    assert ans1.status_code == 200
    assert ans1.json()["status"] == "confirmed"

    # Edit answer cleanly and trigger contradiction conflict against prior confirmed requirements/answers
    ans2 = client.put(
        f"/api/clarifications/{q_id}/answer",
        json={
            "answer": "Actually users should sync via real-time live collaboration while using payment Stripe checkout.",
            "confirm_requirement": False,
        },
        headers=auth_headers,
    )
    assert ans2.status_code == 200
    assert ans2.json()["contradiction_warning"] is not None
    assert len(ans2.json()["history"]) >= 2

    reopened = client.post(f"/api/clarifications/{q_id}/reopen", headers=auth_headers)
    assert reopened.status_code == 200
    assert reopened.json()["status"] == "pending"


def test_duplicate_active_async_analysis_job_returns_409(
    client: TestClient, auth_headers: dict[str, str]
):
    proj = client.post(
        "/api/projects",
        json={"project_name": "Async Guard", "project_description": "Concurrency check"},
        headers=auth_headers,
    ).json()
    pid = proj["id"]

    db = get_test_sync_db()
    db["background_jobs"].insert_one(
        {
            "_id": "active-test-job",
            "id": "active-test-job",
            "user_id": proj["user_id"],
            "project_id": pid,
            "job_type": "ai_analysis",
            "status": "running",
            "attempts": 1,
            "created_at": utc_now(),
        }
    )

    res = client.post(
        f"/api/analysis/{pid}/async",
        json={"content": "Users must manage orders and generate invoices accurately."},
        headers=auth_headers,
    )
    assert res.status_code == 409


def test_brief_16_sections_optimistic_lock_regen_approve_compare_restore_and_exports(
    client: TestClient, auth_headers: dict[str, str]
):
    proj = client.post(
        "/api/projects",
        json={"project_name": "Brief Engine", "project_description": "Full 16-section brief"},
        headers=auth_headers,
    ).json()
    pid = proj["id"]

    client.post(
        f"/api/projects/{pid}/requirements",
        json={
            "requirement_title": "Automated invoice PDF export",
            "requirement_description": "Export invoices with UTF-8 currency symbols (€ / £).",
            "requirement_type": "functional",
            "category": "Functional",
            "priority": "high",
            "status": "confirmed",
            "acceptance_criteria": ["Generates valid PDF document under 2 seconds"],
        },
        headers=auth_headers,
    )

    gen = client.post(f"/api/projects/{pid}/brief/generate", headers=auth_headers)
    assert gen.status_code == 200
    brief_v1 = gen.json()
    assert brief_v1["version"] == 1
    assert brief_v1["approval_status"] == "draft"
    assert len(brief_v1["acceptance_criteria"]) >= 1
    assert len(brief_v1["implementation_considerations"]) >= 1

    # Optimistic locking mismatch rejected with 409
    stale = client.put(
        f"/api/projects/{pid}/brief",
        json={"project_overview": "Stale write", "expected_version": 99},
        headers=auth_headers,
    )
    assert stale.status_code == 409

    # Valid edit increments version to 2 and marks project_overview as edited
    edit = client.put(
        f"/api/projects/{pid}/brief",
        json={"project_overview": "Custom executive overview — UTF-8 € check", "expected_version": 1},
        headers=auth_headers,
    )
    assert edit.status_code == 200
    assert edit.json()["version"] == 2
    assert "project_overview" in edit.json()["edited_sections"]

    # Manual edit survives preserve_manual_edits regeneration
    regen_all = client.post(f"/api/projects/{pid}/brief/generate?preserve_manual_edits=true", headers=auth_headers)
    assert regen_all.status_code == 200
    assert regen_all.json()["project_overview"] == "Custom executive overview — UTF-8 € check"

    # Selective section regeneration refreshes project_overview cleanly
    regen_sec = client.post(
        f"/api/projects/{pid}/brief/regenerate-section",
        json={"section": "project_overview"},
        headers=auth_headers,
    )
    assert regen_sec.status_code == 200
    assert "project_overview" not in regen_sec.json()["edited_sections"]

    approved = client.post(f"/api/projects/{pid}/brief/approve", headers=auth_headers)
    assert approved.status_code == 200
    assert approved.json()["approval_status"] == "approved"

    diff = client.get(
        f"/api/projects/{pid}/brief/versions/compare?from_version=1&to_version=2",
        headers=auth_headers,
    )
    assert diff.status_code == 200
    assert diff.json()["changed_count"] >= 1

    restored = client.post(f"/api/projects/{pid}/brief/versions/2/restore", headers=auth_headers)
    assert restored.status_code == 200
    assert restored.json()["project_overview"] == "Custom executive overview — UTF-8 € check"

    # Export formats: PDF, DOCX, Markdown
    pdf = client.get(f"/api/projects/{pid}/brief/export?format=pdf", headers=auth_headers)
    assert pdf.status_code == 200
    assert pdf.content[:4] == b"%PDF"

    docx = client.get(f"/api/projects/{pid}/brief/export?format=docx", headers=auth_headers)
    assert docx.status_code == 200
    assert docx.content[:2] == b"PK"
    with zipfile.ZipFile(BytesIO(docx.content)) as zf:
        assert "word/document.xml" in zf.namelist()

    md = client.get(f"/api/projects/{pid}/brief/export?format=markdown", headers=auth_headers)
    assert md.status_code == 200
    assert "# Brief Engine" in md.text
    assert "## 10. Acceptance Criteria" in md.text


def test_organizations_invitations_collaboration_and_workspace_dashboard(client: TestClient):
    _, owner_headers = _register_and_login(
        client, name="Owner User", email="owner@org.com", role="Freelancer"
    )
    dev_id, dev_headers = _register_and_login(
        client, name="Dev Collaborator", email="dev@org.com", role="Freelancer"
    )
    other_id, other_headers = _register_and_login(
        client, name="Outsider User", email="outsider@org.com", role="Freelancer"
    )

    org = client.post("/api/organizations", json={"name": "Nova Agency"}, headers=owner_headers)
    assert org.status_code == 201
    org_id = org.json()["id"]

    # Create invitation for dev@org.com
    invite = client.post(
        f"/api/organizations/{org_id}/invitations",
        json={"email": "dev@org.com", "role": "Development Team"},
        headers=owner_headers,
    )
    assert invite.status_code == 201
    token = invite.json()["invite_token"]
    assert token

    # Wrong user cannot accept dev@org.com invite
    wrong_accept = client.post(
        "/api/organizations/invitations/accept",
        json={"token": token},
        headers=other_headers,
    )
    assert wrong_accept.status_code == 403

    # Expired invitation rejected cleanly
    db = get_test_sync_db()
    expired_raw = generate_opaque_token(24)
    db["organization_invitations"].insert_one(
        {
            "_id": 999,
            "id": 999,
            "organization_id": org_id,
            "email": "dev@org.com",
            "role": "Development Team",
            "token_hash": hash_opaque_token(expired_raw),
            "status": "pending",
            "invited_by_user_id": 1,
            "expires_at": utc_now() - timedelta(hours=2),
            "created_at": utc_now() - timedelta(hours=4),
        }
    )
    exp_res = client.post(
        "/api/organizations/invitations/accept",
        json={"token": expired_raw},
        headers=dev_headers,
    )
    assert exp_res.status_code == 400

    # Valid invite acceptance
    accept = client.post(
        "/api/organizations/invitations/accept",
        json={"token": token},
        headers=dev_headers,
    )
    assert accept.status_code == 200
    assert accept.json()["user_id"] == dev_id

    # Owner creates org project; collaborator reads it & adds req; outsider blocked
    proj = client.post(
        "/api/projects",
        json={"project_name": "Shared Client App", "project_description": "Org workspace", "organization_id": org_id},
        headers=owner_headers,
    ).json()
    pid = proj["id"]

    client.post(
        f"/api/projects/{pid}/members",
        json={"email": "dev@org.com", "role": "Development Team"},
        headers=owner_headers,
    )

    assert client.get(f"/api/projects/{pid}", headers=dev_headers).status_code == 200
    assert client.get(f"/api/projects/{pid}", headers=other_headers).status_code == 403
    assert client.delete(f"/api/projects/{pid}", headers=dev_headers).status_code == 403

    # Dashboard & activity log reflect real records
    dash = client.get("/api/workspace/dashboard", headers=owner_headers)
    assert dash.status_code == 200
    assert dash.json()["active_projects"] >= 1
    assert len(dash.json()["recent_activity"]) >= 1

    act = client.get(f"/api/projects/{pid}/activity", headers=owner_headers)
    assert act.status_code == 200
    assert len(act.json()) >= 1

    # Revoking project collaborator + org member immediately blocks access (403)
    assert (
        client.delete(f"/api/projects/{pid}/members/{dev_id}", headers=owner_headers).status_code == 204
    )
    assert client.delete(f"/api/organizations/{org_id}/members/{dev_id}", headers=owner_headers).status_code == 204
    assert client.get(f"/api/projects/{pid}", headers=dev_headers).status_code == 403
    assert other_id != dev_id
