from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from pydantic import BaseModel
from pymongo import DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import enforce_rate_limit
from app.core.permissions import Permission, require_permission
from app.database.connection import get_db
from app.database.models import clean_doc
from app.services.job_service import create_job, get_owned_job, run_cleanup_job

router = APIRouter(tags=["Background Jobs"])


class BackgroundJobResponse(BaseModel):
    id: str
    user_id: int
    project_id: Optional[int] = None
    job_type: str
    status: str
    attempts: int
    result_summary: Optional[dict[str, Any]] = None
    error_message: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


@router.get(
    "/jobs",
    response_model=list[BackgroundJobResponse],
    summary="List background jobs owned by the authenticated user",
)
async def list_jobs(
    project_id: Optional[int] = Query(default=None),
    job_status: Optional[str] = Query(default=None, alias="status"),
    current_user: dict[str, Any] = Depends(require_permission(Permission.JOB_READ)),
    db: AsyncDatabase = Depends(get_db),
):
    filt: dict[str, Any] = {"user_id": current_user["id"]}
    if project_id is not None:
        filt["project_id"] = project_id
    if job_status and job_status != "all":
        filt["status"] = job_status
    docs = (
        await db["background_jobs"]
        .find(filt)
        .sort("created_at", DESCENDING)
        .to_list(length=None)
    )
    return [clean_doc(d) for d in docs]


@router.get(
    "/jobs/{job_id}",
    response_model=BackgroundJobResponse,
    summary="Retrieve status and output of a tracked background job",
)
async def get_job_status(
    job_id: str,
    current_user: dict[str, Any] = Depends(require_permission(Permission.JOB_READ)),
    db: AsyncDatabase = Depends(get_db),
):
    return await get_owned_job(db, job_id, current_user)


@router.post(
    "/jobs/cleanup",
    response_model=BackgroundJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(enforce_rate_limit("jobs_cleanup", limit_per_minute=10))],
    summary="Queue asynchronous orphan file and expired token cleanup",
)
async def queue_cleanup_job(
    background_tasks: BackgroundTasks,
    current_user: dict[str, Any] = Depends(require_permission(Permission.FILE_MANAGE)),
    db: AsyncDatabase = Depends(get_db),
):
    job = await create_job(db, user_id=current_user["id"], job_type="storage_cleanup")
    background_tasks.add_task(run_cleanup_job, job["id"])
    return job
