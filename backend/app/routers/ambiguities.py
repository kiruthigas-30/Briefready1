from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pymongo import ASCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import get_owned_project
from app.core.permissions import Permission, require_permission
from app.database.connection import get_db
from app.database.models import clean_doc
from app.schemas.analysis import (
    AmbiguityResponse,
    AmbiguityUpdateRequest,
    ResolveIssueRequest,
)

router = APIRouter(tags=["Ambiguities"])


async def _get_owned_ambiguity(
    db: AsyncDatabase,
    ambiguity_id: int,
    current_user: dict[str, Any],
) -> dict[str, Any]:
    amb = clean_doc(await db["ambiguities"].find_one({"id": ambiguity_id}))
    if not amb:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ambiguity not found.")
    await get_owned_project(amb["project_id"], current_user, db)
    return amb


@router.get(
    "/projects/{project_id}/ambiguities",
    response_model=list[AmbiguityResponse],
    summary="List project ambiguities",
)
async def list_project_ambiguities(
    project_id: int,
    resolution_status: Optional[str] = Query(default=None),
    current_user: dict[str, Any] = Depends(require_permission(Permission.AMBIGUITY_READ)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db)
    filt: dict[str, Any] = {"project_id": project["id"]}
    if resolution_status and resolution_status != "all":
        filt["resolution_status"] = resolution_status
    docs = (
        await db["ambiguities"]
        .find(filt)
        .sort("id", ASCENDING)
        .to_list(length=None)
    )
    return [clean_doc(d) for d in docs]


@router.get(
    "/ambiguities/{ambiguity_id}",
    response_model=AmbiguityResponse,
    summary="Retrieve an individual ambiguity",
)
async def get_ambiguity(
    ambiguity_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.AMBIGUITY_READ)),
    db: AsyncDatabase = Depends(get_db),
):
    return await _get_owned_ambiguity(db, ambiguity_id, current_user)


@router.put(
    "/ambiguities/{ambiguity_id}",
    response_model=AmbiguityResponse,
    summary="Update ambiguity details or resolution status",
)
async def update_ambiguity(
    ambiguity_id: int,
    payload: AmbiguityUpdateRequest,
    current_user: dict[str, Any] = Depends(require_permission(Permission.AMBIGUITY_WRITE)),
    db: AsyncDatabase = Depends(get_db),
):
    amb = await _get_owned_ambiguity(db, ambiguity_id, current_user)
    updates = {
        field: value.strip() if isinstance(value, str) else value
        for field, value in payload.model_dump(exclude_unset=True).items()
    }
    if updates:
        await db["ambiguities"].update_one(
            {"id": amb["id"]},
            {"$set": updates},
        )
        refreshed = clean_doc(
            await db["ambiguities"].find_one({"id": amb["id"]})
        )
        return refreshed or amb
    return amb


@router.post(
    "/ambiguities/{ambiguity_id}/resolve",
    response_model=AmbiguityResponse,
    summary="Mark an ambiguity as resolved",
)
async def resolve_ambiguity(
    ambiguity_id: int,
    payload: Optional[ResolveIssueRequest] = None,
    current_user: dict[str, Any] = Depends(require_permission(Permission.AMBIGUITY_WRITE)),
    db: AsyncDatabase = Depends(get_db),
):
    amb = await _get_owned_ambiguity(db, ambiguity_id, current_user)
    updates: dict[str, Any] = {"resolution_status": "resolved"}
    if payload and payload.resolution_note and payload.resolution_note.strip():
        note = payload.resolution_note.strip()
        explanation = amb.get("explanation", "")
        if note not in explanation:
            updates["explanation"] = f"{explanation}\nResolution note: {note}".strip()
    await db["ambiguities"].update_one({"id": amb["id"]}, {"$set": updates})
    return clean_doc(await db["ambiguities"].find_one({"id": amb["id"]}))


@router.delete(
    "/ambiguities/{ambiguity_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an ambiguity record",
)
async def delete_ambiguity(
    ambiguity_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.AMBIGUITY_DELETE)),
    db: AsyncDatabase = Depends(get_db),
):
    amb = await _get_owned_ambiguity(db, ambiguity_id, current_user)
    await db["ambiguities"].delete_one({"id": amb["id"]})
    return Response(status_code=status.HTTP_204_NO_CONTENT)
