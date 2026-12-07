from enum import Enum
from typing import Any, Callable

from fastapi import Depends, HTTPException, status

from app.core.dependencies import get_current_user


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


def require_permission(permission: Permission) -> Callable[[dict[str, Any]], dict[str, Any]]:
    """Reusable FastAPI dependency enforcing role-based permission authorization."""

    async def _dependency(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        if not user_has_permission(current_user, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{current_user.get('role')}' does not have permission '{permission.value}'.",
            )
        return current_user

    return _dependency
