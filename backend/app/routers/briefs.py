import asyncio
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response, status
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import get_owned_project
from app.core.permissions import Permission, require_permission, user_has_permission
from app.database.connection import get_db
from app.database.models import clean_doc
from app.routers.jobs import BackgroundJobResponse
from app.schemas.brief import (
    BriefVersionCompareResponse,
    BriefVersionResponse,
    ProjectBriefResponse,
    ProjectBriefUpdate,
    RegenerateBriefSectionRequest,
)
from app.services.activity_service import record_activity
from app.services.email_service import send_project_notification_email_async
from app.services.brief_service import (
    approve_project_brief,
    compare_brief_versions,
    generate_project_brief,
    list_brief_versions,
    regenerate_brief_section,
    render_brief_docx,
    render_brief_markdown,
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
    background_tasks: BackgroundTasks,
    preserve_manual_edits: bool = Query(default=True),
    current_user: dict[str, Any] = Depends(require_permission(Permission.BRIEF_GENERATE)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db, Permission.BRIEF_GENERATE)
    brief = await generate_project_brief(
        db,
        project,
        preserve_manual_edits=preserve_manual_edits,
        actor_user_id=current_user["id"],
    )
    if current_user.get("email"):
        background_tasks.add_task(
            send_project_notification_email_async,
            current_user["email"],
            current_user.get("full_name") or "there",
            event_type="brief_generated",
            project_name=project["project_name"],
            project_id=project["id"],
            role=str(current_user.get("role") or "Freelancer"),
            summary=brief.get("executive_summary") or brief.get("project_overview") or "",
        )
    return brief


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
    project = await get_owned_project(project_id, current_user, db, Permission.BRIEF_GENERATE)
    job = await create_job(
        db, user_id=current_user["id"], project_id=project["id"], job_type="brief_generation"
    )
    background_tasks.add_task(
        run_brief_job, job["id"], project_id=project["id"], user_id=current_user["id"]
    )
    return job


@router.get("/projects/{project_id}/brief", response_model=ProjectBriefResponse)
async def get_brief(
    project_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.BRIEF_READ)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db, Permission.BRIEF_READ)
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
    project = await get_owned_project(project_id, current_user, db, Permission.BRIEF_EDIT)
    brief = clean_doc(
        await db["project_briefs"].find_one({"project_id": project["id"]})
    )
    if not brief:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project brief has not been generated yet.",
        )
    return await update_project_brief(db, brief, payload, updated_by_user_id=current_user["id"])


@router.post(
    "/projects/{project_id}/brief/regenerate-section",
    response_model=ProjectBriefResponse,
    summary="Regenerate a single section of the project brief without overwriting other sections",
)
async def regenerate_section(
    project_id: int,
    payload: RegenerateBriefSectionRequest,
    current_user: dict[str, Any] = Depends(require_permission(Permission.BRIEF_EDIT)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db, Permission.BRIEF_EDIT)
    brief = clean_doc(await db["project_briefs"].find_one({"project_id": project["id"]}))
    if not brief:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project brief has not been generated yet.",
        )
    return await regenerate_brief_section(
        db,
        project,
        brief,
        payload.section,
        regenerated_by_user_id=current_user["id"],
    )


@router.post(
    "/projects/{project_id}/brief/approve",
    response_model=ProjectBriefResponse,
    summary="Validate brief completeness and mark the project brief as approved",
)
async def approve_brief(
    project_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.BRIEF_EDIT)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db, Permission.BRIEF_EDIT)
    brief = clean_doc(await db["project_briefs"].find_one({"project_id": project["id"]}))
    if not brief:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project brief has not been generated yet.",
        )
    return await approve_project_brief(
        db,
        project,
        brief,
        approved_by_user_id=current_user["id"],
    )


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
    project = await get_owned_project(project_id, current_user, db, Permission.BRIEF_READ)
    return await list_brief_versions(db, project["id"])


@router.get(
    "/projects/{project_id}/brief/versions/compare",
    response_model=BriefVersionCompareResponse,
    summary="Compare section-by-section diffs between two historical brief versions",
)
async def diff_brief_versions(
    project_id: int,
    from_version: int = Query(..., ge=1),
    to_version: int = Query(..., ge=1),
    current_user: dict[str, Any] = Depends(require_permission(Permission.BRIEF_READ)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db, Permission.BRIEF_READ)
    return await compare_brief_versions(db, project["id"], from_version, to_version)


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
    project = await get_owned_project(project_id, current_user, db, Permission.BRIEF_EDIT)
    return await restore_brief_version(db, project, version_number, restored_by_user_id=current_user["id"])


@router.get("/projects/{project_id}/brief/export")
async def export_brief(
    project_id: int,
    format: str = Query(default="pdf", pattern="^(pdf|docx|markdown|md)$"),
    current_user: dict[str, Any] = Depends(require_permission(Permission.BRIEF_EXPORT)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db, Permission.BRIEF_EXPORT)
    brief = clean_doc(
        await db["project_briefs"].find_one({"project_id": project["id"]})
    )
    if not brief:
        if not user_has_permission(current_user, Permission.BRIEF_GENERATE):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project brief has not been generated yet.",
            )
        brief = await generate_project_brief(db, project, actor_user_id=current_user["id"])

    stem = project["project_name"].lower().replace(" ", "_")
    fmt = format.lower()
    if fmt in {"markdown", "md"}:
        md_text = render_brief_markdown(project, brief)
        filename = sanitize_filename(f"{stem}_brief.md")
        await record_activity(
            db,
            user_id=current_user["id"],
            project_id=project["id"],
            organization_id=project.get("organization_id"),
            action="brief.export",
            entity_type="project_brief",
            entity_id=brief["id"],
            summary=f"Exported project brief v{brief.get('version', 1)} as Markdown",
        )
        return Response(
            content=md_text.encode("utf-8"),
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    if fmt == "docx":
        docx_bytes = await asyncio.to_thread(render_brief_docx, project, brief)
        filename = sanitize_filename(f"{stem}_brief.docx")
        await record_activity(
            db,
            user_id=current_user["id"],
            project_id=project["id"],
            organization_id=project.get("organization_id"),
            action="brief.export",
            entity_type="project_brief",
            entity_id=brief["id"],
            summary=f"Exported project brief v{brief.get('version', 1)} as DOCX",
        )
        return Response(
            content=docx_bytes,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    pdf_bytes = await asyncio.to_thread(render_brief_pdf, project, brief)
    filename = sanitize_filename(f"{stem}_brief.pdf")
    await record_activity(
        db,
        user_id=current_user["id"],
        project_id=project["id"],
        organization_id=project.get("organization_id"),
        action="brief.export",
        entity_type="project_brief",
        entity_id=brief["id"],
        summary=f"Exported project brief v{brief.get('version', 1)} as PDF",
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
