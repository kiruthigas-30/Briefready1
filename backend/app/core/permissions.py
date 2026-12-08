from enum import Enum
from typing import Any, Awaitable, Callable, Optional

from fastapi import Depends, HTTPException, status
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import get_current_user
from app.database.models import clean_doc


class Permission(str, Enum):
    PROJECT_READ = "project:read"
    PROJECT_CREATE = "project:create"
    PROJECT_UPDATE = "project:update"
    PROJECT_DELETE = "project:delete"

    CONVERSATION_READ = "conversation:read"
    CONVERSATION_WRITE = "conversation:write"
    CONVERSATION_DELETE = "conversation:delete"

    ANALYSIS_RUN = "analysis:run"
    ANALYSIS_READ = "analysis:read"

    REQUIREMENT_READ = "requirement:read"
    REQUIREMENT_WRITE = "requirement:write"
    REQUIREMENT_VALIDATE = "requirement:validate"
    REQUIREMENT_DELETE = "requirement:delete"

    AMBIGUITY_READ = "ambiguity:read"
    AMBIGUITY_WRITE = "ambiguity:write"
    AMBIGUITY_DELETE = "ambiguity:delete"

    CONFLICT_READ = "conflict:read"
    CONFLICT_WRITE = "conflict:write"
    CONFLICT_DELETE = "conflict:delete"

    CLARIFICATION_READ = "clarification:read"
    CLARIFICATION_CREATE = "clarification:create"
    CLARIFICATION_ANSWER = "clarification:answer"

    BRIEF_READ = "brief:read"
    BRIEF_GENERATE = "brief:generate"
    BRIEF_EDIT = "brief:edit"
    BRIEF_EXPORT = "brief:export"

    FILE_MANAGE = "file:manage"
    JOB_READ = "job:read"


_ALL_PERMISSIONS = frozenset(Permission)

_CLIENT_PERMISSIONS = frozenset(
    {
        Permission.PROJECT_READ,
        Permission.PROJECT_CREATE,
        Permission.PROJECT_UPDATE,
        Permission.CONVERSATION_READ,
        Permission.CONVERSATION_WRITE,
        Permission.ANALYSIS_READ,
        Permission.REQUIREMENT_READ,
        Permission.AMBIGUITY_READ,
        Permission.CONFLICT_READ,
        Permission.CLARIFICATION_READ,
        Permission.CLARIFICATION_CREATE,
        Permission.CLARIFICATION_ANSWER,
        Permission.BRIEF_READ,
        Permission.BRIEF_GENERATE,
        Permission.BRIEF_EXPORT,
        Permission.JOB_READ,
    }
)

ROLE_PERMISSIONS: dict[str, frozenset[Permission]] = {
    "Freelancer": _ALL_PERMISSIONS,
    "Client": _CLIENT_PERMISSIONS,
    # Legacy roles preserved for existing accounts without silent deletion or reassignment
    "Project Manager": _ALL_PERMISSIONS,
    "Development Team": frozenset(
        {
            Permission.PROJECT_READ,
            Permission.PROJECT_CREATE,
            Permission.PROJECT_UPDATE,
            Permission.CONVERSATION_READ,
            Permission.CONVERSATION_WRITE,
            Permission.ANALYSIS_RUN,
            Permission.ANALYSIS_READ,
            Permission.REQUIREMENT_READ,
            Permission.REQUIREMENT_WRITE,
            Permission.AMBIGUITY_READ,
            Permission.AMBIGUITY_WRITE,
            Permission.CONFLICT_READ,
            Permission.CONFLICT_WRITE,
            Permission.CLARIFICATION_READ,
            Permission.CLARIFICATION_CREATE,
            Permission.CLARIFICATION_ANSWER,
            Permission.BRIEF_READ,
            Permission.BRIEF_GENERATE,
            Permission.BRIEF_EXPORT,
            Permission.JOB_READ,
        }
    ),
    "Client / Reviewer": _CLIENT_PERMISSIONS,
}


