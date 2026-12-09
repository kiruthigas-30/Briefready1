from datetime import datetime, timedelta, timezone
import logging
from typing import Any, Optional
import uuid

from fastapi import HTTPException, status
import jwt
from pymongo import ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_opaque_token,
    hash_opaque_token,
    hash_password,
    verify_password,
)
from app.database.models import (
    EmailVerificationTokenDocument,
    PasswordResetTokenDocument,
    RefreshTokenDocument,
    RevokedTokenDocument,
    UserDocument,
    clean_doc,
    insert_doc,
    next_id,
    utc_now,
)
from app.schemas.auth import LoginRequest, RegisterRequest
from app.services.email_service import (
    send_password_reset_email_async,
    send_security_notification_email_async,
    send_verification_email_async,
    send_welcome_email_async,
)

logger = logging.getLogger("briefready.auth")


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


async def _issue_email_verification(db: AsyncDatabase, user: dict[str, Any]) -> str:
    settings = get_settings()
    now = utc_now()
    await db["email_verification_tokens"].update_many(
        {"user_id": user["id"], "used_at": None},
        {"$set": {"used_at": now}},
    )
    raw_token = generate_opaque_token(32)
    doc = EmailVerificationTokenDocument(
        id=await next_id(db, "email_verification_tokens"),
        user_id=user["id"],
        token_hash=hash_opaque_token(raw_token),
        expires_at=now + timedelta(minutes=settings.EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES),
    )
    await insert_doc(db, "email_verification_tokens", doc)
    return raw_token


async def register_user(db: AsyncDatabase, payload: RegisterRequest) -> dict[str, Any]:
    normalized_email = payload.email.strip().lower()
    existing = await db["users"].find_one({"email": normalized_email}, {"_id": 1})
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    now = utc_now()
    user_doc = UserDocument(
        id=await next_id(db, "users"),
        full_name=payload.full_name.strip(),
        email=normalized_email,
        hashed_password=hash_password(payload.password),
        workspace_name=payload.workspace_name.strip(),
        role=payload.role,
        email_verified=False,
        token_version=1,
        accepted_terms_at=now,
        created_at=now,
        updated_at=now,
    )
    try:
        user = await insert_doc(db, "users", user_doc)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    raw_verification = await _issue_email_verification(db, user)
    try:
        await send_welcome_email_async(
            user["email"],
            user["full_name"],
            role=str(user.get("role") or "Freelancer"),
            workspace_name=str(user.get("workspace_name") or ""),
        )
    except Exception as exc:
        logger.warning("Optional welcome email failed (%s).", type(exc).__name__)
    try:
        await send_verification_email_async(user["email"], user["full_name"], raw_verification)
    except Exception as exc:
        logger.warning("Verification email dispatch failed (%s).", type(exc).__name__)
    return user


