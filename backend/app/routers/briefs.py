from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import get_owned_project
from app.core.permissions import Permission, require_permission, user_has_permission
from app.database.connection import get_db
from app.database.models import clean_doc
from app.routers.jobs import BackgroundJobResponse
from app.schemas.brief import BriefVersionResponse, ProjectBriefResponse, ProjectBriefUpdate
from app.services.brief_service import (
    generate_project_brief,
    list_brief_versions,
    render_brief_pdf,
    restore_brief_version,
    update_project_brief,
)
from app.services.job_service import create_job, run_brief_job
from app.utils.validators import sanitize_filename

router = APIRouter(tags=["Project Briefs"])


@router.post(
    "/projects/{project_id}/brief/generate",
    response_model=ProjectBriefResponse,
)
async def generate_brief(
    project_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.BRIEF_GENERATE)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db)
    return await generate_project_brief(db, project)


@router.post(
    "/projects/{project_id}/brief/generate/async",
    response_model=BackgroundJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue asynchronous brief generation and return a trackable job ID",
)
async def generate_brief_async(
    project_id: int,
    background_tasks: BackgroundTasks,
    current_user: dict[str, Any] = Depends(require_permission(Permission.BRIEF_GENERATE)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db)
    job = await create_job(db, user_id=current_user["id"], project_id=project["id"], job_type="brief_generation")
    background_tasks.add_task(run_brief_job, job["id"], project_id=project["id"])
    return job


@router.get("/projects/{project_id}/brief", response_model=ProjectBriefResponse)
async def get_brief(
    project_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.BRIEF_READ)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db)
    brief = clean_doc(
        await db["project_briefs"].find_one({"project_id": project["id"]})
    )
    if not brief:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project brief has not been generated yet.",
        )
    return brief


@router.put("/projects/{project_id}/brief", response_model=ProjectBriefResponse)
async def edit_brief(
    project_id: int,
    payload: ProjectBriefUpdate,
    current_user: dict[str, Any] = Depends(require_permission(Permission.BRIEF_EDIT)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db)
    brief = clean_doc(
        await db["project_briefs"].find_one({"project_id": project["id"]})
    )
    if not brief:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project brief has not been generated yet.",
        )
    return await update_project_brief(db, brief, payload, updated_by_user_id=current_user["id"])


@router.get(
    "/projects/{project_id}/brief/versions",
    response_model=list[BriefVersionResponse],
    summary="List historical snapshots of the project brief",
)
async def get_brief_versions(
    project_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.BRIEF_READ)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db)
    return await list_brief_versions(db, project["id"])


@router.post(
    "/projects/{project_id}/brief/versions/{version_number}/restore",
    response_model=ProjectBriefResponse,
    summary="Restore a prior version of the project brief as a new version",
)
async def restore_brief(
    project_id: int,
    version_number: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.BRIEF_EDIT)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db)
    return await restore_brief_version(db, project, version_number, restored_by_user_id=current_user["id"])


@router.get("/projects/{project_id}/brief/export")
async def export_brief_pdf(
    project_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.BRIEF_EXPORT)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db)
    brief = clean_doc(
        await db["project_briefs"].find_one({"project_id": project["id"]})
    )
    if not brief:
        if not user_has_permission(current_user, Permission.BRIEF_GENERATE):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project brief has not been generated yet.",
            )
        brief = await generate_project_brief(db, project)

    pdf_bytes = render_brief_pdf(project, brief)
    filename = sanitize_filename(f"{project['project_name'].lower().replace(' ', '_')}_brief.pdf")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
