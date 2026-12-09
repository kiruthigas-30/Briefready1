import asyncio
from contextlib import asynccontextmanager
import contextvars
import json
import logging
import os
import re
import uuid
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError

from app.core.config import Settings, get_settings
from app.database.connection import close_mongo_client, connect_to_mongo, get_mongo_db, ping_mongo
from app.database.models import ensure_collections_and_indexes
from app.routers import (
    ambiguities,
    analysis,
    auth,
    briefs,
    clarification,
    conflicts,
    conversations,
    files,
    jobs,
    organizations,
    projects,
    requirements,
    users,
    workspace,
)
from app.services.email_service import log_startup_email_status
from app.services.file_service import cleanup_orphaned_files

_REQUEST_ID_CTX: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")
_DEV_ORIGIN_PATTERN = re.compile(
    r"^https?://(localhost|127\.0\.0\.1|\[::1\]|10\.\d+\.\d+\.\d+|"
    r"192\.168\.\d+\.\d+|172\.(1[6-9]|2\d|3[0-1])\.\d+\.\d+)(:\d+)?$"
)


class _CorrelationIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = _REQUEST_ID_CTX.get("-")
        return True


class _JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "request_id": getattr(record, "request_id", "-"),
            "message": record.getMessage(),
        }
        return json.dumps(payload, ensure_ascii=True)


def _configure_logging() -> None:
    settings_init = get_settings()
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, settings_init.LOG_LEVEL.upper(), logging.INFO))
    if not root_logger.handlers:
        handler = logging.StreamHandler()
        root_logger.addHandler(handler)
    for handler in root_logger.handlers:
        handler.addFilter(_CorrelationIdFilter())
        if settings_init.LOG_FORMAT == "json":
            handler.setFormatter(_JsonLogFormatter())
        else:
            handler.setFormatter(
                logging.Formatter("%(asctime)s %(levelname)s [%(name)s] [req=%(request_id)s] %(message)s")
            )


_configure_logging()
logger = logging.getLogger("briefready")


async def _periodic_cleanup_loop(interval_minutes: int) -> None:
    while True:
        await asyncio.sleep(interval_minutes * 60)
        try:
            db = get_mongo_db()
            summary = await cleanup_orphaned_files(db)
            logger.info("Scheduled cleanup finished: %s", summary)
        except Exception as exc:
            logger.warning("Scheduled cleanup failed: %s", type(exc).__name__)


@asynccontextmanager
async def lifespan(app_instance: FastAPI):
    settings = get_settings()
    settings.validate_runtime_settings()
    log_startup_email_status(settings)
    await asyncio.to_thread(settings.upload_path.mkdir, parents=True, exist_ok=True)
    app_instance.state.mongo_schema_ready = False
    try:
        db = await connect_to_mongo()
        await ensure_collections_and_indexes(db)
        app_instance.state.mongo_schema_ready = True
    except Exception as exc:
        logger.error(
            "Startup MongoDB initialization failed (%s); /health/ready will report unavailable until connected.",
            type(exc).__name__,
        )
    cleanup_task = None
    if (
        settings.CLEANUP_INTERVAL_MINUTES > 0
        and not os.getenv("VERCEL")
        and settings.ENVIRONMENT.strip().lower() != "test"
    ):
        cleanup_task = asyncio.create_task(_periodic_cleanup_loop(settings.CLEANUP_INTERVAL_MINUTES))
    logger.info("BriefReady API starting (environment=%s)", settings.ENVIRONMENT)
    try:
        yield
    finally:
        if cleanup_task is not None:
            cleanup_task.cancel()
            try:
                await cleanup_task
            except asyncio.CancelledError:
                pass
        await close_mongo_client()


def _origin_from_headers(headers: dict[bytes, bytes]) -> str | None:
    raw_origin = headers.get(b"origin")
    if raw_origin:
        return raw_origin.decode("latin-1").strip().rstrip("/")
    raw_referer = headers.get(b"referer")
    if raw_referer:
        parsed = urlparse(raw_referer.decode("latin-1").strip())
        if parsed.scheme and parsed.netloc:
            return f"{parsed.scheme}://{parsed.netloc}"
    return None


