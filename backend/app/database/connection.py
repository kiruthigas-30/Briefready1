import asyncio
from collections.abc import AsyncGenerator
import logging
import os
from typing import Any, Optional
from urllib.parse import urlparse
import weakref

import certifi
from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import get_settings

logger = logging.getLogger("briefready.database")

# Key clients weakly by the live AbstractEventLoop object itself so CPython memory address reuse
# across serverless invocations can never hand back a client bound to a closed/previous loop.
_LOOP_CLIENTS: weakref.WeakKeyDictionary[
    asyncio.AbstractEventLoop, tuple[AsyncMongoClient, str]
] = weakref.WeakKeyDictionary()
_NO_LOOP_CLIENT: tuple[AsyncMongoClient, str] | None = None


def _build_mongo_client(uri: str) -> AsyncMongoClient:
    settings = get_settings()
    lower_uri = uri.lower()
    uses_tls = (
        lower_uri.startswith("mongodb+srv://")
        or "tls=true" in lower_uri
        or "ssl=true" in lower_uri
    )
    is_serverless = bool(os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME"))
    client_kwargs: dict[str, Any] = {
        "tz_aware": True,
        "connectTimeoutMS": settings.MONGODB_CONNECT_TIMEOUT_MS,
        "serverSelectionTimeoutMS": settings.MONGODB_SERVER_SELECTION_TIMEOUT_MS,
        "maxPoolSize": 20 if is_serverless else 50,
        "minPoolSize": 0 if is_serverless else 1,
    }
    if uses_tls:
        client_kwargs["tlsCAFile"] = certifi.where()
    return AsyncMongoClient(uri, **client_kwargs)


def _prune_closed_loops() -> None:
    for loop_obj in list(_LOOP_CLIENTS.keys()):
        if loop_obj.is_closed():
            _LOOP_CLIENTS.pop(loop_obj, None)


def get_mongo_client() -> AsyncMongoClient:
    global _NO_LOOP_CLIENT
    settings = get_settings()
    uri = settings.mongo_uri
    if not uri:
        raise RuntimeError("MONGODB_URL is not configured.")

    try:
        running_loop = asyncio.get_running_loop()
    except RuntimeError:
        running_loop = None

    if running_loop is None or running_loop.is_closed():
        if _NO_LOOP_CLIENT is not None:
            client, cached_uri = _NO_LOOP_CLIENT
            if cached_uri == uri:
                return client
        client = _build_mongo_client(uri)
        _NO_LOOP_CLIENT = (client, uri)
        return client

    _prune_closed_loops()
    cached = _LOOP_CLIENTS.get(running_loop)
    if cached is not None:
        client, cached_uri = cached
        bound_loop = getattr(client, "_loop", None)
        if (
            cached_uri == uri
            and (bound_loop is None or bound_loop is running_loop)
            and not running_loop.is_closed()
        ):
            return client
        _LOOP_CLIENTS.pop(running_loop, None)

    client = _build_mongo_client(uri)
    _LOOP_CLIENTS[running_loop] = (client, uri)
    return client


def get_mongo_db(db_name: Optional[str] = None) -> AsyncDatabase:
    settings = get_settings()
    client = get_mongo_client()
    return client[db_name or settings.MONGODB_DB_NAME]


async def connect_to_mongo() -> AsyncDatabase:
    settings = get_settings()
    db = get_mongo_db(settings.MONGODB_DB_NAME)
    try:
        await db.command("ping")
    except Exception as exc:
        host = urlparse(settings.mongo_uri).hostname or "<unknown-host>"
        logger.error(
            "Failed to connect to MongoDB host=%s (%s). Verify TLS/SSL, cluster status, and Atlas IP allowlist.",
            host,
            type(exc).__name__,
        )
        raise
    logger.info("Connected to MongoDB database=%s", settings.MONGODB_DB_NAME)
    return db


async def ping_mongo() -> bool:
    try:
        db = get_mongo_db()
        result = await db.command("ping")
        return bool(result.get("ok"))
    except Exception as exc:
        logger.error("MongoDB ping failed: %s", type(exc).__name__)
        return False


async def close_mongo_client() -> None:
    try:
        running_loop = asyncio.get_running_loop()
    except RuntimeError:
        running_loop = None

    if running_loop is not None:
        cached = _LOOP_CLIENTS.pop(running_loop, None)
        if cached is not None:
            client, _ = cached
            try:
                await client.close()
                logger.info("Closed MongoDB client connection.")
            except Exception as exc:
                logger.warning("Failed to close MongoDB client cleanly: %s", type(exc).__name__)


async def get_db() -> AsyncGenerator[AsyncDatabase, None]:
    yield get_mongo_db()
