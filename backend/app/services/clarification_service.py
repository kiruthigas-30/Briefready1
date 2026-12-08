from typing import Any, Optional

from fastapi import HTTPException, status
from pymongo import ASCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.database.models import (
    ClarificationQuestionDocument,
    ConflictDocument,
    clean_doc,
    insert_doc,
    next_id,
    utc_now,
)
from app.schemas.analysis import (
    ClarificationAnswerRequest,
    ClarificationCreateRequest,
    ClarificationUpdateRequest,
)
from app.services.activity_service import record_activity

_CONTRADICTION_PAIRS: tuple[tuple[tuple[str, ...], tuple[str, ...], str], ...] = (
    (("offline", "no internet", "without internet"), ("real-time", "live sync", "live collaboration"), "Offline mode vs real-time synchronization"),
    (("guest", "without account", "no login", "no authentication"), ("must register", "login required", "sso", "authentication"), "Guest access vs mandatory authentication"),
    (("free", "no payment", "no billing"), ("payment", "stripe", "subscription", "checkout"), "Free/no-billing vs payment processing"),
    (("mobile only", "ios only"), ("web portal", "desktop browser"), "Platform exclusivity conflict"),
)


def _detect_contradictory_answer(
    answer_text: str,
    existing_requirements: list[dict[str, Any]],
    sibling_questions: list[dict[str, Any]],
) -> Optional[str]:
    low = answer_text.lower()
    corpus_parts = [
        f"{r.get('requirement_title', '')} {r.get('requirement_description', '')}".lower()
        for r in existing_requirements
        if r.get("status") in {"confirmed", "validated"}
    ]
    corpus_parts.extend(
        (q.get("answer") or "").lower()
        for q in sibling_questions
        if q.get("answer")
    )
    corpus = "\n".join(corpus_parts)
    if not corpus:
        return None

    for left_terms, right_terms, label in _CONTRADICTION_PAIRS:
        if any(t in low for t in left_terms) and any(t in corpus for t in right_terms):
            return f"Potential contradiction detected ({label}) with previously confirmed requirements/answers."
        if any(t in low for t in right_terms) and any(t in corpus for t in left_terms):
            return f"Potential contradiction detected ({label}) with previously confirmed requirements/answers."
    return None


async def list_clarifications(
    db: AsyncDatabase,
    project_id: int,
    status_filter: Optional[str] = None,
) -> list[dict[str, Any]]:
    query: dict[str, Any] = {"project_id": project_id}
    if status_filter and status_filter != "all":
        query["status"] = status_filter
    cursor = db["clarification_questions"].find(query).sort("id", ASCENDING)
    return [clean_doc(doc) async for doc in cursor]


async def create_clarification(
    db: AsyncDatabase,
    project: dict[str, Any],
    payload: ClarificationCreateRequest,
    *,
    created_by_user_id: Optional[int] = None,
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
        history=[{"action": "created", "at": now.isoformat(), "user_id": created_by_user_id}],
        created_at=now,
        updated_at=now,
    )
    created = await insert_doc(db, "clarification_questions", doc)
    if created_by_user_id is not None:
        await record_activity(
            db,
            user_id=created_by_user_id,
            project_id=project["id"],
            action="clarification.create",
            entity_type="clarification",
            entity_id=created["id"],
            summary=f"Created clarification question #{created['id']}",
        )
    return created


async def update_clarification(
    db: AsyncDatabase,
    question: dict[str, Any],
    payload: ClarificationUpdateRequest,
    *,
    edited_by_user_id: Optional[int] = None,
) -> dict[str, Any]:
    now = utc_now()
    data = payload.model_dump(exclude_unset=True)
    updates: dict[str, Any] = {}
    if "requirement_id" in data:
        req_id = data["requirement_id"]
        if req_id is not None:
            req = await db["requirements"].find_one(
                {"id": req_id, "project_id": question["project_id"]}, {"_id": 1}
            )
            if not req:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Linked requirement not found in this project.",
                )
        updates["requirement_id"] = req_id
    if data.get("question") is not None:
        updates["question"] = data["question"].strip()
    if data.get("reason") is not None:
        updates["reason"] = data["reason"].strip()

    if not updates:
        return question

    history = list(question.get("history") or [])
    history.append(
        {
            "action": "edited_question",
            "previous_question": question.get("question"),
            "previous_requirement_id": question.get("requirement_id"),
            "user_id": edited_by_user_id,
            "at": now.isoformat(),
        }
    )
    updates["history"] = history[-25:]
    updates["updated_at"] = now
    await db["clarification_questions"].update_one({"id": question["id"]}, {"$set": updates})
    updated = clean_doc(await db["clarification_questions"].find_one({"id": question["id"]})) or question
    if edited_by_user_id is not None:
        await record_activity(
            db,
            user_id=edited_by_user_id,
            project_id=question["project_id"],
            action="clarification.update",
            entity_type="clarification",
            entity_id=question["id"],
            summary=f"Edited clarification question #{question['id']}",
        )
    return updated


