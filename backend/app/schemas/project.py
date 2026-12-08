from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

ProjectStatus = Literal["draft", "analysed", "clarifying", "brief_ready", "archived"]


class ProjectCreate(BaseModel):
    project_name: str = Field(min_length=2, max_length=180)
    project_description: str = Field(default="", max_length=5000)
    project_status: ProjectStatus = "draft"
    organization_id: Optional[int] = None


class ProjectUpdate(BaseModel):
    project_name: Optional[str] = Field(default=None, min_length=2, max_length=180)
    project_description: Optional[str] = Field(default=None, max_length=5000)
    project_status: Optional[ProjectStatus] = None
    organization_id: Optional[int] = None


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    organization_id: Optional[int] = None
    project_name: str
    project_description: str
    project_status: str
    archived_at: Optional[datetime] = None
    effective_role: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ProjectSummaryCounts(BaseModel):
    confirmed: int = 0
    unclear: int = 0
    missing: int = 0
    pending_review: int = 0
    ambiguities_open: int = 0
    conflicts_open: int = 0
    clarifications_pending: int = 0


class ProjectDetailResponse(ProjectResponse):
    counts: ProjectSummaryCounts
    has_brief: bool = False
    latest_conversation_id: Optional[int] = None
