from typing import Any, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response, status
from pymongo import ASCENDING, DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import get_owned_project
from app.core.permissions import (
    Permission,
    get_accessible_project_filter,
    require_permission,
    resolve_effective_project_role,
)
from app.database.connection import get_db
from app.database.models import (
    ProjectDocument,
    cascade_delete_project,
    clean_doc,
    insert_doc,
    next_id,
    utc_now,
)
from app.schemas.project import (
    ProjectCreate,
    ProjectDetailResponse,
    ProjectResponse,
    ProjectSummaryCounts,
    ProjectUpdate,
)
from app.services.activity_service import record_activity
from app.services.email_service import send_project_notification_email_async
from app.services.file_service import delete_stored_files_async

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreate,
    background_tasks: BackgroundTasks,
    current_user: dict[str, Any] = Depends(require_permission(Permission.PROJECT_CREATE)),
    db: AsyncDatabase = Depends(get_db),
):
    if payload.organization_id is not None:
        org = clean_doc(await db["organizations"].find_one({"id": payload.organization_id}))
        if not org:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Organization not found.",
            )
        if org["owner_user_id"] != current_user["id"]:
            membership = await db["organization_members"].find_one(
                {
                    "organization_id": payload.organization_id,
                    "user_id": current_user["id"],
                    "status": "active",
                }
            )
            if not membership:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You are not an active member of the selected organization.",
                )

    now = utc_now()
    project_doc = ProjectDocument(
        id=await next_id(db, "projects"),
        user_id=current_user["id"],
        organization_id=payload.organization_id,
        project_name=payload.project_name.strip(),
        project_description=payload.project_description.strip(),
        project_status=payload.project_status,
        archived_at=now if payload.project_status == "archived" else None,
        created_at=now,
        updated_at=now,
    )
    created = await insert_doc(db, "projects", project_doc)
    created["effective_role"] = "owner"
    await record_activity(
        db,
        user_id=current_user["id"],
        project_id=created["id"],
        organization_id=created.get("organization_id"),
        action="project.create",
        entity_type="project",
        entity_id=created["id"],
        summary=f"Created project '{created['project_name']}'",
    )
    if current_user.get("email"):
        background_tasks.add_task(
            send_project_notification_email_async,
            current_user["email"],
            current_user.get("full_name") or "there",
            event_type="project_created",
            project_name=created["project_name"],
            project_id=created["id"],
            role=str(current_user.get("role") or "Freelancer"),
            summary=created.get("project_description") or "",
        )
    return created


@router.get("", response_model=list[ProjectResponse])
async def list_projects(
    q: Optional[str] = Query(default=None, max_length=120),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    organization_id: Optional[int] = Query(default=None),
    include_archived: bool = Query(default=False),
    sort_by: str = Query(default="updated_at", pattern="^(updated_at|created_at|project_name|id)$"),
    sort_dir: str = Query(default="desc", pattern="^(asc|desc)$"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: dict[str, Any] = Depends(require_permission(Permission.PROJECT_READ)),
    db: AsyncDatabase = Depends(get_db),
):
    clauses: list[dict[str, Any]] = [await get_accessible_project_filter(db, current_user["id"])]

    if status_filter and status_filter != "all":
        clauses.append({"project_status": status_filter})
    elif not include_archived:
        clauses.append({"project_status": {"$ne": "archived"}})

    if organization_id is not None:
        clauses.append({"organization_id": organization_id})

    if q and q.strip():
        escaped = "".join(ch if ch.isalnum() or ch.isspace() else f"\\{ch}" for ch in q.strip())
        clauses.append(
            {
                "$or": [
                    {"project_name": {"$regex": escaped, "$options": "i"}},
                    {"project_description": {"$regex": escaped, "$options": "i"}},
                ]
            }
        )

    mongo_query: dict[str, Any] = clauses[0] if len(clauses) == 1 else {"$and": clauses}
    direction = ASCENDING if sort_dir == "asc" else DESCENDING
    docs = (
        await db["projects"]
        .find(mongo_query)
        .sort(sort_by, direction)
        .skip(offset)
        .limit(limit)
        .to_list(length=limit)
    )
    results: list[dict[str, Any]] = []
    for raw in docs:
        cleaned = clean_doc(raw)
        if cleaned:
            cleaned["effective_role"] = await resolve_effective_project_role(db, cleaned, current_user)
            results.append(cleaned)
    return results


@router.get("/{project_id}", response_model=ProjectDetailResponse)
async def get_project(
    project_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.PROJECT_READ)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db, Permission.PROJECT_READ)
    reqs = (
        await db["requirements"]
        .find({"project_id": project["id"]}, {"status": 1})
        .to_list(length=None)
    )
    open_amb = await db["ambiguities"].count_documents(
        {"project_id": project["id"], "resolution_status": "open"}
    )
    open_conf = await db["conflicts"].count_documents(
        {"project_id": project["id"], "resolution_status": "open"}
    )
    pending_clar = await db["clarification_questions"].count_documents(
        {"project_id": project["id"], "status": "pending"}
    )
    has_brief = (
        await db["project_briefs"].find_one(
            {"project_id": project["id"]}, {"_id": 1}
        )
        is not None
    )
    latest_conv = await (
        db["conversations"]
        .find({"project_id": project["id"]}, {"id": 1})
        .sort("created_at", DESCENDING)
        .limit(1)
        .to_list(length=1)
    )

    counts = ProjectSummaryCounts(
        confirmed=sum(1 for r in reqs if r.get("status") in {"confirmed", "validated"}),
        unclear=sum(1 for r in reqs if r.get("status") == "unclear"),
        missing=sum(1 for r in reqs if r.get("status") == "missing"),
        pending_review=sum(1 for r in reqs if r.get("status") == "pending_review"),
        ambiguities_open=open_amb,
        conflicts_open=open_conf,
        clarifications_pending=pending_clar,
    )

    return ProjectDetailResponse(
        id=project["id"],
        user_id=project["user_id"],
        organization_id=project.get("organization_id"),
        project_name=project["project_name"],
        project_description=project["project_description"],
        project_status=project["project_status"],
        archived_at=project.get("archived_at"),
        effective_role=project.get("_effective_role") or project.get("effective_role"),
        created_at=project["created_at"],
        updated_at=project["updated_at"],
        counts=counts,
        has_brief=has_brief,
        latest_conversation_id=latest_conv[0]["id"] if latest_conv else None,
    )


