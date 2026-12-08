import asyncio
from datetime import datetime, timezone
import logging
from typing import Any, Optional

from pydantic import BaseModel, Field
from pymongo import ASCENDING, DESCENDING, IndexModel, ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import OperationFailure

logger = logging.getLogger("briefready.database")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


COLLECTION_NAMES: tuple[str, ...] = (
    "users",
    "revoked_tokens",
    "refresh_tokens",
    "password_reset_tokens",
    "email_verification_tokens",
    "organizations",
    "organization_members",
    "organization_invitations",
    "projects",
    "project_members",
    "conversations",
    "requirements",
    "ambiguities",
    "conflicts",
    "clarification_questions",
    "project_briefs",
    "brief_versions",
    "analysis_runs",
    "uploaded_files",
    "background_jobs",
    "activity_logs",
)


# ---------------------------------------------------------------------------
# MongoDB Document Validation Models (16 Collections)
# ---------------------------------------------------------------------------

class UserDocument(BaseModel):
    id: int
    full_name: str
    email: str
    hashed_password: str
    workspace_name: str = "Default Workspace"
    role: str = "Freelancer"
    email_verified: bool = False
    email_verified_at: Optional[datetime] = None
    token_version: int = 1
    accepted_terms_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class RevokedTokenDocument(BaseModel):
    id: int
    jti: str
    expires_at: datetime
    revoked_at: datetime = Field(default_factory=utc_now)


class RefreshTokenDocument(BaseModel):
    id: int
    user_id: int
    family_id: str
    token_hash: str
    expires_at: datetime
    revoked_at: Optional[datetime] = None
    replaced_by_id: Optional[int] = None
    created_at: datetime = Field(default_factory=utc_now)


class PasswordResetTokenDocument(BaseModel):
    id: int
    user_id: int
    token_hash: str
    expires_at: datetime
    used_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=utc_now)


class EmailVerificationTokenDocument(BaseModel):
    id: int
    user_id: int
    token_hash: str
    expires_at: datetime
    used_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=utc_now)


class OrganizationDocument(BaseModel):
    id: int
    name: str
    slug: str
    owner_user_id: int
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class OrganizationMemberDocument(BaseModel):
    id: int
    organization_id: int
    user_id: int
    role: str = "Development Team"
    status: str = "active"
    invited_by_user_id: Optional[int] = None
    joined_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class OrganizationInvitationDocument(BaseModel):
    id: int
    organization_id: int
    email: str
    role: str = "Development Team"
    token_hash: str
    status: str = "pending"
    invited_by_user_id: int
    expires_at: datetime
    accepted_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=utc_now)


class ProjectDocument(BaseModel):
    id: int
    user_id: int
    organization_id: Optional[int] = None
    project_name: str
    project_description: str = ""
    project_status: str = "draft"
    archived_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class ProjectMemberDocument(BaseModel):
    id: int
    project_id: int
    user_id: int
    role: str = "Development Team"
    status: str = "active"
    added_by_user_id: Optional[int] = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class ConversationDocument(BaseModel):
    id: int
    project_id: int
    original_content: str
    input_type: str = "text"
    source_filename: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)


class RequirementDocument(BaseModel):
    id: int
    project_id: int
    conversation_id: Optional[int] = None
    requirement_title: str
    requirement_description: str
    requirement_type: str = "functional"
    category: str = "Functional"
    priority: str = "medium"
    confidence_score: float = 0.75
    status: str = "confirmed"
    source_reference: Optional[str] = None
    original_statement: Optional[str] = None
    evidence_source: Optional[str] = None
    classification_reason: Optional[str] = None
    recommended_clarification_question: Optional[str] = None
    acceptance_criteria: list[str] = Field(default_factory=list)
    manually_edited: bool = False
    edited_by_user_id: Optional[int] = None
    change_history: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class AmbiguityDocument(BaseModel):
    id: int
    project_id: int
    requirement_id: Optional[int] = None
    ambiguous_statement: str
    explanation: str
    suggested_clarification: str = ""
    severity: str = "medium"
    resolution_status: str = "open"
    resolution_note: Optional[str] = None
    resolved_at: Optional[datetime] = None
    resolved_by_user_id: Optional[int] = None
    created_at: datetime = Field(default_factory=utc_now)