async def answer_clarification(
    db: AsyncDatabase,
    question: dict[str, Any],
    payload: ClarificationAnswerRequest,
    *,
    answered_by_user_id: Optional[int] = None,
) -> dict[str, Any]:
    now = utc_now()
    cleaned_answer = payload.answer.strip()
    prev_answer = question.get("answer")
    q_status = "confirmed" if payload.confirm_requirement else "answered"

    existing_reqs = [
        clean_doc(d) async for d in db["requirements"].find({"project_id": question["project_id"]})
    ]
    sibling_qs = [
        clean_doc(d)
        async for d in db["clarification_questions"].find(
            {"project_id": question["project_id"], "id": {"$ne": question["id"]}}
        )
    ]
    contradiction = _detect_contradictory_answer(cleaned_answer, existing_reqs, sibling_qs)

    history = list(question.get("history") or [])
    history.append(
        {
            "action": "edited_answer" if prev_answer else "answered",
            "status": q_status,
            "answer": cleaned_answer,
            "user_id": answered_by_user_id,
            "at": now.isoformat(),
        }
    )

    await db["clarification_questions"].update_one(
        {"id": question["id"]},
        {
            "$set": {
                "answer": cleaned_answer,
                "status": q_status,
                "answered_by_user_id": answered_by_user_id,
                "answered_at": now,
                "resolved_at": now if payload.confirm_requirement else question.get("resolved_at"),
                "history": history[-25:],
                "updated_at": now,
            }
        },
    )

    if contradiction:
        existing_conflict = await db["conflicts"].find_one(
            {
                "project_id": question["project_id"],
                "conflicting_statement": contradiction,
                "resolution_status": "open",
            }
        )
        if not existing_conflict:
            conflict_doc = ConflictDocument(
                id=await next_id(db, "conflicts"),
                project_id=question["project_id"],
                requirement_id=question.get("requirement_id"),
                conflicting_statement=contradiction,
                explanation=f'Clarification answer "{cleaned_answer}" conflicts with existing confirmed scope.',
                severity="high",
                resolution_status="open",
                created_at=now,
            )
            await insert_doc(db, "conflicts", conflict_doc)

    if question.get("requirement_id") is not None:
        req = clean_doc(await db["requirements"].find_one({"id": question["requirement_id"]}))
        if req:
            clarification_note = f"\nClarification: {cleaned_answer}"
            desc = req["requirement_description"]
            if prev_answer and f"\nClarification: {prev_answer}" in desc:
                desc = desc.replace(f"\nClarification: {prev_answer}", clarification_note)
            elif clarification_note not in desc:
                desc = f"{desc}{clarification_note}"
            new_status = "confirmed" if payload.confirm_requirement else "pending_review"
            new_conf = max(
                float(req.get("confidence_score", 0.75)),
                0.88 if payload.confirm_requirement else 0.78,
            )
            req_history = list(req.get("change_history") or [])
            req_history.append(
                {
                    "action": "clarified",
                    "user_id": answered_by_user_id,
                    "at": now.isoformat(),
                    "fields": ["requirement_description", "status"],
                }
            )
            await db["requirements"].update_one(
                {"id": req["id"]},
                {
                    "$set": {
                        "requirement_description": desc,
                        "status": new_status,
                        "confidence_score": new_conf,
                        "change_history": req_history[-25:],
                        "updated_at": now,
                    }
                },
            )
            await db["ambiguities"].update_many(
                {"requirement_id": req["id"], "resolution_status": "open"},
                {
                    "$set": {
                        "resolution_status": "resolved",
                        "resolved_at": now,
                        "resolved_by_user_id": answered_by_user_id,
                    }
                },
            )

    updated = clean_doc(await db["clarification_questions"].find_one({"id": question["id"]})) or question
    if contradiction:
        updated["contradiction_warning"] = contradiction
    if answered_by_user_id is not None:
        await record_activity(
            db,
            user_id=answered_by_user_id,
            project_id=question["project_id"],
            action="clarification.answer",
            entity_type="clarification",
            entity_id=question["id"],
            summary=f"{'Updated answer for' if prev_answer else 'Answered'} clarification question #{question['id']}",
        )
    return updated


async def reopen_clarification(
    db: AsyncDatabase,
    question: dict[str, Any],
    *,
    reopened_by_user_id: Optional[int] = None,
) -> dict[str, Any]:
    now = utc_now()
    history = list(question.get("history") or [])
    history.append(
        {
            "action": "reopened",
            "status": "pending",
            "user_id": reopened_by_user_id,
            "at": now.isoformat(),
        }
    )
    await db["clarification_questions"].update_one(
        {"id": question["id"]},
        {
            "$set": {
                "status": "pending",
                "resolved_at": None,
                "history": history[-25:],
                "updated_at": now,
            }
        },
    )
    if question.get("requirement_id") is not None:
        req = clean_doc(await db["requirements"].find_one({"id": question["requirement_id"]}))
        if req and req.get("status") == "confirmed":
            await db["requirements"].update_one(
                {"id": req["id"]},
                {"$set": {"status": "pending_review", "updated_at": now}},
            )
    updated = clean_doc(await db["clarification_questions"].find_one({"id": question["id"]})) or question
    if reopened_by_user_id is not None:
        await record_activity(
            db,
            user_id=reopened_by_user_id,
            project_id=question["project_id"],
            action="clarification.reopen",
            entity_type="clarification",
            entity_id=question["id"],
            summary=f"Reopened clarification question #{question['id']}",
        )
    return updated
