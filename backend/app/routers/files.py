from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict
from pymongo import DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import get_owned_project
from app.core.permissions import Permission, require_permission
from app.database.connection import get_db
from app.database.models import clean_doc
from app.services.file_service import (
    cleanup_orphaned_files,
    delete_stored_files,
    resolve_upload_file_path,
)

router = APIRouter(tags=["Files"])


class UploadedFileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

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
    if not file_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored file missing from disk.")
    return Response(
        content=file_path.read_bytes(),
        media_type=record.get("content_type") or "application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{record["original_filename"]}"',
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
    delete_stored_files([stored_name])
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/files/cleanup",
    summary="Safely remove unreferenced orphan upload files and expired auth tokens",
)
async def trigger_cleanup(
    current_user: dict[str, Any] = Depends(require_permission(Permission.FILE_MANAGE)),
    db: AsyncDatabase = Depends(get_db),
):
    _ = current_user
    return await cleanup_orphaned_files(db)
