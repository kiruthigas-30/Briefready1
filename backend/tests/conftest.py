import os

os.environ["ENVIRONMENT"] = "test"
os.environ["MONGODB_DB_NAME"] = "briefready_test"
os.environ["SECRET_KEY"] = "pytest-secret-key-for-briefready-at-least-32-bytes"
os.environ["GEMINI_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""
os.environ["ALLOW_AI_FALLBACK"] = "true"
os.environ["AI_PROVIDER"] = "gemini"

from fastapi.testclient import TestClient
from pymongo import MongoClient
import pytest

from app.core.config import get_settings
from app.core.dependencies import reset_rate_limits
from app.database.models import COLLECTION_NAMES
from app.main import app

_SYNC_CLIENT: MongoClient | None = None


def get_test_sync_db():
    global _SYNC_CLIENT
    settings = get_settings()
    assert settings.MONGODB_DB_NAME == "briefready_test", (
        f"Refusing to run tests against non-test DB: {settings.MONGODB_DB_NAME!r}"
    )
    if _SYNC_CLIENT is None:
        _SYNC_CLIENT = MongoClient(
            settings.mongo_uri,
            tz_aware=True,
            connectTimeoutMS=settings.MONGODB_CONNECT_TIMEOUT_MS,
            serverSelectionTimeoutMS=settings.MONGODB_SERVER_SELECTION_TIMEOUT_MS,
        )
    return _SYNC_CLIENT[settings.MONGODB_DB_NAME]


def _clear_test_collections() -> None:
    db = get_test_sync_db()
    existing = set(db.list_collection_names())
    for col in (*COLLECTION_NAMES, "counters"):
        if col in existing:
            db[col].delete_many({})


@pytest.fixture(scope="session", autouse=True)
def cleanup_mongo_session():
    yield
    global _SYNC_CLIENT
    if _SYNC_CLIENT is not None:
        _SYNC_CLIENT.close()
        _SYNC_CLIENT = None


@pytest.fixture(autouse=True)
def reset_database():
    get_settings.cache_clear()
    reset_rate_limits()
    _clear_test_collections()
    yield
    _clear_test_collections()
    get_settings.cache_clear()


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def auth_headers(client: TestClient) -> dict[str, str]:
    reg = client.post(
        "/api/auth/register",
        json={
            "fullName": "Alice Designer",
            "workEmail": "alice@studio.com",
            "password": "StrongPassword123!",
            "confirmPassword": "StrongPassword123!",
            "workspaceName": "Alice Studio",
            "role": "Project Manager",
            "terms": True,
        },
    )
    assert reg.status_code == 201
    login = client.post(
        "/api/auth/login",
        json={"email": "alice@studio.com", "password": "StrongPassword123!", "remember": False},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
