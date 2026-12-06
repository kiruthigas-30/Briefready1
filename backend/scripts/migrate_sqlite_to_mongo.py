"""Idempotent SQLite -> MongoDB Atlas migration script for BriefReady.

Usage (from backend/):
    python scripts/migrate_sqlite_to_mongo.py
    python scripts/migrate_sqlite_to_mongo.py --sqlite-path briefready.db --mongo-db briefready
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys
from typing import Any

# Ensure backend/ is importable when running as `python scripts/migrate_sqlite_to_mongo.py`
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from pymongo import AsyncMongoClient, ReturnDocument
from pydantic import BaseModel

from app.core.config import get_settings
from app.database.models import (
    COLLECTION_NAMES,
    AmbiguityDocument,
    AnalysisRunDocument,
    BackgroundJobDocument,
    BriefVersionDocument,
    ClarificationQuestionDocument,
    ConflictDocument,
    ConversationDocument,
    EmailVerificationTokenDocument,
    PasswordResetTokenDocument,
    ProjectBriefDocument,
    ProjectDocument,
    RefreshTokenDocument,
    RequirementDocument,
    RevokedTokenDocument,
    UploadedFileDocument,
    UserDocument,
    ensure_collections_and_indexes,
)

MODEL_MAP: dict[str, type[BaseModel]] = {
    "users": UserDocument,
    "revoked_tokens": RevokedTokenDocument,
    "refresh_tokens": RefreshTokenDocument,
    "password_reset_tokens": PasswordResetTokenDocument,
    "email_verification_tokens": EmailVerificationTokenDocument,
    "projects": ProjectDocument,
    "conversations": ConversationDocument,
    "requirements": RequirementDocument,
    "ambiguities": AmbiguityDocument,
    "conflicts": ConflictDocument,
    "clarification_questions": ClarificationQuestionDocument,
    "project_briefs": ProjectBriefDocument,
    "brief_versions": BriefVersionDocument,
    "analysis_runs": AnalysisRunDocument,
    "uploaded_files": UploadedFileDocument,
    "background_jobs": BackgroundJobDocument,
}

DATETIME_FIELDS: set[str] = {
    "created_at",
    "updated_at",
    "email_verified_at",
    "accepted_terms_at",
    "expires_at",
    "revoked_at",
    "used_at",
    "generated_at",
    "started_at",
    "completed_at",
}

BOOL_FIELDS: set[str] = {"email_verified", "is_fallback"}

JSON_LIST_FIELDS: set[str] = {
    "project_objectives",
    "target_users",
    "scope",
    "out_of_scope",
    "functional_requirements",
    "non_functional_requirements",
    "assumptions",
    "constraints",
    "dependencies",
    "unresolved_questions",
    "risks_and_recommendations",
}

JSON_DICT_FIELDS: set[str] = {"snapshot", "result_snapshot", "result_summary"}


def _parse_dt(val: Any) -> OptionalDt:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.replace(tzinfo=timezone.utc) if val.tzinfo is None else val.astimezone(timezone.utc)
    if isinstance(val, str):
        text = val.strip()
        if not text:
            return None
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        dt = datetime.fromisoformat(text)
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
    raise ValueError(f"Unsupported datetime value: {val!r}")


OptionalDt = datetime | None


def _coerce_row(collection: str, raw_row: sqlite3.Row) -> dict[str, Any]:
    data = dict(raw_row)
    for key in list(data.keys()):
        val = data[key]
        if key in DATETIME_FIELDS:
            data[key] = _parse_dt(val)
        elif key in BOOL_FIELDS:
            data[key] = bool(val)
        elif key in JSON_LIST_FIELDS:
            if val is None:
                data[key] = []
            elif isinstance(val, str):
                parsed = json.loads(val)
                data[key] = parsed if isinstance(parsed, list) else []
            elif isinstance(val, list):
                data[key] = val
            else:
                data[key] = []
        elif key in JSON_DICT_FIELDS:
            if val is None:
                data[key] = None if key == "result_summary" else {}
            elif isinstance(val, str):
                parsed = json.loads(val)
                if isinstance(parsed, dict):
                    data[key] = parsed
                else:
                    data[key] = None if key == "result_summary" else {}
            elif isinstance(val, dict):
                data[key] = val
            else:
                data[key] = None if key == "result_summary" else {}

    model_cls = MODEL_MAP[collection]
    model_obj = model_cls.model_validate(data)
    payload = model_obj.model_dump()
    return {"_id": payload["id"], **payload}


async def migrate_sqlite_to_mongo(
    sqlite_path: Path,
    mongo_uri: str,
    mongo_db_name: str,
    *,
    verify_only: bool = False,
) -> dict[str, dict[str, int | bool]]:
    if not sqlite_path.is_file():
        raise FileNotFoundError(f"SQLite database not found: {sqlite_path}")

    conn = sqlite3.connect(f"file:{sqlite_path.resolve()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    client: AsyncMongoClient | None = None

    try:
        existing_tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }

        client = AsyncMongoClient(
            mongo_uri,
            tz_aware=True,
            connectTimeoutMS=10000,
            serverSelectionTimeoutMS=10000,
        )
        db = client[mongo_db_name]
        await client.admin.command("ping")
        if not verify_only:
            await ensure_collections_and_indexes(db)

        summary: dict[str, dict[str, int | bool]] = {}

        for col in COLLECTION_NAMES:
            if col not in existing_tables:
                mongo_count = await db[col].count_documents({})
                summary[col] = {"sqlite": 0, "mongo": mongo_count, "upserted": 0, "match": mongo_count == 0}
                continue

            rows = conn.execute(f'SELECT * FROM "{col}"').fetchall()
            sqlite_count = len(rows)
            upserted = 0
            max_int_id = 0

            if not verify_only:
                for row in rows:
                    doc = _coerce_row(col, row)
                    if col != "background_jobs" and isinstance(doc["id"], int):
                        if doc["id"] > max_int_id:
                            max_int_id = doc["id"]
                    res = await db[col].replace_one({"_id": doc["_id"]}, doc, upsert=True)
                    if res.upserted_id is not None or res.modified_count > 0:
                        upserted += 1

                if col != "background_jobs" and max_int_id > 0:
                    await db["counters"].find_one_and_update(
                        {"_id": col},
                        {"$max": {"seq": max_int_id}},
                        upsert=True,
                        return_document=ReturnDocument.AFTER,
                    )

            mongo_count = await db[col].count_documents({})
            summary[col] = {
                "sqlite": sqlite_count,
                "mongo": mongo_count,
                "upserted": upserted,
                "match": mongo_count >= sqlite_count if not verify_only else mongo_count == sqlite_count,
            }

        return summary
    finally:
        conn.close()
        if client is not None:
            await client.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Migrate BriefReady SQLite data to MongoDB Atlas")
    parser.add_argument(
        "--sqlite-path",
        type=Path,
        default=BACKEND_DIR / "briefready.db",
        help="Path to source SQLite database (default: backend/briefready.db)",
    )
    parser.add_argument(
        "--mongo-db",
        type=str,
        default=None,
        help="Target MongoDB database name (defaults to settings.MONGODB_DB_NAME)",
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Compare SQLite row counts vs MongoDB document counts without writing",
    )
    args = parser.parse_args()

    settings = get_settings()
    target_db = (args.mongo_db or settings.MONGODB_DB_NAME).strip()
    summary = asyncio.run(
        migrate_sqlite_to_mongo(
            sqlite_path=args.sqlite_path,
            mongo_uri=settings.mongo_uri,
            mongo_db_name=target_db,
            verify_only=args.verify_only,
        )
    )

    print(f"Target MongoDB database: {target_db}")
    print(f"{'Collection':<28} {'SQLite':>8} {'MongoDB':>8} {'Status':>10}")
    print("-" * 58)
    all_ok = True
    for col, stats in summary.items():
        status_txt = "OK" if stats["match"] else "MISMATCH"
        if not stats["match"]:
            all_ok = False
        print(f"{col:<28} {stats['sqlite']:>8} {stats['mongo']:>8} {status_txt:>10}")

    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
