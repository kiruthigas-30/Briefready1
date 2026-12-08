from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pymongo import ASCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import get_owned_project
from app.core.permissions import Permission, require_permission
from app.database.connection import get_db
from app.database.models import clean_doc, utc_now
from app.schemas.analysis import (
    ConflictResponse,
    ConflictUpdateRequest,
    ResolveIssueRequest,
)
from app.services.activity_service import record_activity

router = APIRouter(tags=["Conflicts"])


async def _get_owned_conflict(
    db: AsyncDatabase,
    conflict_id: int,
    current_user: dict[str, Any],
    required_permission: Optional[Permission] = None,
) -> dict[str, Any]:
    conflict = clean_doc(await db["conflicts"].find_one({"id": conflict_id}))
    if not conflict:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conflict not found.")
    await get_owned_project(conflict["project_id"], current_user, db, required_permission)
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
    project = await get_owned_project(project_id, current_user, db, Permission.CONFLICT_READ)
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
    return await _get_owned_conflict(db, conflict_id, current_user, Permission.CONFLICT_READ)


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
    conflict = await _get_owned_conflict(db, conflict_id, current_user, Permission.CONFLICT_WRITE)
    updates = {
        field: value.strip() if isinstance(value, str) else value
        for field, value in payload.model_dump(exclude_unset=True).items()
    }
    if updates:
        if updates.get("resolution_status") in {"resolved", "dismissed"}:
            updates["resolved_at"] = utc_now()
            updates["resolved_by_user_id"] = current_user["id"]
        elif updates.get("resolution_status") == "open":
            updates["resolved_at"] = None
            updates["resolved_by_user_id"] = None
        await db["conflicts"].update_one(
            {"id": conflict["id"]},
            {"$set": updates},
        )
        refreshed = clean_doc(
            await db["conflicts"].find_one({"id": conflict["id"]})
        )
        await record_activity(
            db,
            user_id=current_user["id"],
            project_id=conflict["project_id"],
            action="conflict.update",
            entity_type="conflict",
            entity_id=conflict["id"],
            summary=f"Updated conflict #{conflict['id']} ({updates.get('resolution_status', conflict['resolution_status'])})",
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
    conflict = await _get_owned_conflict(db, conflict_id, current_user, Permission.CONFLICT_WRITE)
    now = utc_now()
    updates: dict[str, Any] = {
        "resolution_status": "resolved",
        "resolved_at": now,
        "resolved_by_user_id": current_user["id"],
    }
    if payload and payload.resolution_note and payload.resolution_note.strip():
        note = payload.resolution_note.strip()
        updates["resolution_note"] = note
        explanation = conflict.get("explanation", "")
        if note not in explanation:
            updates["explanation"] = f"{explanation}\nResolution note: {note}".strip()
    await db["conflicts"].update_one(
        {"id": conflict["id"]},
        {"$set": updates},
    )
    await record_activity(
        db,
        user_id=current_user["id"],
        project_id=conflict["project_id"],
        action="conflict.resolve",
        entity_type="conflict",
        entity_id=conflict["id"],
        summary=f"Resolved conflict #{conflict['id']}",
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
    conflict = await _get_owned_conflict(db, conflict_id, current_user, Permission.CONFLICT_DELETE)
    await db["conflicts"].delete_one({"id": conflict["id"]})
    return Response(status_code=status.HTTP_204_NO_CONTENT)
