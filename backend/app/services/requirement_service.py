from typing import Any, Optional

from fastapi import HTTPException, status
from pymongo import ASCENDING, DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.core.permissions import Permission, resolve_project_access
from app.database.models import (
    RequirementDocument,
    cascade_delete_requirement,
    clean_doc,
    insert_doc,
    next_id,
    utc_now,
)
from app.schemas.requirement import RequirementCreate, RequirementUpdate
from app.services.activity_service import record_activity


async def get_owned_requirement(
    db: AsyncDatabase,
    requirement_id: int,
    current_user: dict[str, Any],
    required_permission: Optional[Permission] = None,
) -> dict[str, Any]:
    req = clean_doc(await db["requirements"].find_one({"id": requirement_id}))
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requirement not found.")
    await resolve_project_access(req["project_id"], current_user, db, required_permission)
    return req


async def list_project_requirements(
    db: AsyncDatabase,
    project_id: int,
    status_filter: Optional[str] = None,
    *,
    q: Optional[str] = None,
    category: Optional[str] = None,
    priority: Optional[str] = None,
    sort_by: str = "id",
    sort_dir: str = "asc",
    limit: int = 200,
    offset: int = 0,
) -> list[dict[str, Any]]:
    query: dict[str, Any] = {"project_id": project_id}
    if status_filter and status_filter != "all":
        query["status"] = status_filter
    if category and category != "all":
        query["category"] = {"$regex": f"^{category.strip()}$", "$options": "i"}
    if priority and priority != "all":
        query["priority"] = priority

    if q and q.strip():
        escaped = "".join(ch if ch.isalnum() or ch.isspace() else f"\\{ch}" for ch in q.strip())
        query["$or"] = [
            {"requirement_title": {"$regex": escaped, "$options": "i"}},
            {"requirement_description": {"$regex": escaped, "$options": "i"}},
            {"category": {"$regex": escaped, "$options": "i"}},
        ]

    direction = DESCENDING if sort_dir == "desc" else ASCENDING
    sort_field = sort_by if sort_by in {"id", "priority", "updated_at", "confidence_score"} else "id"
    cursor = (
        db["requirements"]
        .find(query)
        .sort(sort_field, direction)
        .skip(max(0, offset))
        .limit(max(1, min(limit, 500)))
    )
    return [clean_doc(doc) async for doc in cursor]


async def create_requirement(
    db: AsyncDatabase,
    project_id: int,
    payload: RequirementCreate,
    *,
    created_by_user_id: Optional[int] = None,
) -> dict[str, Any]:
    title_clean = payload.requirement_title.strip()
    existing_docs = [
        clean_doc(d)
        async for d in db["requirements"].find({"project_id": project_id}, {"id": 1, "requirement_title": 1})
    ]
    duplicate = next(
        (d for d in existing_docs if d and d["requirement_title"].strip().lower() == title_clean.lower()),
        None,
    )
    if duplicate and payload.reject_duplicates:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A requirement titled '{title_clean}' already exists in this project.",
        )

    now = utc_now()
    doc = RequirementDocument(
        id=await next_id(db, "requirements"),
        project_id=project_id,
        requirement_title=title_clean,
        requirement_description=payload.requirement_description.strip(),
        requirement_type=payload.requirement_type,
        category=payload.category.strip(),
        priority=payload.priority,
        confidence_score=payload.confidence_score,
        status=payload.status,
        source_reference=payload.source_reference or payload.original_statement,
        original_statement=payload.original_statement or payload.source_reference,
        evidence_source=payload.evidence_source or "Manually authored requirement",
        classification_reason=payload.classification_reason
        or "Manually added by freelancer/team member.",
        recommended_clarification_question=payload.recommended_clarification_question,
        acceptance_criteria=[c.strip() for c in payload.acceptance_criteria if c.strip()],
        manually_edited=True,
        edited_by_user_id=created_by_user_id,
        change_history=[
            {
                "action": "created",
                "user_id": created_by_user_id,
                "at": now.isoformat(),
                "summary": f"Created requirement '{title_clean}'",
            }
        ],
        created_at=now,
        updated_at=now,
    )
    created = await insert_doc(db, "requirements", doc)
    if duplicate:
        created["duplicate_warning"] = f"Similar requirement #{duplicate['id']} already exists."
    if created_by_user_id is not None:
        await record_activity(
            db,
            user_id=created_by_user_id,
            project_id=project_id,
            action="requirement.create",
            entity_type="requirement",
            entity_id=created["id"],
            summary=f"Added requirement '{title_clean}'",
        )
    return created