@router.put("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: int,
    payload: ProjectUpdate,
    current_user: dict[str, Any] = Depends(require_permission(Permission.PROJECT_UPDATE)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db, Permission.PROJECT_UPDATE)
    updates = {
        field: value.strip() if isinstance(value, str) else value
        for field, value in payload.model_dump(exclude_unset=True).items()
    }
    if updates:
        now = utc_now()
        updates["updated_at"] = now
        if updates.get("project_status") == "archived":
            updates["archived_at"] = now
        elif "project_status" in updates and updates["project_status"] != "archived":
            updates["archived_at"] = None
        await db["projects"].update_one(
            {"id": project["id"]},
            {"$set": updates},
        )
        refreshed = clean_doc(await db["projects"].find_one({"id": project["id"]})) or project
        refreshed["effective_role"] = project.get("_effective_role") or project.get("effective_role")
        await record_activity(
            db,
            user_id=current_user["id"],
            project_id=project["id"],
            organization_id=project.get("organization_id"),
            action="project.update",
            entity_type="project",
            entity_id=project["id"],
            summary=f"Updated project '{refreshed['project_name']}'",
        )
        return refreshed
    return project


@router.post("/{project_id}/archive", response_model=ProjectResponse)
async def archive_project(
    project_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.PROJECT_UPDATE)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db, Permission.PROJECT_UPDATE)
    now = utc_now()
    await db["projects"].update_one(
        {"id": project["id"]},
        {"$set": {"project_status": "archived", "archived_at": now, "updated_at": now}},
    )
    refreshed = clean_doc(await db["projects"].find_one({"id": project["id"]})) or project
    refreshed["effective_role"] = project.get("_effective_role") or project.get("effective_role")
    await record_activity(
        db,
        user_id=current_user["id"],
        project_id=project["id"],
        organization_id=project.get("organization_id"),
        action="project.archive",
        entity_type="project",
        entity_id=project["id"],
        summary=f"Archived project '{refreshed['project_name']}'",
    )
    return refreshed


@router.post("/{project_id}/unarchive", response_model=ProjectResponse)
async def unarchive_project(
    project_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.PROJECT_UPDATE)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db, Permission.PROJECT_UPDATE)
    has_brief = await db["project_briefs"].find_one({"project_id": project["id"]}, {"_id": 1}) is not None
    req_count = await db["requirements"].count_documents({"project_id": project["id"]})
    restored_status = "brief_ready" if has_brief else ("analysed" if req_count > 0 else "draft")
    now = utc_now()
    await db["projects"].update_one(
        {"id": project["id"]},
        {"$set": {"project_status": restored_status, "archived_at": None, "updated_at": now}},
    )
    refreshed = clean_doc(await db["projects"].find_one({"id": project["id"]})) or project
    refreshed["effective_role"] = project.get("_effective_role") or project.get("effective_role")
    await record_activity(
        db,
        user_id=current_user["id"],
        project_id=project["id"],
        organization_id=project.get("organization_id"),
        action="project.unarchive",
        entity_type="project",
        entity_id=project["id"],
        summary=f"Restored archived project '{refreshed['project_name']}' to {restored_status}",
    )
    return refreshed


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.PROJECT_DELETE)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db, Permission.PROJECT_DELETE)
    uploaded_docs = (
        await db["uploaded_files"]
        .find({"project_id": project["id"]}, {"stored_filename": 1})
        .to_list(length=None)
    )
    stored_filenames = [doc["stored_filename"] for doc in uploaded_docs if doc.get("stored_filename")]
    await cascade_delete_project(db, project["id"])
    await delete_stored_files_async(stored_filenames)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
