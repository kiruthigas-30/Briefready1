from typing import Any

from fastapi import APIRouter, Depends, Response, status
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import get_current_user, get_owned_project
from app.core.permissions import Permission, can_manage_project_members
from app.database.connection import get_db
from app.schemas.organization import (
    OrganizationCreate,
    OrganizationInviteAccept,
    OrganizationInviteCreate,
    OrganizationInviteResponse,
    OrganizationMemberResponse,
    OrganizationResponse,
    ProjectMemberCreate,
    ProjectMemberResponse,
)
from app.services.organization_service import (
    accept_org_invitation,
    assign_project_member,
    create_org_invitation,
    create_organization,
    list_org_members,
    list_project_members,
    list_user_organizations,
    revoke_org_member,
    revoke_project_member,
)

router = APIRouter(tags=["Organizations & Collaboration"])


@router.get(
    "/organizations",
    response_model=list[OrganizationResponse],
    summary="List organizations the current user owns or belongs to",
)
async def get_organizations(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    return await list_user_organizations(db, current_user["id"])


@router.post(
    "/organizations",
    response_model=OrganizationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an organization workspace",
)
async def create_org(
    payload: OrganizationCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    return await create_organization(db, name=payload.name, owner_user=current_user)


@router.get(
    "/organizations/{org_id}/members",
    response_model=list[OrganizationMemberResponse],
    summary="List organization members",
)
async def get_org_members(
    org_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    return await list_org_members(db, org_id, current_user["id"])


@router.post(
    "/organizations/{org_id}/invitations",
    response_model=OrganizationInviteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an expiring invitation to join the organization",
)
async def invite_to_org(
    org_id: int,
    payload: OrganizationInviteCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    return await create_org_invitation(
        db,
        org_id=org_id,
        actor_user=current_user,
        email=payload.email,
        role=payload.role,
        expires_hours=payload.expires_hours,
    )


@router.post(
    "/organizations/invitations/accept",
    response_model=OrganizationMemberResponse,
    summary="Accept an organization invitation matching the authenticated user's email",
)
async def accept_org_invite_body(
    payload: OrganizationInviteAccept,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    return await accept_org_invitation(db, raw_token=payload.token, accepting_user=current_user)


@router.post(
    "/organizations/invitations/{token}/accept",
    response_model=OrganizationMemberResponse,
    summary="Accept an organization invitation by path token matching the authenticated user's email",
)
async def accept_org_invite_path(
    token: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    return await accept_org_invitation(db, raw_token=token, accepting_user=current_user)


@router.delete(
    "/organizations/{org_id}/members/{member_user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove or revoke an organization member",
)
async def remove_org_member(
    org_id: int,
    member_user_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    await revoke_org_member(
        db, org_id=org_id, target_user_id=member_user_id, actor_user_id=current_user["id"]
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/projects/{project_id}/members",
    response_model=list[ProjectMemberResponse],
    summary="List project collaborators",
)
async def get_project_collaborators(
    project_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db, Permission.PROJECT_READ)
    return await list_project_members(db, project["id"])


@router.post(
    "/projects/{project_id}/members",
    response_model=ProjectMemberResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add or update a collaborator role on the project",
)
async def add_project_collaborator(
    project_id: int,
    payload: ProjectMemberCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db, Permission.PROJECT_UPDATE)
    if not await can_manage_project_members(db, project, current_user):
        from fastapi import HTTPException

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only project owners or Project Managers can manage collaborators.",
        )
    return await assign_project_member(
        db,
        project=project,
        email=payload.email,
        role=payload.role,
        actor_user_id=current_user["id"],
    )


@router.delete(
    "/projects/{project_id}/members/{member_user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a collaborator from the project",
)
async def remove_project_collaborator(
    project_id: int,
    member_user_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db, Permission.PROJECT_UPDATE)
    if not await can_manage_project_members(db, project, current_user):
        from fastapi import HTTPException

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only project owners or Project Managers can manage collaborators.",
        )
    await revoke_project_member(
        db,
        project_id=project["id"],
        member_user_id=member_user_id,
        actor_user_id=current_user["id"],
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
