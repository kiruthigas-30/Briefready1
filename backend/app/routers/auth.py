from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import Body, APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials
import jwt
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import Settings, get_settings
from app.core.permissions import is_client_role, is_freelancer_role
from app.core.dependencies import (
    bearer_scheme,
    enforce_rate_limit,
    extract_token,
    get_current_user,
)
from app.core.security import decode_access_token, hash_opaque_token
from app.database.connection import get_db
from app.database.models import clean_doc
from app.schemas.auth import (
    AuthTokenResponse,
    ForgotPasswordRequest,
    GenericAuthResponse,
    LoginRequest,
    LogoutResponse,
    MeResponse,
    RefreshTokenRequest,
    RegisterRequest,
    RegisterResponse,
    ResendVerificationRequest,
    ResetPasswordRequest,
    VerifyEmailRequest,
)
from app.schemas.user import UserResponse
from app.services.auth_service import (
    authenticate_user,
    refresh_user_session,
    register_user,
    request_password_reset,
    resend_verification_email,
    reset_password_with_token,
    revoke_refresh_token,
    revoke_token,
    verify_user_email,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _set_auth_cookies(
    response: Response,
    current_settings: Settings,
    access_token: str,
    access_exp: datetime,
    raw_refresh: str,
    refresh_exp: datetime,
    *,
    remember: bool,
) -> None:
    access_kwargs: dict[str, object] = {
        "key": current_settings.COOKIE_NAME,
        "value": access_token,
        "httponly": True,
        "samesite": current_settings.COOKIE_SAMESITE,
        "secure": current_settings.cookie_secure,
        "path": "/",
    }
    if current_settings.cookie_domain:
        access_kwargs["domain"] = current_settings.cookie_domain
    if remember:
        access_kwargs["expires"] = access_exp
    response.set_cookie(**access_kwargs)

    refresh_kwargs: dict[str, object] = {
        "key": current_settings.REFRESH_COOKIE_NAME,
        "value": raw_refresh,
        "httponly": True,
        "samesite": current_settings.COOKIE_SAMESITE,
        "secure": current_settings.cookie_secure,
        "path": "/api/auth",
    }
    if current_settings.cookie_domain:
        refresh_kwargs["domain"] = current_settings.cookie_domain
    if remember:
        refresh_kwargs["expires"] = refresh_exp
    response.set_cookie(**refresh_kwargs)


def clear_auth_cookies(response: Response, current_settings: Settings) -> None:
    for key, path in (
        (current_settings.COOKIE_NAME, "/"),
        (current_settings.REFRESH_COOKIE_NAME, "/api/auth"),
    ):
        delete_kwargs: dict[str, object] = {
            "key": key,
            "httponly": True,
            "samesite": current_settings.COOKIE_SAMESITE,
            "secure": current_settings.cookie_secure,
            "path": path,
        }
        if current_settings.cookie_domain:
            delete_kwargs["domain"] = current_settings.cookie_domain
        response.delete_cookie(**delete_kwargs)


_clear_auth_cookies = clear_auth_cookies


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_rate_limit("auth_register", setting_attr="AUTH_RATE_LIMIT_PER_MINUTE"))],
    summary="Register a new user account",
    responses={409: {"description": "Account email already registered"}, 429: {"description": "Rate limit exceeded"}},
)
async def register(payload: RegisterRequest, db: AsyncDatabase = Depends(get_db)):
    user = await register_user(db, payload)
    return RegisterResponse(
        user=UserResponse.model_validate(user),
        message="Account created successfully.",
    )


