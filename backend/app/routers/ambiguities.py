from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pymongo import ASCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import get_owned_project
from app.core.permissions import Permission, require_permission
from app.database.connection import get_db
from app.database.models import clean_doc, utc_now
from app.schemas.analysis import (
    AmbiguityResponse,
    AmbiguityUpdateRequest,
    ResolveIssueRequest,
)
from app.services.activity_service import record_activity

router = APIRouter(tags=["Ambiguities"])


async def _get_owned_ambiguity(
    db: AsyncDatabase,
    ambiguity_id: int,
    current_user: dict[str, Any],
    required_permission: Optional[Permission] = None,
) -> dict[str, Any]:
    amb = clean_doc(await db["ambiguities"].find_one({"id": ambiguity_id}))
    if not amb:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ambiguity not found.")
    await get_owned_project(amb["project_id"], current_user, db, required_permission)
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
    project = await get_owned_project(project_id, current_user, db, Permission.AMBIGUITY_READ)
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
    return await _get_owned_ambiguity(db, ambiguity_id, current_user, Permission.AMBIGUITY_READ)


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
    amb = await _get_owned_ambiguity(db, ambiguity_id, current_user, Permission.AMBIGUITY_WRITE)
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
        await db["ambiguities"].update_one(
            {"id": amb["id"]},
            {"$set": updates},
        )
        refreshed = clean_doc(
            await db["ambiguities"].find_one({"id": amb["id"]})
        )
        await record_activity(
            db,
            user_id=current_user["id"],
            project_id=amb["project_id"],
            action="ambiguity.update",
            entity_type="ambiguity",
            entity_id=amb["id"],
            summary=f"Updated ambiguity #{amb['id']} ({updates.get('resolution_status', amb['resolution_status'])})",
        )
        return refreshed or amb
    return amb


@router.post(
    "/ambiguities/{ambiguity_id}/resolve",
    response_model=AmbiguityResponse,
    summary="Mark an ambiguity as resolved and update its linked requirement",
)
async def resolve_ambiguity(
    ambiguity_id: int,
    payload: Optional[ResolveIssueRequest] = None,
    current_user: dict[str, Any] = Depends(require_permission(Permission.AMBIGUITY_WRITE)),
    db: AsyncDatabase = Depends(get_db),
):
    amb = await _get_owned_ambiguity(db, ambiguity_id, current_user, Permission.AMBIGUITY_WRITE)
    now = utc_now()
    note = payload.resolution_note.strip() if payload and payload.resolution_note else ""
    updates: dict[str, Any] = {
        "resolution_status": "resolved",
        "resolved_at": now,
        "resolved_by_user_id": current_user["id"],
    }
    if note:
        updates["resolution_note"] = note
        explanation = amb.get("explanation", "")
        if note not in explanation:
            updates["explanation"] = f"{explanation}\nResolution note: {note}".strip()
    await db["ambiguities"].update_one({"id": amb["id"]}, {"$set": updates})

    if (
        amb.get("requirement_id") is not None
        and note
        and (payload is None or payload.update_linked_requirement)
    ):
        req = clean_doc(await db["requirements"].find_one({"id": amb["requirement_id"]}))
        if req:
            prev_status = req.get("status", "unclear")
            confirm_req = payload.confirm_requirement if payload is not None else True
            # Never silently confirm an assumption just by resolving an unrelated phrase unless explicitly requested
            new_status = "confirmed" if confirm_req else "pending_review"
            desc = req["requirement_description"]
            clarification_suffix = f"\nClarification (ambiguity resolved): {note}"
            if clarification_suffix not in desc:
                desc = f"{desc}{clarification_suffix}"
            req_history = list(req.get("change_history") or [])
            req_history.append(
                {
                    "action": "ambiguity_resolved",
                    "ambiguity_id": amb["id"],
                    "previous_status": prev_status,
                    "new_status": new_status,
                    "resolution_note": note,
                    "user_id": current_user["id"],
                    "at": now.isoformat(),
                }
            )
            await db["requirements"].update_one(
                {"id": req["id"]},
                {
                    "$set": {
                        "requirement_description": desc,
                        "status": new_status,
                        "classification_reason": f"Ambiguity resolved with client clarification: {note}",
                        "confidence_score": max(float(req.get("confidence_score", 0.6)), 0.85),
                        "manually_edited": True,
                        "edited_by_user_id": current_user["id"],
                        "change_history": req_history[-25:],
                        "updated_at": now,
                    }
                },
            )

    await record_activity(
        db,
        user_id=current_user["id"],
        project_id=amb["project_id"],
        action="ambiguity.resolve",
        entity_type="ambiguity",
        entity_id=amb["id"],
        summary=f"Resolved ambiguity #{amb['id']}",
    )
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
    amb = await _get_owned_ambiguity(db, ambiguity_id, current_user, Permission.AMBIGUITY_DELETE)
    await db["ambiguities"].delete_one({"id": amb["id"]})
    return Response(status_code=status.HTTP_204_NO_CONTENT)