def _is_allowed_origin(
    origin: str,
    settings: Settings,
    headers_dict: dict[bytes, bytes] | None = None,
) -> bool:
    if origin in settings.cors_origin_list:
        return True
    if not settings.is_production and _DEV_ORIGIN_PATTERN.match(origin):
        return True
    if headers_dict:
        fwd_host = headers_dict.get(b"x-forwarded-host", b"").decode("latin-1").split(",")[0].strip()
        host_hdr = fwd_host or headers_dict.get(b"host", b"").decode("latin-1").strip()
        if host_hdr:
            parsed_origin = urlparse(origin)
            if parsed_origin.netloc.lower() == host_hdr.lower():
                return True
    return False


class SecurityHeadersMiddleware:
    """Pure ASGI middleware providing correlation IDs, CSRF origin checks, and security headers."""

    def __init__(self, app, is_production: bool) -> None:
        self.app = app
        self.is_production = is_production

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers_dict = {k.lower(): v for k, v in scope.get("headers", [])}
        raw_req_id = headers_dict.get(b"x-request-id", b"").decode("latin-1").strip()
        if raw_req_id and re.match(r"^[A-Za-z0-9\-_]{1,64}$", raw_req_id):
            request_id = raw_req_id
        else:
            request_id = uuid.uuid4().hex
        token = _REQUEST_ID_CTX.set(request_id)

        path = scope.get("path", "")
        method = scope.get("method", "GET").upper()
        settings = get_settings()

        try:
            # CSRF Origin guard for cookie-authenticated state-changing requests without Bearer token
            if (
                settings.CSRF_PROTECTION_ENABLED
                and method in {"POST", "PUT", "PATCH", "DELETE"}
                and b"authorization" not in headers_dict
            ):
                cookie_hdr = headers_dict.get(b"cookie", b"").decode("latin-1")
                uses_auth_cookie = (
                    f"{settings.COOKIE_NAME}=" in cookie_hdr
                    or f"{settings.REFRESH_COOKIE_NAME}=" in cookie_hdr
                )
                if uses_auth_cookie:
                    sec_fetch_site = headers_dict.get(b"sec-fetch-site", b"").decode("latin-1").strip().lower()
                    req_origin = _origin_from_headers(headers_dict)
                    missing_origin_cross_site = (
                        settings.COOKIE_SAMESITE == "none"
                        and req_origin is None
                        and sec_fetch_site not in {"same-origin", "same-site"}
                    )
                    if (
                        sec_fetch_site == "cross-site"
                        or missing_origin_cross_site
                        or (req_origin and not _is_allowed_origin(req_origin, settings, headers_dict))
                    ):
                        resp = JSONResponse(
                            status_code=403,
                            content={
                                "detail": "Cross-site request origin not allowed.",
                                "error": "Cross-site request origin not allowed.",
                            },
                            headers={"X-Request-ID": request_id},
                        )
                        await resp(scope, receive, send)
                        return

            async def send_with_headers(message):
                if message["type"] == "http.response.start":
                    headers = list(message.get("headers", []))
                    existing_keys = {k.lower() for k, _ in headers}

                    def set_default(name: bytes, value: bytes) -> None:
                        if name.lower() not in existing_keys:
                            headers.append((name, value))
                            existing_keys.add(name.lower())

                    set_default(b"x-request-id", request_id.encode("latin-1"))
                    set_default(b"x-content-type-options", b"nosniff")
                    set_default(b"x-frame-options", b"DENY")
                    set_default(b"referrer-policy", b"strict-origin-when-cross-origin")
                    set_default(b"permissions-policy", b"camera=(), microphone=(), geolocation=()")
                    if path.startswith("/api/auth"):
                        set_default(b"cache-control", b"no-store")
                    if self.is_production:
                        set_default(b"strict-transport-security", b"max-age=31536000; includeSubDomains")

                    message = {**message, "headers": headers}
                await send(message)

            await self.app(scope, receive, send_with_headers)
        finally:
            _REQUEST_ID_CTX.reset(token)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        description="AI-Powered Requirement Intelligence Platform API",
        version="1.0.0",
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url="/redoc" if settings.docs_enabled else None,
        openapi_url="/openapi.json" if settings.docs_enabled else None,
        lifespan=lifespan,
    )

    dev_origin_regex = (
        r"^https?://(localhost|127\.0\.0\.1|\[::1\]|10\.\d+\.\d+\.\d+|"
        r"192\.168\.\d+\.\d+|172\.(1[6-9]|2\d|3[0-1])\.\d+\.\d+)(:\d+)?$"
        if not settings.is_production
        else None
    )

    app.add_middleware(SecurityHeadersMiddleware, is_production=settings.is_production)
    # Add CORSMiddleware last so it wraps outermost and applies CORS headers on 4xx/5xx responses too.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_origin_regex=dev_origin_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Content-Disposition", "X-Request-ID", "X-BriefReady-Can-Refresh"],
    )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_request: Request, exc: RequestValidationError):
        first_msg = "Validation error."
        field_errors: dict[str, list[str]] = {}
        for err in exc.errors():
            loc = [str(part) for part in err.get("loc", []) if part != "body"]
            field = loc[-1] if loc else "non_field"
            msg = str(err.get("msg", "Invalid value.")).replace("Value error, ", "")
            field_errors.setdefault(field, []).append(msg)
            if first_msg == "Validation error.":
                first_msg = msg
        return JSONResponse(
            status_code=422,
            content={"detail": first_msg, "error": first_msg, "fieldErrors": field_errors},
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_request: Request, exc: HTTPException):
        detail = exc.detail if isinstance(exc.detail, str) else "Request failed."
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": detail, "error": detail},
            headers=exc.headers,
        )

    @app.exception_handler(OverflowError)
    async def overflow_exception_handler(_request: Request, _exc: OverflowError) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={"detail": "Requested resource not found.", "error": "Requested resource not found."},
        )

    @app.exception_handler(PyMongoError)
    async def pymongo_exception_handler(_request: Request, exc: PyMongoError) -> JSONResponse:
        logger.error("MongoDB operation failed: %s", type(exc).__name__)
        return JSONResponse(
            status_code=503,
            content={
                "detail": "Database service temporarily unavailable.",
                "error": "Database service temporarily unavailable.",
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception: %s", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error.", "error": "Internal server error."},
        )

    @app.get("/health", tags=["System"])
    @app.get("/api/health", tags=["System"])
    def health() -> dict[str, str]:
        return {"status": "ok", "service": settings.APP_NAME}

    @app.get("/health/ready", tags=["System"])
    @app.get("/api/health/ready", tags=["System"])
    async def readiness():
        try:
            ok = await ping_mongo()
            if not ok:
                raise RuntimeError("MongoDB ping returned false")
            if not getattr(app.state, "mongo_schema_ready", False):
                await ensure_collections_and_indexes(get_mongo_db())
                app.state.mongo_schema_ready = True
            await asyncio.to_thread(settings.upload_path.mkdir, parents=True, exist_ok=True)
        except Exception as exc:
            logger.error("Readiness check failed: %s", type(exc).__name__)
            return JSONResponse(
                status_code=503,
                content={"status": "unavailable", "service": settings.APP_NAME},
            )
        return {"status": "ok", "service": settings.APP_NAME, "database": "ok"}

    api_prefix = "/api"
    app.include_router(auth.router, prefix=api_prefix)
    app.include_router(users.router, prefix=api_prefix)
    app.include_router(projects.router, prefix=api_prefix)
    app.include_router(conversations.router, prefix=api_prefix)
    app.include_router(analysis.router, prefix=api_prefix)
    app.include_router(requirements.router, prefix=api_prefix)
    app.include_router(ambiguities.router, prefix=api_prefix)
    app.include_router(conflicts.router, prefix=api_prefix)
    app.include_router(clarification.router, prefix=api_prefix)
    app.include_router(briefs.router, prefix=api_prefix)
    app.include_router(files.router, prefix=api_prefix)
    app.include_router(jobs.router, prefix=api_prefix)
    app.include_router(organizations.router, prefix=api_prefix)
    app.include_router(workspace.router, prefix=api_prefix)

    return app


app = create_app()
