from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import get_owned_project
from app.core.permissions import Permission, require_permission
from app.database.connection import get_db
from app.database.models import clean_doc
from app.schemas.analysis import (
    ClarificationAnswerRequest,
    ClarificationCreateRequest,
    ClarificationQuestionResponse,
    ClarificationUpdateRequest,
)
from app.services.clarification_service import (
    answer_clarification,
    create_clarification,
    list_clarifications,
    reopen_clarification,
    update_clarification,
)

router = APIRouter(tags=["Clarifications"])


@router.get(
    "/projects/{project_id}/clarifications",
    response_model=list[ClarificationQuestionResponse],
)
async def get_project_clarifications(
    project_id: int,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: dict[str, Any] = Depends(require_permission(Permission.CLARIFICATION_READ)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db, Permission.CLARIFICATION_READ)
    return await list_clarifications(db, project["id"], status_filter)


@router.post(
    "/projects/{project_id}/clarifications",
    response_model=ClarificationQuestionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_project_clarification(
    project_id: int,
    payload: ClarificationCreateRequest,
    current_user: dict[str, Any] = Depends(require_permission(Permission.CLARIFICATION_CREATE)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db, Permission.CLARIFICATION_CREATE)
    return await create_clarification(
        db,
        project,
        payload,
        created_by_user_id=current_user["id"],
    )


@router.put(
    "/clarifications/{question_id}",
    response_model=ClarificationQuestionResponse,
    summary="Edit a clarification question, reason, or linked requirement",
)
async def edit_clarification_question(
    question_id: int,
    payload: ClarificationUpdateRequest,
    current_user: dict[str, Any] = Depends(require_permission(Permission.CLARIFICATION_CREATE)),
    db: AsyncDatabase = Depends(get_db),
):
    question = clean_doc(
        await db["clarification_questions"].find_one({"id": question_id})
    )
    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Clarification question not found.",
        )
    await get_owned_project(
        question["project_id"], current_user, db, Permission.CLARIFICATION_CREATE
    )
    return await update_clarification(
        db,
        question,
        payload,
        edited_by_user_id=current_user["id"],
    )


@router.put(
    "/clarifications/{question_id}/answer",
    response_model=ClarificationQuestionResponse,
)
async def submit_clarification_answer(
    question_id: int,
    payload: ClarificationAnswerRequest,
    current_user: dict[str, Any] = Depends(require_permission(Permission.CLARIFICATION_ANSWER)),
    db: AsyncDatabase = Depends(get_db),
):
    question = clean_doc(
        await db["clarification_questions"].find_one({"id": question_id})
    )
    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Clarification question not found.",
        )
    await get_owned_project(
        question["project_id"], current_user, db, Permission.CLARIFICATION_ANSWER
    )
    return await answer_clarification(
        db,
        question,
        payload,
        answered_by_user_id=current_user["id"],
    )


@router.post(
    "/clarifications/{question_id}/reopen",
    response_model=ClarificationQuestionResponse,
    summary="Reopen an answered clarification question for renewed review",
)
async def reopen_clarification_question(
    question_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.CLARIFICATION_ANSWER)),
    db: AsyncDatabase = Depends(get_db),
):
    question = clean_doc(
        await db["clarification_questions"].find_one({"id": question_id})
    )
    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Clarification question not found.",
        )
    await get_owned_project(
        question["project_id"], current_user, db, Permission.CLARIFICATION_ANSWER
    )
    return await reopen_clarification(
        db,
        question,
        reopened_by_user_id=current_user["id"],
    )
