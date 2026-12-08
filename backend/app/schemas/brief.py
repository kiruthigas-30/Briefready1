from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

BriefSectionName = Literal[
    "project_overview",
    "executive_summary",
    "problem_statement",
    "project_objectives",
    "target_users",
    "scope",
    "out_of_scope",
    "functional_requirements",
    "non_functional_requirements",
    "assumptions",
    "constraints",
    "dependencies",
    "unresolved_questions",
    "risks_and_recommendations",
    "acceptance_criteria",
    "implementation_considerations",
]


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
    acceptance_criteria: Optional[list[str]] = None
    implementation_considerations: Optional[list[str]] = None
    expected_version: Optional[int] = Field(default=None, ge=1)


class RegenerateBriefSectionRequest(BaseModel):
    section: BriefSectionName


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
    acceptance_criteria: list[str] = Field(default_factory=list)
    implementation_considerations: list[str] = Field(default_factory=list)
    edited_sections: list[str] = Field(default_factory=list)
    section_sources: dict[str, str] = Field(default_factory=dict)
    incomplete_sections: list[str] = Field(default_factory=list)
    approval_status: str = "draft"
    approved_at: Optional[datetime] = None
    approved_by_user_id: Optional[int] = None
    version: int = 1
    generated_by: str
    generated_at: datetime
    updated_at: datetime


class BriefVersionResponse(BaseModel):
    id: int
    project_id: int
    brief_id: int
    version_number: int
    change_note: str
    created_by_user_id: Optional[int] = None
    snapshot: dict[str, Any]
    created_at: datetime


class BriefSectionDiff(BaseModel):
    section: str
    label: str = ""
    changed: bool = False
    status: Literal["added", "removed", "modified", "unchanged"]
    from_value: Any = None
    to_value: Any = None


class BriefVersionCompareResponse(BaseModel):
    project_id: int
    from_version: int
    to_version: int
    changed_count: int = 0
    added_sections: list[str]
    removed_sections: list[str]
    modified_sections: list[str]
    unchanged_sections: list[str]
    diffs: list[BriefSectionDiff]
