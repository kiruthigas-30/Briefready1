from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class ActivityLogResponse(BaseModel):
    id: int
    user_id: int
    project_id: Optional[int] = None
    organization_id: Optional[int] = None
    action: str
    entity_type: str
    entity_id: Optional[int | str] = None
    summary: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class WorkspaceBriefSummary(BaseModel):
    id: int
    project_id: int
    project_name: str
    approval_status: str = "draft"
    version: int = 1
    updated_at: datetime


class WorkspaceAnalysisSummary(BaseModel):
    id: int
    project_id: int
    project_name: str
    provider: str
    is_fallback: bool = False
    mode: str = "safe_merge"
    version_number: int = 1
    summary: str = ""
    created_at: datetime


class WorkspaceDashboardResponse(BaseModel):
    total_projects: int
    active_projects: int
    completed_projects: int = 0
    archived_projects: int
    pending_clarifications: int
    open_ambiguities: int = 0
    open_conflicts: int = 0
    total_requirements: int
    confirmed_requirements: int = 0
    unresolved_requirements: int = 0
    requirements_by_status: dict[str, int] = Field(default_factory=dict)
    recent_briefs: list[WorkspaceBriefSummary]
    recent_analyses: list[WorkspaceAnalysisSummary]
    recent_activity: list[ActivityLogResponse]
