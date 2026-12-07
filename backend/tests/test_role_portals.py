from fastapi.testclient import TestClient


def _register(client: TestClient, email: str, role: str):
    return client.post(
        "/api/auth/register",
        json={
            "fullName": f"{role} Tester",
            "workEmail": email,
            "password": "StrongPassword123!",
            "confirmPassword": "StrongPassword123!",
            "workspaceName": f"{role} Workspace",
            "role": role,
            "terms": True,
        },
    )


def test_legacy_roles_rejected_on_new_registration(client: TestClient):
    for legacy_role in ("Project Manager", "Development Team", "Client / Reviewer"):
        res = _register(client, f"{legacy_role.lower().replace(' ', '')}@example.com", legacy_role)
        assert res.status_code == 422


def test_role_specific_login_and_dashboard_rbac(client: TestClient):
    assert _register(client, "free@example.com", "Freelancer").status_code == 201
    assert _register(client, "cli@example.com", "Client").status_code == 201

    # Mismatched portal logins are rejected with 403
    wrong_free = client.post(
        "/api/auth/login",
        json={"email": "cli@example.com", "password": "StrongPassword123!", "expected_role": "Freelancer"},
    )
    assert wrong_free.status_code == 403

    wrong_cli = client.post(
        "/api/auth/login",
        json={"email": "free@example.com", "password": "StrongPassword123!", "expected_role": "Client"},
    )
    assert wrong_cli.status_code == 403

    # Valid portal logins succeed
    free_login = client.post(
        "/api/auth/login",
        json={"email": "free@example.com", "password": "StrongPassword123!", "expected_role": "Freelancer"},
    )
    assert free_login.status_code == 200
    free_headers = {"Authorization": f"Bearer {free_login.json()['access_token']}"}

    cli_login = client.post(
        "/api/auth/login",
        json={"email": "cli@example.com", "password": "StrongPassword123!", "expected_role": "Client"},
    )
    assert cli_login.status_code == 200
    cli_headers = {"Authorization": f"Bearer {cli_login.json()['access_token']}"}

    # Dashboard RBAC enforcement
    assert client.get("/api/users/freelancer/dashboard", headers=free_headers).status_code == 200
    assert client.get("/api/users/freelancer/dashboard", headers=cli_headers).status_code == 403

    assert client.get("/api/users/client/dashboard", headers=cli_headers).status_code == 200
    assert client.get("/api/users/client/dashboard", headers=free_headers).status_code == 403
