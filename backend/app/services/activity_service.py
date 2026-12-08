import logging
from typing import Any, Optional

from pymongo.asynchronous.database import AsyncDatabase

from app.database.models import ActivityLogDocument, insert_doc, next_id, utc_now

logger = logging.getLogger("briefready.activity")


async def record_activity(
    db: AsyncDatabase,
    *,
    user_id: int,
    action: str,
    entity_type: str,
    summary: str,
    project_id: Optional[int] = None,
    organization_id: Optional[int] = None,
    entity_id: Optional[int | str] = None,
    metadata: Optional[dict[str, Any]] = None,
) -> None:
    """Persist an audit/activity event without failing primary workflows on logging errors."""
    try:
        doc = ActivityLogDocument(
            id=await next_id(db, "activity_logs"),
            user_id=user_id,
            project_id=project_id,
            organization_id=organization_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            summary=summary[:300],
            metadata=metadata or {},
            created_at=utc_now(),
        )
        await insert_doc(db, "activity_logs", doc)
    except Exception as exc:
        logger.warning("Failed to persist activity log (%s): %s", action, type(exc).__name__)
