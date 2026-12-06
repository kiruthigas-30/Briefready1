from typing import Any, Optional

from fastapi import HTTPException, status
from pymongo import ASCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.database.models import (
    RequirementDocument,
    cascade_delete_requirement,
    clean_doc,
    insert_doc,
    next_id,
    utc_now,
)
from app.schemas.requirement import RequirementCreate, RequirementUpdate


async def get_owned_requirement(
    db: AsyncDatabase, requirement_id: int, current_user: dict[str, Any]
) -> dict[str, Any]:
    req = clean_doc(await db["requirements"].find_one({"id": requirement_id}))
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requirement not found.")
    project = await db["projects"].find_one({"id": req["project_id"]}, {"user_id": 1})
    if not project or project["user_id"] != current_user["id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    return req


async def list_project_requirements(
    db: AsyncDatabase, project_id: int, status_filter: Optional[str] = None
) -> list[dict[str, Any]]:
    query: dict[str, Any] = {"project_id": project_id}
    if status_filter and status_filter != "all":
        query["status"] = status_filter
    cursor = db["requirements"].find(query).sort("id", ASCENDING)
    return [clean_doc(doc) async for doc in cursor]


async def create_requirement(
    db: AsyncDatabase, project_id: int, payload: RequirementCreate
) -> dict[str, Any]:
    now = utc_now()
    doc = RequirementDocument(
        id=await next_id(db, "requirements"),
        project_id=project_id,
        requirement_title=payload.requirement_title.strip(),
        requirement_description=payload.requirement_description.strip(),
        requirement_type=payload.requirement_type,
        category=payload.category.strip(),
        priority=payload.priority,
        confidence_score=payload.confidence_score,
        status=payload.status,
        source_reference=payload.source_reference,
        created_at=now,
        updated_at=now,
    )
    return await insert_doc(db, "requirements", doc)


async def update_requirement(
    db: AsyncDatabase, req: dict[str, Any], payload: RequirementUpdate
) -> dict[str, Any]:
    data = payload.model_dump(exclude_unset=True)
    updates = {
        field: (value.strip() if isinstance(value, str) else value)
        for field, value in data.items()
    }
    updates["updated_at"] = utc_now()
    await db["requirements"].update_one({"id": req["id"]}, {"$set": updates})
    return clean_doc(await db["requirements"].find_one({"id": req["id"]})) or {**req, **updates}


async def validate_requirement(db: AsyncDatabase, req: dict[str, Any]) -> dict[str, Any]:
    new_confidence = max(float(req.get("confidence_score", 0.75)), 0.92)
    await db["requirements"].update_one(
        {"id": req["id"]},
        {"$set": {"status": "confirmed", "confidence_score": new_confidence, "updated_at": utc_now()}},
    )
    await db["ambiguities"].update_many(
        {"requirement_id": req["id"], "resolution_status": "open"},
        {"$set": {"resolution_status": "resolved"}},
    )
    return clean_doc(await db["requirements"].find_one({"id": req["id"]})) or req


async def delete_requirement(db: AsyncDatabase, req: dict[str, Any]) -> None:
    await cascade_delete_requirement(db, req["id"])
