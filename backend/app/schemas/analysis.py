from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.requirement import RequirementResponse

ResolutionStatus = Literal["open", "resolved", "dismissed"]
SeverityLevel = Literal["high", "medium", "low"]
AnalysisMode = Literal["safe_merge", "replace", "preview"]


class AmbiguityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    requirement_id: Optional[int] = None
    ambiguous_statement: str
    explanation: str
    suggested_clarification: str
    severity: str
    resolution_status: str
    created_at: datetime


class ConflictResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    requirement_id: Optional[int] = None
    conflicting_statement: str
    explanation: str
    severity: str
    resolution_status: str
    created_at: datetime


class ClarificationQuestionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    requirement_id: Optional[int] = None
    question: str
    reason: str
    answer: Optional[str] = None
    status: str
    created_at: datetime
    updated_at: datetime


class AnalysisTriggerRequest(BaseModel):
    content: Optional[str] = Field(default=None, min_length=10, max_length=50000)
    conversation_id: Optional[int] = None
    input_type: str = "text"
    mode: AnalysisMode = "safe_merge"
    confirm_replace: bool = False


class AnalysisResultResponse(BaseModel):
    project_id: int
    project_summary: str
    provider: str
    is_fallback: bool
    fallback_reason: Optional[str] = None
    mode: str = "safe_merge"
    preserved_confirmed_count: int = 0
    confidence_note: str = (
        "Confidence scores are heuristic priority indicators, not statistically calibrated probabilities."
    )
    requirements: list[RequirementResponse]
    ambiguities: list[AmbiguityResponse]
    conflicts: list[ConflictResponse]
    clarification_questions: list[ClarificationQuestionResponse]
    assumptions: list[str]
    recommendations: list[str]
    counts: dict[str, int]


class AnalysisHistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    conversation_id: Optional[int] = None
    provider: str
    is_fallback: bool
    mode: str = "safe_merge"
    version_number: int = 1
    summary: str
    result_snapshot: dict[str, Any]
    created_at: datetime


class AmbiguityUpdateRequest(BaseModel):
    ambiguous_statement: Optional[str] = Field(default=None, min_length=2, max_length=2000)
    explanation: Optional[str] = Field(default=None, min_length=3, max_length=3000)
    suggested_clarification: Optional[str] = Field(default=None, max_length=2000)
    severity: Optional[SeverityLevel] = None
    resolution_status: Optional[ResolutionStatus] = None


class ConflictUpdateRequest(BaseModel):
    conflicting_statement: Optional[str] = Field(default=None, min_length=2, max_length=2000)
    explanation: Optional[str] = Field(default=None, min_length=3, max_length=3000)
    severity: Optional[Literal["high", "medium", "low"]] = None
    resolution_status: Optional[ResolutionStatus] = None


class ResolveIssueRequest(BaseModel):
    resolution_note: Optional[str] = Field(default=None, max_length=1000)


class ClarificationCreateRequest(BaseModel):
    requirement_id: Optional[int] = None
    question: str = Field(min_length=5, max_length=2000)
    reason: str = Field(default="", max_length=2000)


class ClarificationAnswerRequest(BaseModel):
    answer: str = Field(min_length=1, max_length=5000)
    confirm_requirement: bool = False
