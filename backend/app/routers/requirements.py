from typing import Any, Optional

from fastapi import APIRouter, Depends, Query, Response, status
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import get_owned_project
from app.core.permissions import Permission, require_permission
from app.database.connection import get_db
from app.schemas.requirement import (
    RequirementCreate,
    RequirementResponse,
    RequirementUpdate,
)
from app.services.requirement_service import (
    create_requirement,
    delete_requirement,
    get_owned_requirement,
    list_project_requirements,
    update_requirement,
    validate_requirement,
)

router = APIRouter(tags=["Requirements"])


@router.get(
    "/projects/{project_id}/requirements",
    response_model=list[RequirementResponse],
)
async def list_requirements(
    project_id: int,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    q: Optional[str] = Query(default=None, max_length=120),
    category: Optional[str] = Query(default=None, max_length=80),
    priority: Optional[str] = Query(default=None),
    sort_by: str = Query(default="id", pattern="^(id|priority|updated_at|confidence_score)$"),
    sort_dir: str = Query(default="asc", pattern="^(asc|desc)$"),
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: dict[str, Any] = Depends(require_permission(Permission.REQUIREMENT_READ)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db, Permission.REQUIREMENT_READ)
    return await list_project_requirements(
        db,
        project["id"],
        status_filter,
        q=q,
        category=category,
        priority=priority,
        sort_by=sort_by,
        sort_dir=sort_dir,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/projects/{project_id}/requirements",
    response_model=RequirementResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_requirement(
    project_id: int,
    payload: RequirementCreate,
    current_user: dict[str, Any] = Depends(require_permission(Permission.REQUIREMENT_WRITE)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db, Permission.REQUIREMENT_WRITE)
    return await create_requirement(
        db,
        project["id"],
        payload,
        created_by_user_id=current_user["id"],
    )


@router.put("/requirements/{requirement_id}", response_model=RequirementResponse)
async def edit_requirement(
    requirement_id: int,
    payload: RequirementUpdate,
    current_user: dict[str, Any] = Depends(require_permission(Permission.REQUIREMENT_WRITE)),
    db: AsyncDatabase = Depends(get_db),
):
    req = await get_owned_requirement(db, requirement_id, current_user, Permission.REQUIREMENT_WRITE)
    return await update_requirement(db, req, payload, edited_by_user_id=current_user["id"])


@router.delete("/requirements/{requirement_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_requirement(
    requirement_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.REQUIREMENT_DELETE)),
    db: AsyncDatabase = Depends(get_db),
):
    req = await get_owned_requirement(db, requirement_id, current_user, Permission.REQUIREMENT_DELETE)
    await delete_requirement(db, req, deleted_by_user_id=current_user["id"])
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/requirements/{requirement_id}/validate", response_model=RequirementResponse)
async def mark_requirement_validated(
    requirement_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.REQUIREMENT_VALIDATE)),
    db: AsyncDatabase = Depends(get_db),
):
    req = await get_owned_requirement(db, requirement_id, current_user, Permission.REQUIREMENT_VALIDATE)
    return await validate_requirement(db, req, validated_by_user_id=current_user["id"])
