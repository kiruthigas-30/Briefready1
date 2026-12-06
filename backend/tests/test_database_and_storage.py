import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3

from fastapi.testclient import TestClient
from pymongo.errors import DuplicateKeyError, WriteError
import pytest

from app.core.config import get_settings
from app.database.connection import get_mongo_db
from app.database.models import (
    COLLECTION_NAMES,
    ensure_collections_and_indexes,
    next_id,
)
from app.services.file_service import resolve_upload_file_path
from app.utils.validators import sanitize_filename
from scripts.migrate_sqlite_to_mongo import migrate_sqlite_to_mongo
from tests.conftest import get_test_sync_db


def test_mongodb_collections_indexes_and_jsonschema_validation(client: TestClient):
    # Ensure TestClient lifespan initialized collections & indexes cleanly
    ready = client.get("/health/ready")
    assert ready.status_code == 200
    assert ready.json()["database"] == "ok"

    db = get_test_sync_db()
    existing = set(db.list_collection_names())
    for col in (*COLLECTION_NAMES, "counters"):
        assert col in existing, f"Missing expected MongoDB collection: {col}"

    # Verify unique indexes exist
    user_indexes = db["users"].index_information()
    assert "ux_users_email" in user_indexes
    assert user_indexes["ux_users_email"].get("unique") is True
    assert "ux_project_briefs_project_id" in db["project_briefs"].index_information()

    # Verify server-side $jsonSchema validator rejects invalid document shape
    with pytest.raises(WriteError):
        db["users"].insert_one({"_id": 9999, "id": "not-an-int", "email": "bad@example.com"})

    # Verify duplicate email raises DuplicateKeyError
    now = datetime.now(timezone.utc)
    valid_user = {
        "_id": 9001,
        "id": 9001,
        "full_name": "Schema User",
        "email": "schema-dup@example.com",
        "hashed_password": "hash",
        "workspace_name": "WS",
        "role": "Freelancer",
        "email_verified": True,
        "email_verified_at": now,
        "token_version": 1,
        "accepted_terms_at": now,
        "created_at": now,
        "updated_at": now,
    }
    db["users"].insert_one(valid_user)
    with pytest.raises(DuplicateKeyError):
        db["users"].insert_one({**valid_user, "_id": 9002, "id": 9002})