class ConflictDocument(BaseModel):
    id: int
    project_id: int
    requirement_id: Optional[int] = None
    conflicting_statement: str
    explanation: str
    severity: str = "high"
    resolution_status: str = "open"
    resolution_note: Optional[str] = None
    resolved_at: Optional[datetime] = None
    resolved_by_user_id: Optional[int] = None
    created_at: datetime = Field(default_factory=utc_now)


class ClarificationQuestionDocument(BaseModel):
    id: int
    project_id: int
    requirement_id: Optional[int] = None
    question: str
    reason: str = ""
    answer: Optional[str] = None
    status: str = "pending"
    answered_by_user_id: Optional[int] = None
    answered_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    history: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class ProjectBriefDocument(BaseModel):
    id: int
    project_id: int
    project_overview: str = ""
    executive_summary: str = ""
    problem_statement: str = ""
    project_objectives: list[str] = Field(default_factory=list)
    target_users: list[str] = Field(default_factory=list)
    scope: list[str] = Field(default_factory=list)
    out_of_scope: list[str] = Field(default_factory=list)
    functional_requirements: list[str] = Field(default_factory=list)
    non_functional_requirements: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)
    risks_and_recommendations: list[str] = Field(default_factory=list)
    acceptance_criteria: list[str] = Field(default_factory=list)
    implementation_considerations: list[str] = Field(default_factory=list)
    edited_sections: list[str] = Field(default_factory=list)
    section_sources: dict[str, str] = Field(default_factory=dict)
    approval_status: str = "draft"
    approved_at: Optional[datetime] = None
    approved_by_user_id: Optional[int] = None
    version: int = 1
    generated_by: str = "deterministic"
    generated_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class BriefVersionDocument(BaseModel):
    id: int
    project_id: int
    brief_id: int
    version_number: int
    change_note: str = "Brief snapshot"
    created_by_user_id: Optional[int] = None
    snapshot: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class AnalysisRunDocument(BaseModel):
    id: int
    project_id: int
    conversation_id: Optional[int] = None
    provider: str
    is_fallback: bool = False
    mode: str = "safe_merge"
    version_number: int = 1
    summary: str = ""
    quality_metrics: dict[str, Any] = Field(default_factory=dict)
    result_snapshot: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class UploadedFileDocument(BaseModel):
    id: int
    project_id: int
    user_id: Optional[int] = None
    conversation_id: Optional[int] = None
    original_filename: str
    stored_filename: str
    content_type: str = "application/octet-stream"
    size_bytes: int
    sha256_checksum: str
    created_at: datetime = Field(default_factory=utc_now)


class BackgroundJobDocument(BaseModel):
    id: str
    user_id: int
    project_id: Optional[int] = None
    job_type: str
    status: str = "queued"
    attempts: int = 0
    result_summary: Optional[dict[str, Any]] = None
    error_message: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class ActivityLogDocument(BaseModel):
    id: int
    user_id: int
    project_id: Optional[int] = None
    organization_id: Optional[int] = None
    action: str
    entity_type: str
    entity_id: Optional[int | str] = None
    summary: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


# ---------------------------------------------------------------------------
# MongoDB Server-Side JSON Schema Validators
# ---------------------------------------------------------------------------

