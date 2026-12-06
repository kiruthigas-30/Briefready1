from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pymongo import ASCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import get_owned_project
from app.core.permissions import Permission, require_permission
from app.database.connection import get_db
from app.database.models import clean_doc
from app.schemas.analysis import (
    ConflictResponse,
    ConflictUpdateRequest,
    ResolveIssueRequest,
)

router = APIRouter(tags=["Conflicts"])


async def _get_owned_conflict(
    db: AsyncDatabase,
    conflict_id: int,
    current_user: dict[str, Any],
) -> dict[str, Any]:
    conflict = clean_doc(await db["conflicts"].find_one({"id": conflict_id}))
    if not conflict:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conflict not found.")
    await get_owned_project(conflict["project_id"], current_user, db)
    return conflict


@router.get(
    "/projects/{project_id}/conflicts",
    response_model=list[ConflictResponse],
    summary="List project conflicts",
)
async def list_project_conflicts(
    project_id: int,
    resolution_status: Optional[str] = Query(default=None),
    current_user: dict[str, Any] = Depends(require_permission(Permission.CONFLICT_READ)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db)
    filt: dict[str, Any] = {"project_id": project["id"]}
    if resolution_status and resolution_status != "all":
        filt["resolution_status"] = resolution_status
    docs = (
        await db["conflicts"]
        .find(filt)
        .sort("id", ASCENDING)
        .to_list(length=None)
    )
    return [clean_doc(d) for d in docs]


@router.get(
    "/conflicts/{conflict_id}",
    response_model=ConflictResponse,
    summary="Retrieve an individual conflict",
)
async def get_conflict(
    conflict_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.CONFLICT_READ)),
    db: AsyncDatabase = Depends(get_db),
):
    return await _get_owned_conflict(db, conflict_id, current_user)


@router.put(
    "/conflicts/{conflict_id}",
    response_model=ConflictResponse,
    summary="Update conflict details or resolution status",
)
async def update_conflict(
    conflict_id: int,
    payload: ConflictUpdateRequest,
    current_user: dict[str, Any] = Depends(require_permission(Permission.CONFLICT_WRITE)),
    db: AsyncDatabase = Depends(get_db),
):
    conflict = await _get_owned_conflict(db, conflict_id, current_user)
    updates = {
        field: value.strip() if isinstance(value, str) else value
        for field, value in payload.model_dump(exclude_unset=True).items()
    }
    if updates:
        await db["conflicts"].update_one(
            {"id": conflict["id"]},
            {"$set": updates},
        )
        refreshed = clean_doc(
            await db["conflicts"].find_one({"id": conflict["id"]})
        )
        return refreshed or conflict
    return conflict


@router.post(
    "/conflicts/{conflict_id}/resolve",
    response_model=ConflictResponse,
    summary="Mark a conflict as resolved",
)
async def resolve_conflict(
    conflict_id: int,
    payload: Optional[ResolveIssueRequest] = None,
    current_user: dict[str, Any] = Depends(require_permission(Permission.CONFLICT_WRITE)),
    db: AsyncDatabase = Depends(get_db),
):
    conflict = await _get_owned_conflict(db, conflict_id, current_user)
    updates: dict[str, Any] = {"resolution_status": "resolved"}
    if payload and payload.resolution_note and payload.resolution_note.strip():
        note = payload.resolution_note.strip()
        explanation = conflict.get("explanation", "")
        if note not in explanation:
            updates["explanation"] = f"{explanation}\nResolution note: {note}".strip()
    await db["conflicts"].update_one(
        {"id": conflict["id"]},
        {"$set": updates},
    )
    return clean_doc(await db["conflicts"].find_one({"id": conflict["id"]}))


@router.delete(
    "/conflicts/{conflict_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a conflict record",
)
async def delete_conflict(
    conflict_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.CONFLICT_DELETE)),
    db: AsyncDatabase = Depends(get_db),
):
    conflict = await _get_owned_conflict(db, conflict_id, current_user)
    await db["conflicts"].delete_one({"id": conflict["id"]})
    return Response(status_code=status.HTTP_204_NO_CONTENT)
