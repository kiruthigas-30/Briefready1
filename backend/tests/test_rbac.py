from fastapi.testclient import TestClient

from tests.conftest import get_test_sync_db


def _register_and_login(client: TestClient, email: str, role: str) -> dict[str, str]:
    reg = client.post(
        "/api/auth/register",
        json={
            "fullName": f"{role} User",
            "workEmail": email,
            "password": "Password123!",
            "confirmPassword": "Password123!",
            "workspaceName": "RBAC Workspace",
            "role": role,
            "terms": True,
        },
    )
    assert reg.status_code == 201
    login = client.post(
        "/api/auth/login",
        json={"email": email, "password": "Password123!", "remember": False},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_rbac_permissions_and_privilege_escalation_blocked(client: TestClient):
    reviewer_headers = _register_and_login(client, "reviewer@example.com", "Client")
    dev_headers = _register_and_login(client, "dev@example.com", "Freelancer")
    get_test_sync_db()["users"].update_one(
        {"email": "dev@example.com"},
        {"$set": {"role": "Development Team"}},
    )
    pm_headers = _register_and_login(client, "pm@example.com", "Freelancer")

    # Client cannot self-escalate role through profile update
    esc = client.put(
        "/api/users/me",
        json={"role": "Freelancer"},
        headers=reviewer_headers,
    )
    assert esc.status_code == 403

    # Non-escalating profile update succeeds
    same_role = client.put(
        "/api/users/me",
        json={"full_name": "Updated Reviewer", "role": "Client"},
        headers=reviewer_headers,
    )
    assert same_role.status_code == 200
    assert same_role.json()["full_name"] == "Updated Reviewer"

    # Permission introspection matches role
    perms_res = client.get("/api/users/me/permissions", headers=reviewer_headers)
    assert perms_res.status_code == 200
    assert "clarification:answer" in perms_res.json()["permissions"]
    assert "requirement:validate" not in perms_res.json()["permissions"]

    # Client can create a project, submit conversation, ask/answer clarifications, and generate briefs,
    # but cannot edit/validate/delete requirements, run AI analysis, edit briefs manually, or delete projects.
    rev_proj = client.post(
        "/api/projects",
        json={"project_name": "Reviewer Project", "project_description": "Review scope"},
        headers=reviewer_headers,
    )
    assert rev_proj.status_code == 201
    rev_pid = rev_proj.json()["id"]

    assert (
        client.post(
            f"/api/projects/{rev_pid}/conversations",
            json={"original_content": "Client review notes requiring clarification."},
            headers=reviewer_headers,
        ).status_code
        == 201
    )
    clar = client.post(
        f"/api/projects/{rev_pid}/clarifications",
        json={"question": "Should SSO be enabled for reviewers?", "reason": "Access flow"},
        headers=reviewer_headers,
    )
    assert clar.status_code == 201
    assert (
        client.put(
            f"/api/clarifications/{clar.json()['id']}/answer",
            json={"answer": "Yes, enable Google SSO."},
            headers=reviewer_headers,
        ).status_code
        == 200
    )

    assert (
        client.post(
            f"/api/analysis/{rev_pid}",
            json={"content": "Build web portal with SSO login and dashboard."},
            headers=reviewer_headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/projects/{rev_pid}/requirements",
            json={"requirement_title": "SSO", "requirement_description": "Add SSO login"},
            headers=reviewer_headers,
        ).status_code
        == 403
    )
    assert client.post(f"/api/projects/{rev_pid}/brief/generate", headers=reviewer_headers).status_code == 200
    assert (
        client.put(
            f"/api/projects/{rev_pid}/brief",
            json={"executive_summary": "Unauthorized client override"},
            headers=reviewer_headers,
        ).status_code
        == 403
    )
    assert client.delete(f"/api/projects/{rev_pid}", headers=reviewer_headers).status_code == 403

    # Development Team can create/edit requirements and generate briefs,
    # but cannot validate/approve requirements, edit Executive Briefs, or delete projects.
    dev_proj = client.post(
        "/api/projects",
        json={"project_name": "Dev Project", "project_description": "Tech build"},
        headers=dev_headers,
    )
    assert dev_proj.status_code == 201
    dev_pid = dev_proj.json()["id"]

    dev_req = client.post(
        f"/api/projects/{dev_pid}/requirements",
        json={"requirement_title": "API Rate Limiting", "requirement_description": "Enforce 30 rpm"},
        headers=dev_headers,
    )
    assert dev_req.status_code == 201
    dev_rid = dev_req.json()["id"]

    assert client.post(f"/api/requirements/{dev_rid}/validate", headers=dev_headers).status_code == 403
    assert client.delete(f"/api/requirements/{dev_rid}", headers=dev_headers).status_code == 403
    assert client.post(f"/api/projects/{dev_pid}/brief/generate", headers=dev_headers).status_code == 200
    assert (
        client.put(
            f"/api/projects/{dev_pid}/brief",
            json={"executive_summary": "Unauthorized override"},
            headers=dev_headers,
        ).status_code
        == 403
    )
    assert client.delete(f"/api/projects/{dev_pid}", headers=dev_headers).status_code == 403

    # Cross-user ownership still returns 403 even for Project Manager
    assert client.get(f"/api/projects/{dev_pid}", headers=pm_headers).status_code == 403
    assert client.post(f"/api/requirements/{dev_rid}/validate", headers=pm_headers).status_code == 403
