from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import get_settings
from app.core.dependencies import get_current_user
from app.core.permissions import get_permissions_for_role
from app.database.connection import get_db
from app.database.models import clean_doc, utc_now
from app.schemas.auth import GenericAuthResponse
from app.schemas.user import UserPasswordChangeRequest, UserResponse, UserUpdateRequest
from app.services.auth_service import change_user_password

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserResponse, summary="Get authenticated user profile")
async def get_profile(current_user: dict[str, Any] = Depends(get_current_user)):
    return current_user


@router.get("/me/permissions", summary="Inspect effective RBAC permissions for the authenticated user")
async def get_my_permissions(current_user: dict[str, Any] = Depends(get_current_user)):
    perms = sorted(p.value for p in get_permissions_for_role(current_user["role"]))
    return {"role": current_user["role"], "permissions": perms}


@router.put(
    "/me",
    response_model=UserResponse,
    summary="Update editable profile fields (role changes blocked to prevent privilege escalation)",
    responses={403: {"description": "Role change not allowed via profile update"}},
)
async def update_profile(
    payload: UserUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    updates = payload.model_dump(exclude_unset=True)
    if "role" in updates:
        requested_role = updates.pop("role")
        if requested_role is not None and requested_role != current_user["role"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Role changes cannot be performed through profile updates.",
            )
    cleaned_updates: dict[str, Any] = {
        field: value.strip() if isinstance(value, str) else value
        for field, value in updates.items()
    }
    if cleaned_updates:
        cleaned_updates["updated_at"] = utc_now()
        await db["users"].update_one(
            {"id": current_user["id"]},
            {"$set": cleaned_updates},
        )
        updated = clean_doc(await db["users"].find_one({"id": current_user["id"]}))
        return updated or current_user
    return current_user


@router.put(
    "/me/password",
    response_model=GenericAuthResponse,
    summary="Change authenticated user's password and revoke existing sessions",
    responses={400: {"description": "Incorrect current password or invalid new password"}},
)
async def update_password(
    payload: UserPasswordChangeRequest,
    response: Response,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    await change_user_password(db, current_user, payload.current_password, payload.new_password)
    current_settings = get_settings()
    for key, path in (
        (current_settings.COOKIE_NAME, "/"),
        (current_settings.REFRESH_COOKIE_NAME, "/api/auth"),
    ):
        response.delete_cookie(
            key=key,
            httponly=True,
            samesite=current_settings.COOKIE_SAMESITE,
            secure=current_settings.cookie_secure,
            path=path,
        )
    return GenericAuthResponse(
        ok=True,
        message="Password updated successfully. Please sign in again with your new password.",
    )
