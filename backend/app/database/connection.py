import asyncio
from collections.abc import AsyncGenerator
import logging
from typing import Optional

from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import get_settings

logger = logging.getLogger("briefready.database")

# Store AsyncMongoClient per running event loop id to avoid cross-loop errors in TestClient/workers.
_LOOP_CLIENTS: dict[int, tuple[AsyncMongoClient, str]] = {}


def _current_loop_key() -> int:
    try:
        return id(asyncio.get_running_loop())
    except RuntimeError:
        return 0


def get_mongo_client() -> AsyncMongoClient:
    settings = get_settings()
    uri = settings.mongo_uri
    if not uri:
        raise RuntimeError("MONGODB_URL is not configured.")

    loop_key = _current_loop_key()
    cached = _LOOP_CLIENTS.get(loop_key)
    if cached is not None:
        client, cached_uri = cached
        if cached_uri == uri:
            return client
        # URI changed (e.g., settings override in tests); replace cleanly.
        _LOOP_CLIENTS.pop(loop_key, None)

    client = AsyncMongoClient(
        uri,
        tz_aware=True,
        connectTimeoutMS=settings.MONGODB_CONNECT_TIMEOUT_MS,
        serverSelectionTimeoutMS=settings.MONGODB_SERVER_SELECTION_TIMEOUT_MS,
        maxPoolSize=50,
        minPoolSize=1,
    )
    _LOOP_CLIENTS[loop_key] = (client, uri)
    return client


def get_mongo_db(db_name: Optional[str] = None) -> AsyncDatabase:
    settings = get_settings()
    client = get_mongo_client()
    return client[db_name or settings.MONGODB_DB_NAME]


async def connect_to_mongo() -> AsyncDatabase:
    settings = get_settings()
    db = get_mongo_db(settings.MONGODB_DB_NAME)
    await db.command("ping")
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
    loop_key = _current_loop_key()
    cached = _LOOP_CLIENTS.pop(loop_key, None)
    if cached is not None:
        client, _ = cached
        await client.close()
        logger.info("Closed MongoDB client connection.")


async def get_db() -> AsyncGenerator[AsyncDatabase, None]:
    yield get_mongo_db()