@router.post(
    "/login",
    response_model=AuthTokenResponse,
    dependencies=[Depends(enforce_rate_limit("auth_login", setting_attr="AUTH_RATE_LIMIT_PER_MINUTE"))],
    summary="Authenticate user and issue JWT + rotating HttpOnly refresh cookie",
    responses={401: {"description": "Invalid credentials"}, 403: {"description": "Email verification required"}},
)
async def login(payload: LoginRequest, response: Response, db: AsyncDatabase = Depends(get_db)):
    current_settings = get_settings()
    user, access_token, access_exp, raw_refresh, refresh_exp, expires_in = await authenticate_user(db, payload)
    user_role = str(user.get("role", ""))
    if payload.expected_role == "Freelancer" and not is_freelancer_role(user_role):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is registered as a Client. Please sign in on the Client login page.",
        )
    if payload.expected_role == "Client" and not is_client_role(user_role):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is registered as a Freelancer. Please sign in on the Freelancer login page.",
        )
    _set_auth_cookies(
        response,
        current_settings,
        access_token,
        access_exp,
        raw_refresh,
        refresh_exp,
        remember=payload.remember,
    )
    return AuthTokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


@router.post(
    "/refresh",
    response_model=AuthTokenResponse,
    dependencies=[Depends(enforce_rate_limit("auth_refresh", setting_attr="AUTH_RATE_LIMIT_PER_MINUTE"))],
    summary="Rotate refresh token and issue a fresh short-lived access token",
    responses={401: {"description": "Missing, expired, invalid, or reused refresh token"}},
)
async def refresh_session(
    request: Request,
    response: Response,
    payload: Optional[RefreshTokenRequest] = Body(default=None),
    db: AsyncDatabase = Depends(get_db),
):
    current_settings = get_settings()
    raw_refresh = (
        (payload.refresh_token if payload and payload.refresh_token else None)
        or request.cookies.get(current_settings.REFRESH_COOKIE_NAME)
    )
    if not raw_refresh:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token missing.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user, access_token, access_exp, new_refresh, refresh_exp, expires_in = await refresh_user_session(
        db, raw_refresh
    )
    _set_auth_cookies(
        response,
        current_settings,
        access_token,
        access_exp,
        new_refresh,
        refresh_exp,
        remember=True,
    )
    return AuthTokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


@router.post("/logout", response_model=LogoutResponse, summary="Revoke access & refresh tokens and clear cookies")
async def logout(
    request: Request,
    response: Response,
    payload: Optional[RefreshTokenRequest] = Body(default=None),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncDatabase = Depends(get_db),
):
    current_settings = get_settings()
    token = extract_token(request, credentials)
    if token:
        await revoke_token(db, token)
    raw_refresh = (
        (payload.refresh_token if payload and payload.refresh_token else None)
        or request.cookies.get(current_settings.REFRESH_COOKIE_NAME)
    )
    if raw_refresh:
        await revoke_refresh_token(db, raw_refresh)
    _clear_auth_cookies(response, current_settings)
    return LogoutResponse(ok=True, message="Signed out successfully.")


@router.post(
    "/forgot-password",
    response_model=GenericAuthResponse,
    dependencies=[Depends(enforce_rate_limit("auth_forgot_password", setting_attr="AUTH_RATE_LIMIT_PER_MINUTE"))],
    summary="Request a single-use password reset email",
)
async def forgot_password(payload: ForgotPasswordRequest, db: AsyncDatabase = Depends(get_db)):
    await request_password_reset(db, payload.email)
    return GenericAuthResponse(
        ok=True,
        message="If an account with that email exists, password reset instructions have been sent.",
    )


@router.post(
    "/reset-password",
    response_model=GenericAuthResponse,
    dependencies=[Depends(enforce_rate_limit("auth_reset_password", setting_attr="AUTH_RATE_LIMIT_PER_MINUTE"))],
    summary="Reset password with a valid single-use reset token",
    responses={400: {"description": "Invalid, expired, or already-used token"}},
)
async def reset_password(payload: ResetPasswordRequest, response: Response, db: AsyncDatabase = Depends(get_db)):
    current_settings = get_settings()
    await reset_password_with_token(db, payload.token, payload.new_password)
    _clear_auth_cookies(response, current_settings)
    return GenericAuthResponse(ok=True, message="Password has been reset successfully.")


@router.post(
    "/verify-email",
    response_model=GenericAuthResponse,
    dependencies=[Depends(enforce_rate_limit("auth_verify_email", setting_attr="AUTH_RATE_LIMIT_PER_MINUTE"))],
    summary="Verify account email address with single-use verification token",
    responses={400: {"description": "Invalid, expired, or already-used verification token"}},
)
async def verify_email(payload: VerifyEmailRequest, db: AsyncDatabase = Depends(get_db)):
    await verify_user_email(db, payload.token)
    return GenericAuthResponse(ok=True, message="Email address verified successfully.")


