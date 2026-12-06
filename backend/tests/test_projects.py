from fastapi.testclient import TestClient

from tests.conftest import get_test_sync_db


def test_project_crud_and_ownership(client: TestClient, auth_headers: dict[str, str]):
    # Create project with empty description
    created = client.post(
        "/api/projects",
        json={
            "project_name": "Clothing E-Commerce Platform",
            "project_description": "",
        },
        headers=auth_headers,
    )
    assert created.status_code == 201
    project = created.json()
    project_id = project["id"]

    # Generate analysis, clarification, and PDF export before brief exists
    analysis = client.post(
        f"/api/analysis/{project_id}",
        json={"content": "Users must register and pay online. The site should load quickly and launch ASAP."},
        headers=auth_headers,
    )
    assert analysis.status_code == 200
    q_id = analysis.json()["clarification_questions"][0]["id"]
    req_id = analysis.json()["requirements"][0]["id"]

    # Empty clarification answer rejected
    empty_ans = client.put(
        f"/api/clarifications/{q_id}/answer",
        json={"answer": "", "confirm_requirement": False},
        headers=auth_headers,
    )
    assert empty_ans.status_code == 422

    # PDF export works even when no brief has been manually generated yet
    auto_pdf = client.get(f"/api/projects/{project_id}/brief/export", headers=auth_headers)
    assert auto_pdf.status_code == 200
    assert auto_pdf.content[:4] == b"%PDF"

    # List projects
    listing = client.get("/api/projects", headers=auth_headers)
    assert listing.status_code == 200
    assert len(listing.json()) == 1

    # Update project
    updated = client.put(
        f"/api/projects/{project_id}",
        json={"project_name": "Updated Storefront", "project_status": "analysed"},
        headers=auth_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["project_name"] == "Updated Storefront"

    # Second user cannot access Alice's project or any child resources
    client.post(
        "/api/auth/register",
        json={
            "fullName": "Bob Intruder",
            "workEmail": "bob@other.com",
            "password": "Password123!",
            "confirmPassword": "Password123!",
            "workspaceName": "Bob Co",
            "role": "Development Team",
            "terms": True,
        },
    )
    bob_login = client.post(
        "/api/auth/login",
        json={"email": "bob@other.com", "password": "Password123!", "remember": False},
    )
    bob_headers = {"Authorization": f"Bearer {bob_login.json()['access_token']}"}

    assert client.get(f"/api/projects/{project_id}", headers=bob_headers).status_code == 403
    assert client.delete(f"/api/projects/{project_id}", headers=bob_headers).status_code == 403
    assert client.get(f"/api/projects/{project_id}/conversations", headers=bob_headers).status_code == 403
    assert client.get(f"/api/analysis/{project_id}", headers=bob_headers).status_code == 403
    assert client.get(f"/api/projects/{project_id}/requirements", headers=bob_headers).status_code == 403
    assert client.put(f"/api/requirements/{req_id}", json={"priority": "low"}, headers=bob_headers).status_code == 403
    assert client.put(f"/api/clarifications/{q_id}/answer", json={"answer": "Hijack"}, headers=bob_headers).status_code == 403
    assert client.get(f"/api/projects/{project_id}/brief", headers=bob_headers).status_code == 403

    # Owner deletes project -> verify cascading deletion leaves zero orphaned child rows
    assert client.delete(f"/api/projects/{project_id}", headers=auth_headers).status_code == 204
    assert client.get(f"/api/projects/{project_id}", headers=auth_headers).status_code == 404

    db = get_test_sync_db()
    for col in (
        "conversations",
        "requirements",
        "ambiguities",
        "conflicts",
        "clarification_questions",
        "project_briefs",
        "brief_versions",
        "analysis_runs",
    ):
        assert db[col].count_documents({"project_id": project_id}) == 0
