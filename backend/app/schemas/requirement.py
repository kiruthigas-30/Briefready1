from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

RequirementType = Literal[
    "functional",
    "non_functional",
    "business",
    "user",
    "technical_constraint",
    "assumption",
]
RequirementPriority = Literal["high", "medium", "low"]
RequirementStatus = Literal["confirmed", "unclear", "missing", "pending_review", "validated"]


class RequirementCreate(BaseModel):
    requirement_title: str = Field(min_length=2, max_length=240)
    requirement_description: str = Field(min_length=3, max_length=5000)
    requirement_type: RequirementType = "functional"
    category: str = Field(default="Functional", min_length=2, max_length=80)
    priority: RequirementPriority = "medium"
    confidence_score: float = Field(default=0.75, ge=0.0, le=1.0)
    status: RequirementStatus = "confirmed"
    source_reference: Optional[str] = Field(default=None, max_length=2000)


class RequirementUpdate(BaseModel):
    requirement_title: Optional[str] = Field(default=None, min_length=2, max_length=240)
    requirement_description: Optional[str] = Field(default=None, min_length=3, max_length=5000)
    requirement_type: Optional[RequirementType] = None
    category: Optional[str] = Field(default=None, min_length=2, max_length=80)
    priority: Optional[RequirementPriority] = None
    status: Optional[RequirementStatus] = None
    source_reference: Optional[str] = Field(default=None, max_length=2000)


class RequirementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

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
    created_at: datetime
    updated_at: datetime