def is_freelancer_role(role: str) -> bool:
    return role in {"Freelancer", "Project Manager", "Development Team"}


def is_client_role(role: str) -> bool:
    return role in {"Client", "Client / Reviewer"}


def require_role(*allowed_roles: str) -> Callable[[dict[str, Any]], dict[str, Any]]:
    """FastAPI dependency enforcing strict role membership."""
    allowed = frozenset(allowed_roles)

    async def _role_dependency(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        user_role = str(current_user.get("role", ""))
        if user_role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied for role '{user_role}'.",
            )
        return current_user

    return _role_dependency


def get_permissions_for_role(role: str) -> frozenset[Permission]:
    return ROLE_PERMISSIONS.get(role, frozenset())


def user_has_permission(user: dict[str, Any], permission: Permission) -> bool:
    return permission in get_permissions_for_role(str(user.get("role", "")))


def require_permission(permission: Permission) -> Callable[..., Awaitable[dict[str, Any]]]:
    """Reusable FastAPI dependency enforcing role-based permission authorization."""

    async def _dependency(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        if not user_has_permission(current_user, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{current_user.get('role')}' does not have permission '{permission.value}'.",
            )
        return current_user

    return _dependency


async def resolve_effective_project_role(
    db: AsyncDatabase,
    project: dict[str, Any],
    current_user: dict[str, Any],
) -> Optional[str]:
    """Return effective project role for owner, direct project member, or active org member."""
    if project["user_id"] == current_user["id"]:
        return str(current_user.get("role", "Freelancer"))

    proj_member = await db["project_members"].find_one(
        {"project_id": project["id"], "user_id": current_user["id"], "status": "active"},
        {"role": 1},
    )
    if proj_member and proj_member.get("role"):
        return str(proj_member["role"])

    org_id = project.get("organization_id")
    if org_id is not None:
        org_member = await db["organization_members"].find_one(
            {"organization_id": org_id, "user_id": current_user["id"], "status": "active"},
            {"role": 1},
        )
        if org_member and org_member.get("role"):
            return str(org_member["role"])

    return None


async def resolve_project_access(
    project_id: int,
    current_user: dict[str, Any],
    db: AsyncDatabase,
    required_permission: Optional[Permission] = None,
) -> dict[str, Any]:
    """Verify project visibility and effective role permission across owner/project/org boundaries."""
    project = clean_doc(await db["projects"].find_one({"id": project_id}))
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    effective_role = await resolve_effective_project_role(db, project, current_user)
    if effective_role is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    if required_permission is not None and required_permission not in get_permissions_for_role(effective_role):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role '{effective_role}' does not have permission '{required_permission.value}'.",
        )

    project["_effective_role"] = effective_role
    return project


async def can_manage_project_members(
    db: AsyncDatabase,
    project: dict[str, Any],
    current_user: dict[str, Any],
) -> bool:
    if project["user_id"] == current_user["id"]:
        return True
    effective_role = await resolve_effective_project_role(db, project, current_user)
    return effective_role == "Project Manager"


async def get_accessible_project_filter(
    db: AsyncDatabase,
    user_id: int,
) -> dict[str, Any]:
    """Build a MongoDB filter matching projects owned directly or shared via active memberships."""
    pm_docs = await (
        db["project_members"]
        .find({"user_id": user_id, "status": "active"}, {"project_id": 1})
        .to_list(length=500)
    )
    om_docs = await (
        db["organization_members"]
        .find({"user_id": user_id, "status": "active"}, {"organization_id": 1})
        .to_list(length=200)
    )
    shared_project_ids = [d["project_id"] for d in pm_docs if d.get("project_id") is not None]
    org_ids = [d["organization_id"] for d in om_docs if d.get("organization_id") is not None]

    clauses: list[dict[str, Any]] = [{"user_id": user_id}]
    if shared_project_ids:
        clauses.append({"id": {"$in": shared_project_ids}})
    if org_ids:
        clauses.append({"organization_id": {"$in": org_ids}})
    return clauses[0] if len(clauses) == 1 else {"$or": clauses}
