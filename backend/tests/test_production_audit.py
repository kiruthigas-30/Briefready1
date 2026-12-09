import asyncio
from datetime import datetime, timezone

from fastapi.testclient import TestClient
import httpx
import pytest
from pymongo.errors import ConnectionFailure

from app.core.config import Settings, get_settings
from app.core.security import hash_password
from app.database.connection import _LOOP_CLIENTS, get_mongo_client, get_mongo_db
from app.main import app
from tests.conftest import get_test_sync_db


def test_vercel_production_env_autodetection_and_frontend_url(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_ENV", "production")
    monkeypatch.setenv("VERCEL_PROJECT_PRODUCTION_URL", "briefready1.vercel.app")
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.delenv("DEBUG", raising=False)
    monkeypatch.delenv("TRUST_PROXY_HEADERS", raising=False)

    s = Settings(
        _env_file=None,
        SECRET_KEY="x" * 48,
        MONGODB_URL="mongodb+srv://u:p@cluster.example.mongodb.net/?retryWrites=true&w=majority",
        CORS_ORIGINS="https://briefready1.vercel.app",
    )
    assert s.ENVIRONMENT == "production"
    assert s.is_production is True
    assert s.DEBUG is False
    assert s.TRUST_PROXY_HEADERS is True
    assert s.cookie_secure is True
    assert s.docs_enabled is False
    assert s.effective_frontend_base_url == "https://briefready1.vercel.app"
    s.validate_runtime_settings()


def test_async_mongo_client_isolates_across_multiple_event_loops():
    async def run_asgi_calls() -> tuple[int, int, int]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as ac:
            session_res = await ac.get("/api/auth/session")
            login_res = await ac.post(
                "/api/auth/login",
                json={"email": "missing@example.com", "password": "StrongPassword123!"},
            )
            forgot_res = await ac.post(
                "/api/auth/forgot-password",
                json={"email": "missing@example.com"},
            )
            return session_res.status_code, login_res.status_code, forgot_res.status_code

    # Run three completely separate event loops back-to-back (simulating Vercel serverless invocations)
    for _ in range(3):
        s_code, l_code, f_code = asyncio.run(run_asgi_calls())
        assert s_code == 200
        assert l_code == 401
        assert f_code == 200

    # Also verify stale mismatched-loop cache entries are automatically replaced rather than raising RuntimeError
    async def check_stale_replacement():
        running = asyncio.get_running_loop()
        client_now = get_mongo_client()
        other_loop = asyncio.new_event_loop()
        try:
            # Force a bogus cached entry where client._loop does not match running loop
            class StaleFakeClient:
                _loop = other_loop

            _LOOP_CLIENTS[running] = (StaleFakeClient(), get_settings().mongo_uri)  # type: ignore[assignment]
            refreshed = get_mongo_client()
            assert refreshed is not None
            assert getattr(refreshed, "_loop", None) in (None, running)
            db = get_mongo_db("briefready_test")
            assert await db["users"].find_one({"id": -12345}) is None
            assert getattr(refreshed, "_loop", None) is running
        finally:
            other_loop.close()
            assert client_now is not None

    asyncio.run(check_stale_replacement())


def test_legacy_user_doc_corrupt_hash_and_bcrypt_byte_limit(client: TestClient):
    db = get_test_sync_db()
    db["users"].insert_one(
        {
            "_id": 9001,
            "id": 9001,
            "full_name": "Legacy User",
            "email": "legacy@example.com",
            "hashed_password": hash_password("LegacyPass123!"),
            "workspace_name": None,
            "role": "Freelancer",
            "email_verified": False,
            "token_version": 1,
            "created_at": datetime.now(timezone.utc),
            # Deliberately omit updated_at to simulate legacy MongoDB documents
        }
    )

    login_res = client.post(
        "/api/auth/login",
        json={"email": "legacy@example.com", "password": "LegacyPass123!", "remember": False},
    )
    assert login_res.status_code == 200, login_res.text
    assert login_res.json()["user"]["workspace_name"] == "Default Workspace"

    session_res = client.get("/api/auth/session")
    assert session_res.status_code == 200, session_res.text
    assert session_res.json()["authenticated"] is True

    # Corrupt hash returns clean 401 rather than 500
    db["users"].insert_one(
        {
            "_id": 9002,
            "id": 9002,
            "full_name": "Corrupt Hash User",
            "email": "corrupt@example.com",
            "hashed_password": "not-a-valid-bcrypt-hash",
            "workspace_name": "Test",
            "role": "Client",
            "email_verified": True,
            "token_version": 1,
        }
    )
    bad_hash_login = client.post(
        "/api/auth/login",
        json={"email": "corrupt@example.com", "password": "LegacyPass123!", "remember": False},
    )
    assert bad_hash_login.status_code == 401

    # >72-byte password returns clean 422 validation error instead of bcrypt ValueError 500
    too_long_pw = "A" * 80
    reg_long = client.post(
        "/api/auth/register",
        json={
            "fullName": "Long Password User",
            "workEmail": "longpw@example.com",
            "password": too_long_pw,
            "confirmPassword": too_long_pw,
            "workspaceName": "Lab",
            "role": "Freelancer",
            "terms": True,
        },
    )
    assert reg_long.status_code == 422


def test_database_failure_and_forwarded_proxy_origin(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    from app.database import connection

    class BrokenCollection:
        async def find_one(self, *args, **kwargs):
            raise ConnectionFailure("Simulated MongoDB outage")

    class BrokenDB:
        def __getitem__(self, _name: str):
            return BrokenCollection()

    async def broken_get_db():
        yield BrokenDB()

    app.dependency_overrides[connection.get_db] = broken_get_db
    try:
        r_login = client.post(
            "/api/auth/login",
            json={"email": "a@example.com", "password": "StrongPassword123!"},
        )
        assert r_login.status_code == 503
        r_forgot = client.post("/api/auth/forgot-password", json={"email": "a@example.com"})
        assert r_forgot.status_code == 503
    finally:
        app.dependency_overrides.pop(connection.get_db, None)

    # Same-origin proxy header (Host / X-Forwarded-Host) allows cookie POST without false 403
    client.post(
        "/api/auth/register",
        json={
            "fullName": "Proxy User",
            "workEmail": "proxy@example.com",
            "password": "StrongPassword123!",
            "confirmPassword": "StrongPassword123!",
            "workspaceName": "Proxy WS",
            "role": "Freelancer",
            "terms": True,
        },
    )
    client.post(
        "/api/auth/login",
        json={"email": "proxy@example.com", "password": "StrongPassword123!", "remember": False},
    )
    allowed = client.post(
        "/api/projects",
        headers={
            "Origin": "https://briefready1.vercel.app",
            "X-Forwarded-Host": "briefready1.vercel.app",
        },
        json={"project_name": "Proxy Allowed Project", "project_description": "Test"},
    )
    assert allowed.status_code == 201, allowed.text

    blocked = client.post(
        "/api/projects",
        headers={
            "Origin": "https://evil-attacker.example.com",
            "X-Forwarded-Host": "briefready1.vercel.app",
        },
        json={"project_name": "Blocked Project", "project_description": "Test"},
    )
    assert blocked.status_code == 403
