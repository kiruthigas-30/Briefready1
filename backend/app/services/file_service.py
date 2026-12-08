import asyncio
import logging
from pathlib import Path
from typing import Iterable

from fastapi import HTTPException, status
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import get_settings
from app.database.models import utc_now

logger = logging.getLogger("briefready.files")


def resolve_upload_file_path(stored_filename: str) -> Path:
    """Resolve a stored upload filename strictly within UPLOAD_DIR to prevent path traversal."""
    settings = get_settings()
    root = settings.upload_path.resolve()
    candidate = (root / Path(stored_filename).name).resolve()
    if not candidate.is_relative_to(root):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file path.",
        )
    return candidate


def delete_stored_files(stored_filenames: Iterable[str]) -> int:
    """Safely remove stored upload files inside UPLOAD_DIR."""
    removed = 0
    for stored_name in stored_filenames:
        if not stored_name:
            continue
        try:
            path = resolve_upload_file_path(stored_name)
            if path.is_file():
                path.unlink()
                removed += 1
        except Exception as exc:
            logger.warning("Failed to delete upload file (%s): %s", stored_name, type(exc).__name__)
    return removed


async def delete_stored_files_async(stored_filenames: Iterable[str]) -> int:
    return await asyncio.to_thread(delete_stored_files, list(stored_filenames))


def _scan_and_remove_orphans(root: Path, referenced: set[str]) -> int:
    root.mkdir(parents=True, exist_ok=True)
    orphans_removed = 0
    for entry in root.iterdir():
        if not entry.is_file() or entry.name == ".gitkeep":
            continue
        if entry.name not in referenced:
            try:
                entry.unlink()
                orphans_removed += 1
            except OSError as exc:
                logger.warning("Failed to remove orphan upload (%s): %s", entry.name, type(exc).__name__)
    return orphans_removed


async def cleanup_orphaned_files(db: AsyncDatabase) -> dict[str, int]:
    """Delete only disk files in UPLOAD_DIR without DB uploaded_files references, plus expired auth tokens."""
    settings = get_settings()
    root = settings.upload_path

    referenced: set[str] = set()
    async for row in db["uploaded_files"].find({}, {"stored_filename": 1}):
        if row.get("stored_filename"):
            referenced.add(row["stored_filename"])

    orphans_removed = await asyncio.to_thread(_scan_and_remove_orphans, root, referenced)

    now = utc_now()
    r1, r2, r3, r4 = await asyncio.gather(
        db["revoked_tokens"].delete_many({"expires_at": {"$lt": now}}),
        db["refresh_tokens"].delete_many({"expires_at": {"$lt": now}}),
        db["password_reset_tokens"].delete_many({"expires_at": {"$lt": now}}),
        db["email_verification_tokens"].delete_many({"expires_at": {"$lt": now}}),
    )

    return {
        "orphan_files_removed": orphans_removed,
        "expired_tokens_pruned": int(
            r1.deleted_count + r2.deleted_count + r3.deleted_count + r4.deleted_count
        ),
    }
