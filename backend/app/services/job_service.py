import logging
from typing import Any, Awaitable, Callable, Optional
import uuid

from fastapi import HTTPException, status
from pymongo.asynchronous.database import AsyncDatabase

from app.database.connection import get_mongo_db
from app.database.models import BackgroundJobDocument, clean_doc, utc_now
from app.services.ai_service import AIProviderUnavailableError, run_project_analysis
from app.services.brief_service import generate_project_brief
from app.services.file_service import cleanup_orphaned_files

logger = logging.getLogger("briefready.jobs")


async def create_job(
    db: AsyncDatabase,
    *,
    user_id: int,
    job_type: str,
    project_id: Optional[int] = None,
) -> dict[str, Any]:
    doc = BackgroundJobDocument(
        id=str(uuid.uuid4()),
        user_id=user_id,
        project_id=project_id,
        job_type=job_type,
        status="queued",
        attempts=0,
        created_at=utc_now(),
    )
    payload = doc.model_dump()
    await db["background_jobs"].insert_one({"_id": payload["id"], **payload})
    return payload


async def get_owned_job(
    db: AsyncDatabase, job_id: str, current_user: dict[str, Any]
) -> dict[str, Any]:
    job = clean_doc(await db["background_jobs"].find_one({"id": job_id}))
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Background job not found.")
    if job["user_id"] != current_user["id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    return job


async def execute_tracked_job(
    job_id: str,
    worker_fn: Callable[[AsyncDatabase], Awaitable[dict[str, Any]]],
) -> None:
    """Execute a tracked background job with full lifecycle status & error persistence."""
    db = get_mongo_db()
    job = await db["background_jobs"].find_one({"id": job_id})
    if not job:
        return

    await db["background_jobs"].update_one(
        {"id": job_id},
        {"$set": {"status": "running", "started_at": utc_now()}, "$inc": {"attempts": 1}},
    )
    try:
        result = await worker_fn(db)
        await db["background_jobs"].update_one(
            {"id": job_id},
            {
                "$set": {
                    "status": "completed",
                    "result_summary": result,
                    "error_message": None,
                    "completed_at": utc_now(),
                }
            },
        )
    except Exception as exc:
        logger.warning("Background job %s failed: %s", job_id, type(exc).__name__)
        safe_msg = (
            str(exc)
            if isinstance(exc, (ValueError, AIProviderUnavailableError))
            else f"Job failed ({type(exc).__name__})."
        )
        try:
            await db["background_jobs"].update_one(
                {"id": job_id},
                {
                    "$set": {
                        "status": "failed",
                        "error_message": safe_msg[:1000],
                        "completed_at": utc_now(),
                    }
                },
            )
        except Exception as persist_exc:
            logger.error(
                "Failed to persist error status for background job %s: %s",
                job_id,
                type(persist_exc).__name__,
            )


async def run_analysis_job(
    job_id: str,
    *,
    project_id: int,
    content: str,
    conversation_id: Optional[int],
    input_type: str,
    mode: str,
    confirm_replace: bool,
    user_id: Optional[int] = None,
) -> None:
    async def _work(db: AsyncDatabase) -> dict[str, Any]:
        project = clean_doc(await db["projects"].find_one({"id": project_id}))
        if not project:
            raise ValueError("Project not found.")
        result = await run_project_analysis(
            db=db,
            project=project,
            content=content,
            conversation_id=conversation_id,
            input_type=input_type,
            mode=mode,
            confirm_replace=confirm_replace,
            user_id=user_id,
        )
        return {
            "project_id": project["id"],
            "provider": result["provider"],
            "is_fallback": result["is_fallback"],
            "mode": result["mode"],
            "counts": result["counts"],
        }

    await execute_tracked_job(job_id, _work)


async def run_brief_job(
    job_id: str,
    *,
    project_id: int,
    user_id: Optional[int] = None,
) -> None:
    async def _work(db: AsyncDatabase) -> dict[str, Any]:
        project = clean_doc(await db["projects"].find_one({"id": project_id}))
        if not project:
            raise ValueError("Project not found.")
        brief = await generate_project_brief(db, project, actor_user_id=user_id)
        return {
            "project_id": project["id"],
            "brief_id": brief["id"],
            "generated_by": brief["generated_by"],
        }

    await execute_tracked_job(job_id, _work)


async def run_cleanup_job(job_id: str) -> None:
    await execute_tracked_job(job_id, cleanup_orphaned_files)
