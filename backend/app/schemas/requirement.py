from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

RequirementType = Literal[
    "functional",
    "non_functional",
    "business",
    "user",
    "technical_constraint",
    "assumption",
]
RequirementPriority = Literal["high", "medium", "low"]
RequirementStatus = Literal[
    "confirmed",
    "unclear",
    "missing",
    "assumption",
    "pending_review",
    "validated",
]


class RequirementCreate(BaseModel):
    requirement_title: str = Field(min_length=2, max_length=240)
    requirement_description: str = Field(min_length=3, max_length=5000)
    requirement_type: RequirementType = "functional"
    category: str = Field(default="Functional", min_length=2, max_length=80)
    priority: RequirementPriority = "medium"
    confidence_score: float = Field(default=0.75, ge=0.0, le=1.0)
    status: RequirementStatus = "confirmed"
    source_reference: Optional[str] = Field(default=None, max_length=2000)
    original_statement: Optional[str] = Field(default=None, max_length=2000)
    evidence_source: Optional[str] = Field(default=None, max_length=500)
    classification_reason: Optional[str] = Field(default=None, max_length=2000)
    recommended_clarification_question: Optional[str] = Field(default=None, max_length=2000)
    acceptance_criteria: list[str] = Field(default_factory=list)
    reject_duplicates: bool = False


class RequirementUpdate(BaseModel):
    requirement_title: Optional[str] = Field(default=None, min_length=2, max_length=240)
    requirement_description: Optional[str] = Field(default=None, min_length=3, max_length=5000)
    requirement_type: Optional[RequirementType] = None
    category: Optional[str] = Field(default=None, min_length=2, max_length=80)
    priority: Optional[RequirementPriority] = None
    status: Optional[RequirementStatus] = None
    source_reference: Optional[str] = Field(default=None, max_length=2000)
    original_statement: Optional[str] = Field(default=None, max_length=2000)
    evidence_source: Optional[str] = Field(default=None, max_length=500)
    classification_reason: Optional[str] = Field(default=None, max_length=2000)
    recommended_clarification_question: Optional[str] = Field(default=None, max_length=2000)
    acceptance_criteria: Optional[list[str]] = None


class RequirementResponse(BaseModel):
    id: int
    project_id: int
    conversation_id: Optional[int] = None
    requirement_title: str
    requirement_description: str
    requirement_type: str
    category: str
    priority: str
    confidence_score: float
    status: str
    source_reference: Optional[str] = None
    original_statement: Optional[str] = None
    evidence_source: Optional[str] = None
    classification_reason: Optional[str] = None
    recommended_clarification_question: Optional[str] = None
    acceptance_criteria: list[str] = Field(default_factory=list)
    manually_edited: bool = False
    edited_by_user_id: Optional[int] = None
    change_history: list[dict[str, Any]] = Field(default_factory=list)
    duplicate_warning: Optional[str] = None
    created_at: datetime
    updated_at: datetime