async def _issue_session_tokens(
    db: AsyncDatabase, user: dict[str, Any], *, remember: bool, family_id: Optional[str] = None
) -> tuple[str, datetime, str, datetime, int, int]:
    settings = get_settings()
    now = utc_now()
    access_ttl_minutes = (
        settings.REMEMBER_TOKEN_EXPIRE_MINUTES
        if remember and settings.ACCESS_TOKEN_EXPIRE_MINUTES >= 1440
        else settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    access_token, _jti, access_expires_at = create_access_token(
        subject=str(user["id"]),
        expires_delta=timedelta(minutes=access_ttl_minutes),
        extra_claims={
            "email": user["email"],
            "tv": int(user.get("token_version") or 1),
            "role": user["role"],
        },
    )

    refresh_days = (
        settings.REFRESH_TOKEN_EXPIRE_DAYS
        if remember
        else max(1, min(7, settings.REFRESH_TOKEN_EXPIRE_DAYS))
    )
    raw_refresh = generate_opaque_token(48)
    refresh_expires_at = now + timedelta(days=refresh_days)
    refresh_id = await next_id(db, "refresh_tokens")
    refresh_doc = RefreshTokenDocument(
        id=refresh_id,
        user_id=user["id"],
        family_id=family_id or uuid.uuid4().hex,
        token_hash=hash_opaque_token(raw_refresh),
        expires_at=refresh_expires_at,
        created_at=now,
    )
    await insert_doc(db, "refresh_tokens", refresh_doc)
    return access_token, access_expires_at, raw_refresh, refresh_expires_at, int(access_ttl_minutes * 60), refresh_id


async def authenticate_user(
    db: AsyncDatabase, payload: LoginRequest
) -> tuple[dict[str, Any], str, datetime, str, datetime, int]:
    normalized_email = payload.email.strip().lower()
    user = clean_doc(await db["users"].find_one({"email": normalized_email}))
    if not user or not verify_password(payload.password, user.get("hashed_password") or ""):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    settings = get_settings()
    if settings.REQUIRE_EMAIL_VERIFICATION and not user.get("email_verified", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Please verify your email address before signing in.",
        )

    access_token, access_exp, raw_refresh, refresh_exp, expires_in, _ = await _issue_session_tokens(
        db, user, remember=payload.remember
    )
    return user, access_token, access_exp, raw_refresh, refresh_exp, expires_in


async def refresh_user_session(
    db: AsyncDatabase, raw_refresh_token: str
) -> tuple[dict[str, Any], str, datetime, str, datetime, int]:
    now = utc_now()
    token_hash = hash_opaque_token(raw_refresh_token)
    claimed = clean_doc(
        await db["refresh_tokens"].find_one_and_update(
            {"token_hash": token_hash, "revoked_at": None},
            {"$set": {"revoked_at": now}},
            return_document=ReturnDocument.AFTER,
        )
    )

    if claimed is None:
        existing = clean_doc(await db["refresh_tokens"].find_one({"token_hash": token_hash}))
        if existing is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        await db["refresh_tokens"].update_many(
            {"family_id": existing["family_id"], "revoked_at": None},
            {"$set": {"revoked_at": now}},
        )
        await db["users"].update_one({"id": existing["user_id"]}, {"$inc": {"token_version": 1}})
        logger.warning(
            "Refresh token reuse detected for user_id=%s family_id=%s",
            existing["user_id"],
            existing["family_id"],
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token reuse detected. Session revoked.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = clean_doc(await db["users"].find_one({"id": claimed["user_id"]}))
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user no longer exists.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if _as_utc(claimed["expires_at"]) <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    settings = get_settings()
    if settings.REQUIRE_EMAIL_VERIFICATION and not user.get("email_verified", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Please verify your email address before continuing.",
        )

    access_token, access_exp, new_raw_refresh, refresh_exp, expires_in, new_refresh_id = await _issue_session_tokens(
        db, user, remember=True, family_id=claimed["family_id"]
    )
    await db["refresh_tokens"].update_one(
        {"id": claimed["id"]},
        {"$set": {"replaced_by_id": new_refresh_id}},
    )
    return user, access_token, access_exp, new_raw_refresh, refresh_exp, expires_in


async def revoke_token(db: AsyncDatabase, token: str) -> None:
    try:
        payload = decode_access_token(token)
    except jwt.InvalidTokenError:
        return

    jti = payload.get("jti")
    exp = payload.get("exp")
    if not jti:
        return

    expires_at = (
        datetime.fromtimestamp(int(exp), tz=timezone.utc)
        if exp
        else utc_now() + timedelta(days=1)
    )
    existing = await db["revoked_tokens"].find_one({"jti": jti}, {"_id": 1})
    if existing is None:
        doc = RevokedTokenDocument(
            id=await next_id(db, "revoked_tokens"),
            jti=jti,
            expires_at=expires_at,
        )
        try:
            await insert_doc(db, "revoked_tokens", doc)
        except DuplicateKeyError:
            pass


async def revoke_refresh_token(db: AsyncDatabase, raw_refresh_token: str) -> None:
    now = utc_now()
    record = clean_doc(
        await db["refresh_tokens"].find_one({"token_hash": hash_opaque_token(raw_refresh_token)})
    )
    if record is None:
        return
    await db["refresh_tokens"].update_many(
        {"family_id": record["family_id"], "revoked_at": None},
        {"$set": {"revoked_at": now}},
    )


async def revoke_all_user_sessions(db: AsyncDatabase, user: dict[str, Any]) -> None:
    now = utc_now()
    await db["users"].update_one(
        {"id": user["id"]},
        {"$inc": {"token_version": 1}, "$set": {"updated_at": now}},
    )
    await db["refresh_tokens"].update_many(
        {"user_id": user["id"], "revoked_at": None},
        {"$set": {"revoked_at": now}},
    )


async def request_password_reset(db: AsyncDatabase, email: str) -> None:
    normalized_email = email.strip().lower()
    user = clean_doc(await db["users"].find_one({"email": normalized_email}))
    if not user:
        return

    settings = get_settings()
    now = utc_now()
    await db["password_reset_tokens"].update_many(
        {"user_id": user["id"], "used_at": None},
        {"$set": {"used_at": now}},
    )
    raw_token = generate_opaque_token(32)
    doc = PasswordResetTokenDocument(
        id=await next_id(db, "password_reset_tokens"),
        user_id=user["id"],
        token_hash=hash_opaque_token(raw_token),
        expires_at=now + timedelta(minutes=settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES),
    )
    await insert_doc(db, "password_reset_tokens", doc)
    await send_password_reset_email_async(user["email"], user["full_name"], raw_token)


async def reset_password_with_token(db: AsyncDatabase, raw_token: str, new_password: str) -> None:
    now = utc_now()
    record = clean_doc(
        await db["password_reset_tokens"].find_one({"token_hash": hash_opaque_token(raw_token)})
    )
    if record is None or record.get("used_at") is not None or _as_utc(record["expires_at"]) <= now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )

    user = clean_doc(await db["users"].find_one({"id": record["user_id"]}))
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )

    if verify_password(new_password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from your current password.",
        )

    await db["users"].update_one(
        {"id": user["id"]},
        {"$set": {"hashed_password": hash_password(new_password), "updated_at": now}},
    )
    await db["password_reset_tokens"].update_one({"id": record["id"]}, {"$set": {"used_at": now}})
    await revoke_all_user_sessions(db, user)
    await send_security_notification_email_async(
        user["email"], user["full_name"], "Password reset completed"
    )