async def update_requirement(
    db: AsyncDatabase,
    req: dict[str, Any],
    payload: RequirementUpdate,
    *,
    edited_by_user_id: Optional[int] = None,
) -> dict[str, Any]:
    data = payload.model_dump(exclude_unset=True)
    updates: dict[str, Any] = {}
    changed_fields: list[str] = []
    for field, value in data.items():
        if field == "acceptance_criteria" and isinstance(value, list):
            cleaned_val = [str(item).strip() for item in value if str(item).strip()]
            updates[field] = cleaned_val
            changed_fields.append(field)
        else:
            updates[field] = value.strip() if isinstance(value, str) else value
            changed_fields.append(field)

    now = utc_now()
    updates["updated_at"] = now
    updates["manually_edited"] = True
    if edited_by_user_id is not None:
        updates["edited_by_user_id"] = edited_by_user_id

    history = list(req.get("change_history") or [])
    history_entry: dict[str, Any] = {
        "action": "updated",
        "user_id": edited_by_user_id,
        "at": now.isoformat(),
        "fields": changed_fields,
    }
    if "status" in updates:
        history_entry["previous_status"] = req.get("status")
        history_entry["new_status"] = updates["status"]
    history.append(history_entry)
    updates["change_history"] = history[-25:]

    await db["requirements"].update_one({"id": req["id"]}, {"$set": updates})
    updated = clean_doc(await db["requirements"].find_one({"id": req["id"]})) or {**req, **updates}
    if edited_by_user_id is not None:
        await record_activity(
            db,
            user_id=edited_by_user_id,
            project_id=req["project_id"],
            action="requirement.update",
            entity_type="requirement",
            entity_id=req["id"],
            summary=f"Updated requirement '{updated['requirement_title']}'",
        )
    return updated


async def validate_requirement(
    db: AsyncDatabase,
    req: dict[str, Any],
    *,
    validated_by_user_id: Optional[int] = None,
) -> dict[str, Any]:
    now = utc_now()
    new_confidence = max(float(req.get("confidence_score", 0.75)), 0.92)
    history = list(req.get("change_history") or [])
    history.append(
        {
            "action": "validated",
            "previous_status": req.get("status"),
            "new_status": "confirmed",
            "user_id": validated_by_user_id,
            "at": now.isoformat(),
            "fields": ["status", "confidence_score"],
        }
    )
    await db["requirements"].update_one(
        {"id": req["id"]},
        {
            "$set": {
                "status": "confirmed",
                "confidence_score": new_confidence,
                "change_history": history[-25:],
                "updated_at": now,
            }
        },
    )
    await db["ambiguities"].update_many(
        {"requirement_id": req["id"], "resolution_status": "open"},
        {"$set": {"resolution_status": "resolved", "resolved_at": now, "resolved_by_user_id": validated_by_user_id}},
    )
    updated = clean_doc(await db["requirements"].find_one({"id": req["id"]})) or req
    if validated_by_user_id is not None:
        await record_activity(
            db,
            user_id=validated_by_user_id,
            project_id=req["project_id"],
            action="requirement.validate",
            entity_type="requirement",
            entity_id=req["id"],
            summary=f"Confirmed requirement '{updated['requirement_title']}'",
        )
    return updated


async def delete_requirement(
    db: AsyncDatabase,
    req: dict[str, Any],
    *,
    deleted_by_user_id: Optional[int] = None,
) -> None:
    await cascade_delete_requirement(db, req["id"])
    if deleted_by_user_id is not None:
        await record_activity(
            db,
            user_id=deleted_by_user_id,
            project_id=req["project_id"],
            action="requirement.delete",
            entity_type="requirement",
            entity_id=req["id"],
            summary=f"Deleted requirement '{req['requirement_title']}'",
        )
