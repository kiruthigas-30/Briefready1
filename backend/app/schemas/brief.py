from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class ProjectBriefUpdate(BaseModel):
    project_overview: Optional[str] = Field(default=None, max_length=5000)
    executive_summary: Optional[str] = Field(default=None, max_length=5000)
    problem_statement: Optional[str] = Field(default=None, max_length=5000)
    project_objectives: Optional[list[str]] = None
    target_users: Optional[list[str]] = None
    scope: Optional[list[str]] = None
    out_of_scope: Optional[list[str]] = None
    functional_requirements: Optional[list[str]] = None
    non_functional_requirements: Optional[list[str]] = None
    assumptions: Optional[list[str]] = None
    constraints: Optional[list[str]] = None
    dependencies: Optional[list[str]] = None
    unresolved_questions: Optional[list[str]] = None
    risks_and_recommendations: Optional[list[str]] = None


class ProjectBriefResponse(BaseModel):
    id: int
    project_id: int
    project_overview: str
    executive_summary: str
    problem_statement: str
    project_objectives: list[str]
    target_users: list[str]
    scope: list[str]
    out_of_scope: list[str]
    functional_requirements: list[str]
    non_functional_requirements: list[str]
    assumptions: list[str]
    constraints: list[str]
    dependencies: list[str]
    unresolved_questions: list[str]
    risks_and_recommendations: list[str]
    generated_by: str
    generated_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class BriefVersionResponse(BaseModel):
    id: int
    project_id: int
    brief_id: int
    version_number: int
    change_note: str
    created_by_user_id: Optional[int] = None
    snapshot: dict
    created_at: datetime

    model_config = {"from_attributes": True}
