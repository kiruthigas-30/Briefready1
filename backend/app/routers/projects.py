from typing import Any

from fastapi import APIRouter, Depends, Response, status
from pymongo import DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import get_owned_project
from app.core.permissions import Permission, require_permission
from app.database.connection import get_db
from app.database.models import (
    ProjectDocument,
    cascade_delete_project,
    clean_doc,
    insert_doc,
    next_id,
    utc_now,
)
from app.services.file_service import delete_stored_files
from app.schemas.project import (
    ProjectCreate,
    ProjectDetailResponse,
    ProjectResponse,
    ProjectSummaryCounts,
    ProjectUpdate,
)

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreate,
    current_user: dict[str, Any] = Depends(require_permission(Permission.PROJECT_CREATE)),
    db: AsyncDatabase = Depends(get_db),
):
    now = utc_now()
    project_doc = ProjectDocument(
        id=await next_id(db, "projects"),
        user_id=current_user["id"],
        project_name=payload.project_name.strip(),
        project_description=payload.project_description.strip(),
        project_status=payload.project_status,
        created_at=now,
        updated_at=now,
    )
    return await insert_doc(db, "projects", project_doc)


@router.get("", response_model=list[ProjectResponse])
async def list_projects(
    current_user: dict[str, Any] = Depends(require_permission(Permission.PROJECT_READ)),
    db: AsyncDatabase = Depends(get_db),
):
    docs = (
        await db["projects"]
        .find({"user_id": current_user["id"]})
        .sort("updated_at", DESCENDING)
        .to_list(length=None)
    )
    return [clean_doc(d) for d in docs]


@router.get("/{project_id}", response_model=ProjectDetailResponse)
async def get_project(
    project_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.PROJECT_READ)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db)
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
        project_name=project["project_name"],
        project_description=project["project_description"],
        project_status=project["project_status"],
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
    project = await get_owned_project(project_id, current_user, db)
    updates = {
        field: value.strip() if isinstance(value, str) else value
        for field, value in payload.model_dump(exclude_unset=True).items()
    }
    if updates:
        updates["updated_at"] = utc_now()
        await db["projects"].update_one(
            {"id": project["id"]},
            {"$set": updates},
        )
        refreshed = clean_doc(await db["projects"].find_one({"id": project["id"]}))
        return refreshed or project
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.PROJECT_DELETE)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db)
    uploaded_docs = (
        await db["uploaded_files"]
        .find({"project_id": project["id"]}, {"stored_filename": 1})
        .to_list(length=None)
    )
    stored_filenames = [doc["stored_filename"] for doc in uploaded_docs if doc.get("stored_filename")]
    await cascade_delete_project(db, project["id"])
    delete_stored_files(stored_filenames)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
