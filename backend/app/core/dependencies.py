from collections import defaultdict, deque
import logging
import threading
import time
from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import Settings, get_settings
from app.core.security import decode_access_token
from app.database.connection import get_db
from app.database.models import clean_doc

logger = logging.getLogger("briefready.security")
bearer_scheme = HTTPBearer(auto_error=False)

# Thread-safe sliding-window rate limiter per route bucket & client key.
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)
_RATE_LOCK = threading.Lock()
_MAX_IN_MEMORY_BUCKETS = 2000
_REDIS_CLIENTS: dict[str, object] = {}


def reset_rate_limits() -> None:
    """Clears rate-limit buckets (used in test isolation)."""
    with _RATE_LOCK:
        _RATE_BUCKETS.clear()


def _get_client_identifier(request: Request, settings: Settings) -> str:
    if settings.TRUST_PROXY_HEADERS:
        forwarded_for = request.headers.get("x-forwarded-for", "")
        first_hop = forwarded_for.split(",")[0].strip() if forwarded_for else ""
        if first_hop:
            return first_hop[:64]
    return request.client.host if request.client else "unknown"


def _prune_stale_buckets(now: float) -> None:
    if len(_RATE_BUCKETS) <= _MAX_IN_MEMORY_BUCKETS:
        return
    stale_keys = [
        bucket_key
        for bucket_key, timestamps in _RATE_BUCKETS.items()
        if not timestamps or now - timestamps[-1] > 60.0
    ]
    for bucket_key in stale_keys:
        _RATE_BUCKETS.pop(bucket_key, None)


def _check_redis_rate_limit(redis_url: str, key: str, limit_per_minute: int) -> Optional[tuple[bool, int]]:
    """Checks an optional Redis fixed-minute counter; returns None if Redis is unavailable."""
    try:
        import redis  # type: ignore[import-not-found]
    except ImportError:
        return None

    try:
        client = _REDIS_CLIENTS.get(redis_url)
        if client is None:
            client = redis.Redis.from_url(
                redis_url, socket_timeout=0.5, socket_connect_timeout=0.5
            )
            _REDIS_CLIENTS[redis_url] = client
        minute_slot = int(time.time() // 60)
        redis_key = f"briefready:rl:{key}:{minute_slot}"
        pipeline = client.pipeline()
        pipeline.incr(redis_key, 1)
        pipeline.expire(redis_key, 65)
        count, _ = pipeline.execute()
        retry_after = max(1, 60 - int(time.time() % 60))
        return int(count) <= limit_per_minute, retry_after
    except Exception as exc:
        logger.warning("Redis rate limiter unavailable (%s); falling back to memory limiter.", type(exc).__name__)
        return None


def enforce_rate_limit(bucket: str, limit_per_minute: Optional[int] = None, *, setting_attr: Optional[str] = None):
    def _checker(request: Request) -> None:
        settings = get_settings()
        if settings.ENVIRONMENT.strip().lower() == "test":
            return

        resolved_limit = (
            int(getattr(settings, setting_attr))
            if setting_attr and hasattr(settings, setting_attr)
            else int(limit_per_minute or 30)
        )
        if resolved_limit <= 0:
            return

        client_id = _get_client_identifier(request, settings)
        key = f"{bucket}:{client_id}"

        if settings.REDIS_URL.strip():
            redis_result = _check_redis_rate_limit(settings.REDIS_URL.strip(), key, resolved_limit)
            if redis_result is not None:
                allowed, retry_after = redis_result
                if not allowed:
                    raise HTTPException(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        detail="Too many requests. Please wait a moment and try again.",
                        headers={"Retry-After": str(retry_after)},
                    )
                return

        now = time.monotonic()
        with _RATE_LOCK:
            _prune_stale_buckets(now)
            window = _RATE_BUCKETS[key]
            while window and now - window[0] > 60.0:
                window.popleft()
            if len(window) >= resolved_limit:
                retry_after = max(1, int(60.0 - (now - window[0])) + 1)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please wait a moment and try again.",
                    headers={"Retry-After": str(retry_after)},
                )
            window.append(now)

    return _checker


def extract_token(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Optional[str]:
    if credentials and credentials.credentials:
        return credentials.credentials
    settings = get_settings()
    return request.cookies.get(settings.COOKIE_NAME)


async def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncDatabase = Depends(get_db),
) -> dict:
    token = extract_token(request, credentials)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_access_token(token)
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    sub = payload.get("sub")
    jti = payload.get("jti")
    if not sub or not jti:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )

    revoked = await db["revoked_tokens"].find_one({"jti": jti}, {"_id": 1})
    if revoked is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been signed out.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        user_id = int(sub)
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )

    user = clean_doc(await db["users"].find_one({"id": user_id}))
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user no longer exists.",
        )

    token_version = payload.get("tv")
    if token_version is not None and int(token_version) != int(user.get("token_version", 1)):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session invalidated. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


async def get_owned_project(project_id: int, current_user: dict, db: AsyncDatabase) -> dict:
    project = clean_doc(await db["projects"].find_one({"id": project_id}))
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    if project["user_id"] != current_user["id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    return project
