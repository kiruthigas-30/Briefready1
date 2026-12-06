from typing import Any

from fastapi import HTTPException, status
from pymongo import ASCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.database.models import (
    ClarificationQuestionDocument,
    clean_doc,
    insert_doc,
    next_id,
    utc_now,
)
from app.schemas.analysis import ClarificationAnswerRequest, ClarificationCreateRequest


async def list_clarifications(db: AsyncDatabase, project_id: int) -> list[dict[str, Any]]:
    cursor = db["clarification_questions"].find({"project_id": project_id}).sort("id", ASCENDING)
    return [clean_doc(doc) async for doc in cursor]


async def create_clarification(
    db: AsyncDatabase, project: dict[str, Any], payload: ClarificationCreateRequest
) -> dict[str, Any]:
    if payload.requirement_id is not None:
        req = await db["requirements"].find_one(
            {"id": payload.requirement_id, "project_id": project["id"]}, {"_id": 1}
        )
        if not req:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Linked requirement not found in this project.",
            )

    now = utc_now()
    doc = ClarificationQuestionDocument(
        id=await next_id(db, "clarification_questions"),
        project_id=project["id"],
        requirement_id=payload.requirement_id,
        question=payload.question.strip(),
        reason=payload.reason.strip(),
        status="pending",
        created_at=now,
        updated_at=now,
    )
    return await insert_doc(db, "clarification_questions", doc)


async def answer_clarification(
    db: AsyncDatabase,
    question: dict[str, Any],
    payload: ClarificationAnswerRequest,
) -> dict[str, Any]:
    now = utc_now()
    cleaned_answer = payload.answer.strip()
    q_status = "confirmed" if payload.confirm_requirement else "answered"

    await db["clarification_questions"].update_one(
        {"id": question["id"]},
        {"$set": {"answer": cleaned_answer, "status": q_status, "updated_at": now}},
    )

    if question.get("requirement_id") is not None:
        req = clean_doc(await db["requirements"].find_one({"id": question["requirement_id"]}))
        if req:
            clarification_note = f"\nClarification: {cleaned_answer}"
            desc = req["requirement_description"]
            if clarification_note not in desc:
                desc = f"{desc}{clarification_note}"
            new_status = "confirmed" if payload.confirm_requirement else "pending_review"
            new_conf = max(
                float(req.get("confidence_score", 0.75)),
                0.88 if payload.confirm_requirement else 0.78,
            )
            await db["requirements"].update_one(
                {"id": req["id"]},
                {
                    "$set": {
                        "requirement_description": desc,
                        "status": new_status,
                        "confidence_score": new_conf,
                        "updated_at": now,
                    }
                },
            )
            await db["ambiguities"].update_many(
                {"requirement_id": req["id"], "resolution_status": "open"},
                {"$set": {"resolution_status": "resolved"}},
            )

    return clean_doc(await db["clarification_questions"].find_one({"id": question["id"]})) or question