COLLECTION_VALIDATORS: dict[str, dict[str, Any]] = {
    "users": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["id", "full_name", "email", "hashed_password", "role", "email_verified", "token_version"],
            "properties": {
                "id": {"bsonType": ["int", "long"]},
                "full_name": {"bsonType": "string"},
                "email": {"bsonType": "string"},
                "hashed_password": {"bsonType": "string"},
                "role": {"bsonType": "string"},
                "email_verified": {"bsonType": "bool"},
                "token_version": {"bsonType": ["int", "long"]},
            },
        }
    },
    "projects": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["id", "user_id", "project_name", "project_status"],
            "properties": {
                "id": {"bsonType": ["int", "long"]},
                "user_id": {"bsonType": ["int", "long"]},
                "project_name": {"bsonType": "string"},
                "project_status": {"bsonType": "string"},
            },
        }
    },
    "requirements": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["id", "project_id", "requirement_title", "requirement_description", "status"],
            "properties": {
                "id": {"bsonType": ["int", "long"]},
                "project_id": {"bsonType": ["int", "long"]},
                "requirement_title": {"bsonType": "string"},
                "requirement_description": {"bsonType": "string"},
                "confidence_score": {"bsonType": ["double", "int"]},
                "status": {"bsonType": "string"},
            },
        }
    },
    "project_briefs": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["id", "project_id", "generated_by"],
            "properties": {
                "id": {"bsonType": ["int", "long"]},
                "project_id": {"bsonType": ["int", "long"]},
                "generated_by": {"bsonType": "string"},
            },
        }
    },
    "uploaded_files": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["id", "project_id", "original_filename", "stored_filename", "size_bytes", "sha256_checksum"],
            "properties": {
                "id": {"bsonType": ["int", "long"]},
                "project_id": {"bsonType": ["int", "long"]},
                "size_bytes": {"bsonType": ["int", "long"]},
                "stored_filename": {"bsonType": "string"},
            },
        }
    },
    "background_jobs": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["id", "user_id", "job_type", "status", "attempts"],
            "properties": {
                "id": {"bsonType": "string"},
                "user_id": {"bsonType": ["int", "long"]},
                "job_type": {"bsonType": "string"},
                "status": {"bsonType": "string"},
                "attempts": {"bsonType": ["int", "long"]},
            },
        }
    },
    "organizations": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["id", "name", "slug", "owner_user_id"],
            "properties": {
                "id": {"bsonType": ["int", "long"]},
                "name": {"bsonType": "string"},
                "slug": {"bsonType": "string"},
                "owner_user_id": {"bsonType": ["int", "long"]},
            },
        }
    },
    "organization_members": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["id", "organization_id", "user_id", "role", "status"],
            "properties": {
                "id": {"bsonType": ["int", "long"]},
                "organization_id": {"bsonType": ["int", "long"]},
                "user_id": {"bsonType": ["int", "long"]},
                "role": {"bsonType": "string"},
                "status": {"bsonType": "string"},
            },
        }
    },
    "organization_invitations": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["id", "organization_id", "email", "role", "token_hash", "status"],
            "properties": {
                "id": {"bsonType": ["int", "long"]},
                "organization_id": {"bsonType": ["int", "long"]},
                "email": {"bsonType": "string"},
                "token_hash": {"bsonType": "string"},
                "status": {"bsonType": "string"},
            },
        }
    },
    "project_members": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["id", "project_id", "user_id", "role", "status"],
            "properties": {
                "id": {"bsonType": ["int", "long"]},
                "project_id": {"bsonType": ["int", "long"]},
                "user_id": {"bsonType": ["int", "long"]},
                "role": {"bsonType": "string"},
                "status": {"bsonType": "string"},
            },
        }
    },
    "activity_logs": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["id", "user_id", "action", "entity_type", "summary"],
            "properties": {
                "id": {"bsonType": ["int", "long"]},
                "user_id": {"bsonType": ["int", "long"]},
                "action": {"bsonType": "string"},
                "entity_type": {"bsonType": "string"},
                "summary": {"bsonType": "string"},
            },
        }
    },
}


# ---------------------------------------------------------------------------
# Indexes & Sequence Helpers
# ---------------------------------------------------------------------------