@router.post(
    "/resend-verification",
    response_model=GenericAuthResponse,
    dependencies=[Depends(enforce_rate_limit("auth_resend_verification", setting_attr="AUTH_RATE_LIMIT_PER_MINUTE"))],
    summary="Resend email verification instructions",
)
async def resend_verification(
    request: Request,
    payload: Optional[ResendVerificationRequest] = Body(default=None),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncDatabase = Depends(get_db),
):
    current_user: Optional[dict[str, Any]] = None
    token = extract_token(request, credentials)
    if token:
        try:
            decoded = decode_access_token(token)
            sub = decoded.get("sub")
            jti = decoded.get("jti")
            tv = decoded.get("tv")
            if sub and jti:
                revoked = await db["revoked_tokens"].find_one({"jti": jti}, {"_id": 1})
                if revoked is None:
                    candidate = clean_doc(await db["users"].find_one({"id": int(sub)}))
                    if candidate and (
                        tv is None or int(tv) == int(candidate.get("token_version") or 1)
                    ):
                        current_user = candidate
        except (jwt.InvalidTokenError, TypeError, ValueError):
            current_user = None

    await resend_verification_email(db, payload.email if payload else None, current_user=current_user)
    return GenericAuthResponse(
        ok=True,
        message="If the account exists and requires verification, a verification email has been sent.",
    )


@router.get("/me", response_model=MeResponse, summary="Get authenticated user session")
async def me(current_user: dict[str, Any] = Depends(get_current_user)):
    return MeResponse(
        authenticated=True,
        user=UserResponse.model_validate(current_user),
    )


async def _has_valid_refresh_cookie(db: AsyncDatabase, request: Request) -> bool:
    raw_refresh = request.cookies.get(get_settings().REFRESH_COOKIE_NAME)
    if not raw_refresh:
        return False
    record = await db["refresh_tokens"].find_one({"token_hash": hash_opaque_token(raw_refresh)})
    if not record or record.get("revoked_at") is not None:
        return False
    expires_at = record.get("expires_at")
    if not isinstance(expires_at, datetime):
        return False
    exp_utc = expires_at.replace(tzinfo=timezone.utc) if expires_at.tzinfo is None else expires_at.astimezone(timezone.utc)
    if exp_utc <= datetime.now(timezone.utc):
        return False
    user = await db["users"].find_one({"id": record["user_id"]}, {"_id": 1})
    return user is not None


@router.get("/session", response_model=MeResponse, summary="Non-failing authentication status check")
async def session_status(
    request: Request,
    response: Response,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncDatabase = Depends(get_db),
):
    token = extract_token(request, credentials)
    if not token:
        if await _has_valid_refresh_cookie(db, request):
            response.headers["X-BriefReady-Can-Refresh"] = "true"
        return MeResponse(authenticated=False, user=None)

    try:
        payload = decode_access_token(token)
        sub = payload.get("sub")
        jti = payload.get("jti")
        if not sub or not jti:
            if await _has_valid_refresh_cookie(db, request):
                response.headers["X-BriefReady-Can-Refresh"] = "true"
            return MeResponse(authenticated=False, user=None)
        if await db["revoked_tokens"].find_one({"jti": jti}, {"_id": 1}) is not None:
            return MeResponse(authenticated=False, user=None)
        user = clean_doc(await db["users"].find_one({"id": int(sub)}))
        if not user:
            return MeResponse(authenticated=False, user=None)
        tv = payload.get("tv")
        if tv is not None and int(tv) != int(user.get("token_version") or 1):
            return MeResponse(authenticated=False, user=None)
        return MeResponse(authenticated=True, user=UserResponse.model_validate(user))
    except (jwt.InvalidTokenError, TypeError, ValueError):
        if await _has_valid_refresh_cookie(db, request):
            response.headers["X-BriefReady-Can-Refresh"] = "true"
        return MeResponse(authenticated=False, user=None)