async def change_user_password(
    db: AsyncDatabase, user: dict[str, Any], current_password: str, new_password: str
) -> None:
    if not verify_password(current_password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    if verify_password(new_password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from your current password.",
        )

    now = utc_now()
    await db["users"].update_one(
        {"id": user["id"]},
        {"$set": {"hashed_password": hash_password(new_password), "updated_at": now}},
    )
    await revoke_all_user_sessions(db, user)
    await send_security_notification_email_async(
        user["email"], user["full_name"], "Password changed"
    )


async def verify_user_email(db: AsyncDatabase, raw_token: str) -> dict[str, Any]:
    now = utc_now()
    record = clean_doc(
        await db["email_verification_tokens"].find_one({"token_hash": hash_opaque_token(raw_token)})
    )
    if record is None or record.get("used_at") is not None or _as_utc(record["expires_at"]) <= now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification token.",
        )

    user = clean_doc(await db["users"].find_one({"id": record["user_id"]}))
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification token.",
        )

    await db["users"].update_one(
        {"id": user["id"]},
        {"$set": {"email_verified": True, "email_verified_at": now, "updated_at": now}},
    )
    await db["email_verification_tokens"].update_one({"id": record["id"]}, {"$set": {"used_at": now}})
    return clean_doc(await db["users"].find_one({"id": user["id"]})) or user


async def resend_verification_email(
    db: AsyncDatabase, email: Optional[str], current_user: Optional[dict[str, Any]] = None
) -> None:
    user = current_user
    if user is None and email:
        user = clean_doc(await db["users"].find_one({"email": email.strip().lower()}))
    if user is None or user.get("email_verified", False):
        return

    raw_token = await _issue_email_verification(db, user)
    await send_verification_email_async(user["email"], user["full_name"], raw_token)
