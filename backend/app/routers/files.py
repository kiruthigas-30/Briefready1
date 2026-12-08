import asyncio
from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel
from pymongo import DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import enforce_rate_limit, get_owned_project
from app.core.permissions import Permission, require_permission
from app.database.connection import get_db
from app.database.models import clean_doc
from app.services.file_service import (
    cleanup_orphaned_files,
    delete_stored_files_async,
    resolve_upload_file_path,
)
from app.utils.validators import sanitize_filename

router = APIRouter(tags=["Files"])


class UploadedFileResponse(BaseModel):

    id: int
    project_id: int
    user_id: Optional[int] = None
    conversation_id: Optional[int] = None
    original_filename: str
    content_type: str
    size_bytes: int
    sha256_checksum: str
    created_at: datetime


async def _get_owned_file(
    db: AsyncDatabase,
    file_id: int,
    current_user: dict[str, Any],
) -> dict[str, Any]:
    record = clean_doc(await db["uploaded_files"].find_one({"id": file_id}))
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Uploaded file not found.")
    await get_owned_project(record["project_id"], current_user, db)
    return record


@router.get(
    "/projects/{project_id}/files",
    response_model=list[UploadedFileResponse],
    summary="List uploaded files associated with a project",
)
async def list_project_files(
    project_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.CONVERSATION_READ)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db)
    docs = (
        await db["uploaded_files"]
        .find({"project_id": project["id"]})
        .sort("created_at", DESCENDING)
        .to_list(length=None)
    )
    return [clean_doc(d) for d in docs]


@router.get(
    "/files/{file_id}/download",
    summary="Securely download an authorized project upload",
)
async def download_project_file(
    file_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.CONVERSATION_READ)),
    db: AsyncDatabase = Depends(get_db),
):
    record = await _get_owned_file(db, file_id, current_user)
    file_path = resolve_upload_file_path(record["stored_filename"])
    is_file = await asyncio.to_thread(file_path.is_file)
    if not is_file:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored file missing from disk.")
    content = await asyncio.to_thread(file_path.read_bytes)
    safe_download_name = sanitize_filename(record.get("original_filename") or "download")
    return Response(
        content=content,
        media_type=record.get("content_type") or "application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{safe_download_name}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete(
    "/files/{file_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an uploaded file record and its stored artifact",
)
async def delete_project_file(
    file_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.FILE_MANAGE)),
    db: AsyncDatabase = Depends(get_db),
):
    record = await _get_owned_file(db, file_id, current_user)
    stored_name = record["stored_filename"]
    await db["uploaded_files"].delete_one({"id": record["id"]})
    await delete_stored_files_async([stored_name])
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/files/cleanup",
    dependencies=[Depends(enforce_rate_limit("files_cleanup", limit_per_minute=10))],
    summary="Safely remove unreferenced orphan upload files and expired auth tokens",
)
async def trigger_cleanup(
    current_user: dict[str, Any] = Depends(require_permission(Permission.FILE_MANAGE)),
    db: AsyncDatabase = Depends(get_db),
):
    _ = current_user
    return await cleanup_orphaned_files(db)