def test_sqlite_to_mongo_idempotent_migration(tmp_path: Path):
    sqlite_path = tmp_path / "legacy_source.db"
    con = sqlite3.connect(sqlite_path)
    con.executescript(
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            hashed_password TEXT NOT NULL,
            workspace_name TEXT NOT NULL,
            role TEXT NOT NULL,
            email_verified INTEGER NOT NULL DEFAULT 0,
            email_verified_at TEXT,
            token_version INTEGER NOT NULL DEFAULT 1,
            accepted_terms_at TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE projects (
            id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL,
            project_name TEXT NOT NULL,
            project_description TEXT NOT NULL,
            project_status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE requirements (
            id INTEGER PRIMARY KEY,
            project_id INTEGER NOT NULL,
            conversation_id INTEGER,
            requirement_title TEXT NOT NULL,
            requirement_description TEXT NOT NULL,
            requirement_type TEXT NOT NULL,
            category TEXT NOT NULL,
            priority TEXT NOT NULL,
            confidence_score REAL NOT NULL,
            status TEXT NOT NULL,
            source_reference TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE project_briefs (
            id INTEGER PRIMARY KEY,
            project_id INTEGER NOT NULL UNIQUE,
            project_overview TEXT NOT NULL,
            executive_summary TEXT NOT NULL,
            problem_statement TEXT NOT NULL,
            project_objectives TEXT NOT NULL,
            target_users TEXT NOT NULL,
            scope TEXT NOT NULL,
            out_of_scope TEXT NOT NULL,
            functional_requirements TEXT NOT NULL,
            non_functional_requirements TEXT NOT NULL,
            assumptions TEXT NOT NULL,
            constraints TEXT NOT NULL,
            dependencies TEXT NOT NULL,
            unresolved_questions TEXT NOT NULL,
            risks_and_recommendations TEXT NOT NULL,
            generated_by TEXT NOT NULL,
            generated_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """
    )
    now = datetime.now(timezone.utc).isoformat()
    con.execute(
        "INSERT INTO users VALUES (5, 'Legacy User', 'legacy@example.com', 'hash', 'Legacy WS', 'Freelancer', 1, ?, 1, ?, ?, ?)",
        (now, now, now, now),
    )
    con.execute(
        "INSERT INTO projects VALUES (7, 5, 'Legacy Project', 'Desc', 'draft', ?, ?)",
        (now, now),
    )
    con.execute(
        "INSERT INTO requirements VALUES (12, 7, NULL, 'User Login', 'Support email login', 'functional', 'Auth', 'high', 0.9, 'confirmed', 'turn 1', ?, ?)",
        (now, now),
    )
    con.execute(
        "INSERT INTO project_briefs VALUES (3, 7, 'Overview', 'Summary', 'Problem', '[\"Obj 1\"]', '[\"PM\"]', '[\"MVP\"]', '[]', '[\"User Login\"]', '[]', '[]', '[]', '[]', '[]', '[]', 'deterministic', ?, ?)",
        (now, now),
    )
    con.commit()
    con.close()

    settings = get_settings()

    async def _run_twice():
        first = await migrate_sqlite_to_mongo(sqlite_path, settings.mongo_uri, settings.MONGODB_DB_NAME)
        second = await migrate_sqlite_to_mongo(sqlite_path, settings.mongo_uri, settings.MONGODB_DB_NAME)
        async_db = get_mongo_db(settings.MONGODB_DB_NAME)
        await ensure_collections_and_indexes(async_db)
        new_user_seq = await next_id(async_db, "users")
        return first, second, new_user_seq

    first, second, new_user_seq = asyncio.run(_run_twice())
    assert first["users"]["sqlite"] == 1 and first["users"]["mongo"] == 1
    assert first["projects"]["mongo"] == 1
    assert first["requirements"]["mongo"] == 1
    assert first["project_briefs"]["mongo"] == 1

    # Idempotent rerun creates zero duplicates
    assert second["users"]["mongo"] == 1
    assert second["projects"]["mongo"] == 1
    assert second["requirements"]["mongo"] == 1
    assert second["project_briefs"]["mongo"] == 1
    assert new_user_seq == 6

    db = get_test_sync_db()
    migrated_brief = db["project_briefs"].find_one({"id": 3})
    assert migrated_brief is not None and migrated_brief["project_objectives"] == ["Obj 1"]


def test_file_lifecycle_traversal_protection_and_cleanup(
    client: TestClient, auth_headers: dict[str, str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))
    get_settings.cache_clear()

    # Path traversal sanitization
    sanitized = sanitize_filename("../../etc/passwd.txt")
    assert ".." not in sanitized and "/" not in sanitized and "\\" not in sanitized

    proj = client.post(
        "/api/projects",
        json={"project_name": "File Lifecycle", "project_description": "Files test"},
        headers=auth_headers,
    )
    pid = proj.json()["id"]

    up = client.post(
        f"/api/projects/{pid}/conversations/upload",
        files={"file": ("../../evil/notes.txt", b"Client requires invoice export.", "text/plain")},
        data={"save_immediately": "true"},
        headers=auth_headers,
    )
    assert up.status_code == 201

    listing = client.get(f"/api/projects/{pid}/files", headers=auth_headers)
    assert listing.status_code == 200
    assert len(listing.json()) == 1
    file_id = listing.json()[0]["id"]
    assert listing.json()[0]["original_filename"] == "notes.txt"

    # Authorized download succeeds with nosniff
    dl = client.get(f"/api/files/{file_id}/download", headers=auth_headers)
    assert dl.status_code == 200
    assert dl.headers.get("x-content-type-options") == "nosniff"
    assert b"invoice export" in dl.content

    # Cross-user download is blocked (403)
    client.post(
        "/api/auth/register",
        json={
            "fullName": "Other User",
            "workEmail": "otherfiles@example.com",
            "password": "Password123!",
            "confirmPassword": "Password123!",
            "workspaceName": "Other WS",
            "role": "Freelancer",
            "terms": True,
        },
    )
    other_login = client.post(
        "/api/auth/login",
        json={"email": "otherfiles@example.com", "password": "Password123!", "remember": False},
    )
    other_headers = {"Authorization": f"Bearer {other_login.json()['access_token']}"}
    assert client.get(f"/api/files/{file_id}/download", headers=other_headers).status_code == 403

    # Create an unreferenced orphan file and an expired revoked token -> cleanup removes only orphan + expired token
    orphan = upload_dir / "orphan_unreferenced.txt"
    orphan.write_text("stale", encoding="utf-8")
    db = get_test_sync_db()
    db["revoked_tokens"].insert_one(
        {
            "_id": 9001,
            "id": 9001,
            "jti": "expired-test-jti",
            "expires_at": datetime.now(timezone.utc) - timedelta(days=2),
            "revoked_at": datetime.now(timezone.utc) - timedelta(days=2),
        }
    )

    cleanup = client.post("/api/files/cleanup", headers=auth_headers)
    assert cleanup.status_code == 200
    assert cleanup.json()["orphan_files_removed"] == 1
    assert cleanup.json()["expired_tokens_pruned"] >= 1
    assert not orphan.exists()

    # Referenced file still exists on disk until project is deleted
    assert len(list(upload_dir.iterdir())) == 1
    assert client.delete(f"/api/projects/{pid}", headers=auth_headers).status_code == 204
    assert len(list(upload_dir.iterdir())) == 0

    # Safe path resolution blocks traversal outside upload_dir
    resolved = resolve_upload_file_path("../../outside.txt")
    assert resolved.parent == upload_dir.resolve()