COLLECTION_INDEXES: dict[str, list[IndexModel]] = {
    "users": [
        IndexModel([("id", ASCENDING)], unique=True, name="ux_users_id"),
        IndexModel([("email", ASCENDING)], unique=True, name="ux_users_email"),
    ],
    "revoked_tokens": [
        IndexModel([("id", ASCENDING)], unique=True, name="ux_revoked_tokens_id"),
        IndexModel([("jti", ASCENDING)], unique=True, name="ux_revoked_tokens_jti"),
        IndexModel([("expires_at", ASCENDING)], name="ix_revoked_tokens_expires_at"),
    ],
    "refresh_tokens": [
        IndexModel([("id", ASCENDING)], unique=True, name="ux_refresh_tokens_id"),
        IndexModel([("token_hash", ASCENDING)], unique=True, name="ux_refresh_tokens_token_hash"),
        IndexModel([("user_id", ASCENDING)], name="ix_refresh_tokens_user_id"),
        IndexModel([("family_id", ASCENDING)], name="ix_refresh_tokens_family_id"),
        IndexModel([("user_id", ASCENDING), ("family_id", ASCENDING)], name="ix_refresh_tokens_user_family"),
        IndexModel([("expires_at", ASCENDING)], name="ix_refresh_tokens_expires_at"),
    ],
    "password_reset_tokens": [
        IndexModel([("id", ASCENDING)], unique=True, name="ux_password_reset_tokens_id"),
        IndexModel([("token_hash", ASCENDING)], unique=True, name="ux_password_reset_tokens_hash"),
        IndexModel([("user_id", ASCENDING)], name="ix_password_reset_tokens_user_id"),
        IndexModel([("expires_at", ASCENDING)], name="ix_password_reset_tokens_expires_at"),
    ],
    "email_verification_tokens": [
        IndexModel([("id", ASCENDING)], unique=True, name="ux_email_verification_tokens_id"),
        IndexModel([("token_hash", ASCENDING)], unique=True, name="ux_email_verification_tokens_hash"),
        IndexModel([("user_id", ASCENDING)], name="ix_email_verification_tokens_user_id"),
        IndexModel([("expires_at", ASCENDING)], name="ix_email_verification_tokens_expires_at"),
    ],
    "projects": [
        IndexModel([("id", ASCENDING)], unique=True, name="ux_projects_id"),
        IndexModel([("user_id", ASCENDING)], name="ix_projects_user_id"),
        IndexModel([("organization_id", ASCENDING)], name="ix_projects_organization_id"),
        IndexModel([("user_id", ASCENDING), ("updated_at", DESCENDING)], name="ix_projects_user_updated"),
    ],
    "organizations": [
        IndexModel([("id", ASCENDING)], unique=True, name="ux_organizations_id"),
        IndexModel([("slug", ASCENDING)], unique=True, name="ux_organizations_slug"),
        IndexModel([("owner_user_id", ASCENDING)], name="ix_organizations_owner"),
    ],
    "organization_members": [
        IndexModel([("id", ASCENDING)], unique=True, name="ux_org_members_id"),
        IndexModel(
            [("organization_id", ASCENDING), ("user_id", ASCENDING)],
            unique=True,
            name="ux_org_members_org_user",
        ),
        IndexModel([("user_id", ASCENDING), ("status", ASCENDING)], name="ix_org_members_user_status"),
    ],
    "organization_invitations": [
        IndexModel([("id", ASCENDING)], unique=True, name="ux_org_invites_id"),
        IndexModel([("token_hash", ASCENDING)], unique=True, name="ux_org_invites_token_hash"),
        IndexModel(
            [("organization_id", ASCENDING), ("status", ASCENDING)],
            name="ix_org_invites_org_status",
        ),
        IndexModel([("email", ASCENDING), ("status", ASCENDING)], name="ix_org_invites_email_status"),
    ],
    "project_members": [
        IndexModel([("id", ASCENDING)], unique=True, name="ux_project_members_id"),
        IndexModel(
            [("project_id", ASCENDING), ("user_id", ASCENDING)],
            unique=True,
            name="ux_project_members_proj_user",
        ),
        IndexModel(
            [("user_id", ASCENDING), ("status", ASCENDING)],
            name="ix_project_members_user_status",
        ),
    ],
    "conversations": [
        IndexModel([("id", ASCENDING)], unique=True, name="ux_conversations_id"),
        IndexModel([("project_id", ASCENDING)], name="ix_conversations_project_id"),
        IndexModel([("project_id", ASCENDING), ("created_at", DESCENDING)], name="ix_conversations_project_created"),
    ],
    "requirements": [
        IndexModel([("id", ASCENDING)], unique=True, name="ux_requirements_id"),
        IndexModel([("project_id", ASCENDING)], name="ix_requirements_project_id"),
        IndexModel([("project_id", ASCENDING), ("id", ASCENDING)], name="ix_requirements_project_id_sort"),
        IndexModel([("project_id", ASCENDING), ("status", ASCENDING)], name="ix_requirements_project_status"),
        IndexModel([("conversation_id", ASCENDING)], name="ix_requirements_conversation_id"),
    ],
    "ambiguities": [
        IndexModel([("id", ASCENDING)], unique=True, name="ux_ambiguities_id"),
        IndexModel([("project_id", ASCENDING)], name="ix_ambiguities_project_id"),
        IndexModel([("project_id", ASCENDING), ("id", ASCENDING)], name="ix_ambiguities_project_id_sort"),
        IndexModel(
            [("project_id", ASCENDING), ("resolution_status", ASCENDING), ("id", ASCENDING)],
            name="ix_ambiguities_project_status_id",
        ),
        IndexModel([("requirement_id", ASCENDING)], name="ix_ambiguities_requirement_id"),
    ],
    "conflicts": [
        IndexModel([("id", ASCENDING)], unique=True, name="ux_conflicts_id"),
        IndexModel([("project_id", ASCENDING)], name="ix_conflicts_project_id"),
        IndexModel([("project_id", ASCENDING), ("id", ASCENDING)], name="ix_conflicts_project_id_sort"),
        IndexModel(
            [("project_id", ASCENDING), ("resolution_status", ASCENDING), ("id", ASCENDING)],
            name="ix_conflicts_project_status_id",
        ),
        IndexModel([("requirement_id", ASCENDING)], name="ix_conflicts_requirement_id"),
    ],
    "clarification_questions": [
        IndexModel([("id", ASCENDING)], unique=True, name="ux_clarification_questions_id"),
        IndexModel([("project_id", ASCENDING)], name="ix_clarification_questions_project_id"),
        IndexModel(
            [("project_id", ASCENDING), ("id", ASCENDING)],
            name="ix_clarification_questions_project_id_sort",
        ),
        IndexModel(
            [("project_id", ASCENDING), ("status", ASCENDING)],
            name="ix_clarification_questions_project_status",
        ),
        IndexModel([("requirement_id", ASCENDING)], name="ix_clarification_questions_requirement_id"),
    ],
    "project_briefs": [
        IndexModel([("id", ASCENDING)], unique=True, name="ux_project_briefs_id"),
        IndexModel([("project_id", ASCENDING)], unique=True, name="ux_project_briefs_project_id"),
    ],
    "brief_versions": [
        IndexModel([("id", ASCENDING)], unique=True, name="ux_brief_versions_id"),
        IndexModel([("project_id", ASCENDING)], name="ix_brief_versions_project_id"),
        IndexModel([("brief_id", ASCENDING)], name="ix_brief_versions_brief_id"),
        IndexModel(
            [("project_id", ASCENDING), ("version_number", ASCENDING)],
            unique=True,
            name="ux_brief_versions_project_version",
        ),
    ],
    "analysis_runs": [
        IndexModel([("id", ASCENDING)], unique=True, name="ux_analysis_runs_id"),
        IndexModel([("project_id", ASCENDING)], name="ix_analysis_runs_project_id"),
        IndexModel([("project_id", ASCENDING), ("created_at", DESCENDING)], name="ix_analysis_runs_project_created"),
        IndexModel(
            [("project_id", ASCENDING), ("version_number", DESCENDING)],
            name="ix_analysis_runs_project_version",
        ),
    ],
    "uploaded_files": [
        IndexModel([("id", ASCENDING)], unique=True, name="ux_uploaded_files_id"),
        IndexModel([("project_id", ASCENDING)], name="ix_uploaded_files_project_id"),
        IndexModel(
            [("project_id", ASCENDING), ("created_at", DESCENDING)],
            name="ix_uploaded_files_project_created",
        ),
        IndexModel([("user_id", ASCENDING)], name="ix_uploaded_files_user_id"),
        IndexModel([("stored_filename", ASCENDING)], unique=True, name="ux_uploaded_files_stored_filename"),
        IndexModel([("sha256_checksum", ASCENDING)], name="ix_uploaded_files_sha256"),
    ],
    "background_jobs": [
        IndexModel([("id", ASCENDING)], unique=True, name="ux_background_jobs_id"),
        IndexModel([("user_id", ASCENDING)], name="ix_background_jobs_user_id"),
        IndexModel(
            [("user_id", ASCENDING), ("created_at", DESCENDING)],
            name="ix_background_jobs_user_created",
        ),
        IndexModel(
            [("user_id", ASCENDING), ("project_id", ASCENDING), ("created_at", DESCENDING)],
            name="ix_background_jobs_user_project_created",
        ),
        IndexModel([("project_id", ASCENDING)], name="ix_background_jobs_project_id"),
        IndexModel([("job_type", ASCENDING)], name="ix_background_jobs_job_type"),
        IndexModel([("status", ASCENDING)], name="ix_background_jobs_status"),
    ],
    "activity_logs": [
        IndexModel([("id", ASCENDING)], unique=True, name="ux_activity_logs_id"),
        IndexModel(
            [("project_id", ASCENDING), ("created_at", DESCENDING)],
            name="ix_activity_logs_project_created",
        ),
        IndexModel(
            [("user_id", ASCENDING), ("created_at", DESCENDING)],
            name="ix_activity_logs_user_created",
        ),
        IndexModel(
            [("organization_id", ASCENDING), ("created_at", DESCENDING)],
            name="ix_activity_logs_org_created",
        ),
    ],
}


