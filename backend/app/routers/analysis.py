from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pymongo import ASCENDING, DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import enforce_rate_limit, get_owned_project
from app.core.permissions import Permission, require_permission
from app.database.connection import get_db
from app.database.models import clean_doc
from app.routers.jobs import BackgroundJobResponse
from app.schemas.analysis import (
    AnalysisHistoryItem,
    AnalysisResultResponse,
    AnalysisTriggerRequest,
)
from app.services.ai_service import (
    AIProviderUnavailableError,
    get_provider_status,
    run_project_analysis,
)
from app.services.job_service import create_job, run_analysis_job

router = APIRouter(prefix="/analysis", tags=["Analysis"])


async def _resolve_analysis_content(
    db: AsyncDatabase,
    project_id: int,
    payload: AnalysisTriggerRequest,
) -> tuple[str, int | None]:
    content = payload.content.strip() if payload.content else None
    conversation_id = payload.conversation_id

    if not content and conversation_id is not None:
        conv = clean_doc(
            await db["conversations"].find_one(
                {"id": conversation_id, "project_id": project_id}
            )
        )
        if not conv:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found for this project.",
            )
        content = conv["original_content"]

    if not content:
        latest_docs = await (
            db["conversations"]
            .find({"project_id": project_id})
            .sort("created_at", DESCENDING)
            .limit(1)
            .to_list(length=1)
        )
        if latest_docs:
            latest_conv = clean_doc(latest_docs[0])
            if latest_conv:
                content = latest_conv["original_content"]
                conversation_id = latest_conv["id"]

    if not content or len(content.strip()) < 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide at least 10 characters of client conversation or requirement text to analyse.",
        )
    return content, conversation_id


@router.get("/providers/status", summary="Inspect AI provider availability and recent execution status")
async def provider_status(current_user: dict[str, Any] = Depends(require_permission(Permission.ANALYSIS_READ))):
    _ = current_user
    return get_provider_status()


@router.post(
    "/{project_id}",
    response_model=AnalysisResultResponse,
    dependencies=[Depends(enforce_rate_limit("ai_analysis", setting_attr="AI_RATE_LIMIT_PER_MINUTE"))],
    summary="Run AI requirement analysis (defaults to safe_merge to preserve confirmed items)",
)
async def trigger_analysis(
    project_id: int,
    payload: AnalysisTriggerRequest,
    current_user: dict[str, Any] = Depends(require_permission(Permission.ANALYSIS_RUN)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db)
    content, conversation_id = await _resolve_analysis_content(db, project["id"], payload)

    try:
        result = await run_project_analysis(
            db=db,
            project=project,
            content=content,
            conversation_id=conversation_id,
            input_type=payload.input_type,
            mode=payload.mode,
            confirm_replace=payload.confirm_replace,
        )
    except AIProviderUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    return AnalysisResultResponse(**result)


@router.post(
    "/{project_id}/preview",
    response_model=AnalysisResultResponse,
    dependencies=[Depends(enforce_rate_limit("ai_analysis", setting_attr="AI_RATE_LIMIT_PER_MINUTE"))],
    summary="Preview proposed AI analysis changes without mutating existing project requirements",
)
async def preview_analysis(
    project_id: int,
    payload: AnalysisTriggerRequest,
    current_user: dict[str, Any] = Depends(require_permission(Permission.ANALYSIS_RUN)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db)
    content, conversation_id = await _resolve_analysis_content(db, project["id"], payload)

    try:
        result = await run_project_analysis(
            db=db,
            project=project,
            content=content,
            conversation_id=conversation_id,
            input_type=payload.input_type,
            mode="preview",
            confirm_replace=False,
        )
    except AIProviderUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    return AnalysisResultResponse(**result)


@router.post(
    "/{project_id}/async",
    response_model=BackgroundJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(enforce_rate_limit("ai_analysis", setting_attr="AI_RATE_LIMIT_PER_MINUTE"))],
    summary="Queue asynchronous AI analysis and return a trackable job ID",
)
async def queue_analysis_job(
    project_id: int,
    payload: AnalysisTriggerRequest,
    background_tasks: BackgroundTasks,
    current_user: dict[str, Any] = Depends(require_permission(Permission.ANALYSIS_RUN)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db)
    content, conversation_id = await _resolve_analysis_content(db, project["id"], payload)
    job = await create_job(db, user_id=current_user["id"], project_id=project["id"], job_type="ai_analysis")
    background_tasks.add_task(
        run_analysis_job,
        job["id"],
        project_id=project["id"],
        content=content,
        conversation_id=conversation_id,
        input_type=payload.input_type,
        mode=payload.mode,
        confirm_replace=payload.confirm_replace,
    )
    return job


@router.get("/{project_id}", response_model=AnalysisResultResponse)
async def get_latest_analysis(
    project_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.ANALYSIS_READ)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db)
    requirements = [
        clean_doc(d)
        for d in await db["requirements"]
        .find({"project_id": project["id"]})
        .sort("id", ASCENDING)
        .to_list(length=None)
    ]
    ambiguities = [
        clean_doc(d)
        for d in await db["ambiguities"]
        .find({"project_id": project["id"]})
        .to_list(length=None)
    ]
    conflicts = [
        clean_doc(d)
        for d in await db["conflicts"]
        .find({"project_id": project["id"]})
        .to_list(length=None)
    ]
    questions = [
        clean_doc(d)
        for d in await db["clarification_questions"]
        .find({"project_id": project["id"]})
        .sort("id", ASCENDING)
        .to_list(length=None)
    ]
    latest_run_list = await (
        db["analysis_runs"]
        .find({"project_id": project["id"]})
        .sort("created_at", DESCENDING)
        .limit(1)
        .to_list(length=1)
    )
    latest_run = clean_doc(latest_run_list[0]) if latest_run_list else None

    counts = {
        "confirmed": sum(1 for r in requirements if r.get("status") in {"confirmed", "validated"}),
        "unclear": sum(1 for r in requirements if r.get("status") == "unclear"),
        "missing": sum(1 for r in requirements if r.get("status") == "missing"),
        "pending_review": sum(1 for r in requirements if r.get("status") == "pending_review"),
    }
    snapshot = latest_run.get("result_snapshot", {}) if latest_run else {}

    return AnalysisResultResponse(
        project_id=project["id"],
        project_summary=latest_run["summary"] if latest_run else project["project_description"],
        provider=latest_run["provider"] if latest_run else "none",
        is_fallback=latest_run.get("is_fallback", False) if latest_run else False,
        fallback_reason=snapshot.get("fallback_reason"),
        mode=latest_run.get("mode", "safe_merge") if latest_run else "safe_merge",
        preserved_confirmed_count=int(snapshot.get("preserved_confirmed_count", 0)),
        requirements=requirements,
        ambiguities=ambiguities,
        conflicts=conflicts,
        clarification_questions=questions,
        assumptions=list(snapshot.get("assumptions") or []),
        recommendations=list(snapshot.get("recommendations") or []),
        counts=counts,
    )


@router.get("/{project_id}/history", response_model=list[AnalysisHistoryItem])
async def get_analysis_history(
    project_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.ANALYSIS_READ)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db)
    docs = (
        await db["analysis_runs"]
        .find({"project_id": project["id"]})
        .sort("created_at", DESCENDING)
        .to_list(length=None)
    )
    return [clean_doc(d) for d in docs]
