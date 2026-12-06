from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

InputType = Literal["text", "document"]


class ConversationCreate(BaseModel):
    original_content: str = Field(min_length=10, max_length=50000)
    input_type: InputType = "text"
    source_filename: Optional[str] = Field(default=None, max_length=255)


class ConversationUpdate(BaseModel):
    original_content: Optional[str] = Field(default=None, min_length=10, max_length=50000)
    input_type: Optional[InputType] = None
    source_filename: Optional[str] = Field(default=None, max_length=255)


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    original_content: str
    input_type: str
    source_filename: Optional[str] = None
    created_at: datetime


class DocumentExtractionResponse(BaseModel):
    filename: str
    size_bytes: int
    extracted_text: str
    conversation: Optional[ConversationResponse] = None