async def ensure_collections_and_indexes(db: AsyncDatabase) -> None:
    """Create all 16 collections + counters, apply JSON schema validators, and ensure indexes."""
    existing = set(await db.list_collection_names())
    for col_name in (*COLLECTION_NAMES, "counters"):
        if col_name not in existing:
            validator = COLLECTION_VALIDATORS.get(col_name)
            if validator:
                await db.create_collection(col_name, validator=validator, validationLevel="moderate")
            else:
                await db.create_collection(col_name)
        elif col_name in COLLECTION_VALIDATORS:
            try:
                await db.command(
                    {
                        "collMod": col_name,
                        "validator": COLLECTION_VALIDATORS[col_name],
                        "validationLevel": "moderate",
                    }
                )
            except OperationFailure as exc:
                logger.warning("collMod skipped for %s: %s", col_name, exc)

    for col_name, indexes in COLLECTION_INDEXES.items():
        if indexes:
            await db[col_name].create_indexes(indexes)


async def next_id(db: AsyncDatabase, collection_name: str) -> int:
    doc = await db["counters"].find_one_and_update(
        {"_id": collection_name},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return int(doc["seq"])


async def reserve_ids(db: AsyncDatabase, collection_name: str, count: int) -> int:
    """Reserve a contiguous block of `count` sequence IDs and return the first ID."""
    if count <= 0:
        return 0
    doc = await db["counters"].find_one_and_update(
        {"_id": collection_name},
        {"$inc": {"seq": count}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    end_seq = int(doc["seq"])
    return end_seq - count + 1


def clean_doc(doc: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    if doc is None:
        return None
    out = dict(doc)
    out.pop("_id", None)
    return out


async def insert_doc(db: AsyncDatabase, collection_name: str, model: BaseModel) -> dict[str, Any]:
    payload = model.model_dump()
    doc = {"_id": payload["id"], **payload}
    await db[collection_name].insert_one(doc)
    return payload


async def insert_docs(db: AsyncDatabase, collection_name: str, models: list[BaseModel]) -> list[dict[str, Any]]:
    if not models:
        return []
    payloads = [m.model_dump() for m in models]
    docs = [{"_id": p["id"], **p} for p in payloads]
    await db[collection_name].insert_many(docs)
    return payloads


# ---------------------------------------------------------------------------
# Referential Integrity / Cascade Helpers
# ---------------------------------------------------------------------------

async def cascade_delete_project(db: AsyncDatabase, project_id: int) -> None:
    child_collections = (
        "conversations",
        "requirements",
        "ambiguities",
        "conflicts",
        "clarification_questions",
        "project_briefs",
        "brief_versions",
        "analysis_runs",
        "uploaded_files",
        "background_jobs",
        "project_members",
        "activity_logs",
    )
    await asyncio.gather(*(db[col].delete_many({"project_id": project_id}) for col in child_collections))
    await db["projects"].delete_one({"id": project_id})


async def cascade_delete_requirement(db: AsyncDatabase, requirement_id: int) -> None:
    await db["ambiguities"].delete_many({"requirement_id": requirement_id})
    await db["clarification_questions"].delete_many({"requirement_id": requirement_id})
    await db["conflicts"].update_many(
        {"requirement_id": requirement_id},
        {"$set": {"requirement_id": None}},
    )
    await db["requirements"].delete_one({"id": requirement_id})


async def cascade_delete_conversation(db: AsyncDatabase, conversation_id: int) -> None:
    await db["requirements"].update_many(
        {"conversation_id": conversation_id},
        {"$set": {"conversation_id": None}},
    )
    await db["analysis_runs"].update_many(
        {"conversation_id": conversation_id},
        {"$set": {"conversation_id": None}},
    )
    await db["uploaded_files"].update_many(
        {"conversation_id": conversation_id},
        {"$set": {"conversation_id": None}},
    )
    await db["conversations"].delete_one({"id": conversation_id})
