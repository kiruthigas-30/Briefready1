from datetime import datetime
from typing import Literal, Optional

from pydantic import AliasChoices, BaseModel, ConfigDict, EmailStr, Field, model_validator

RoleOption = Literal[
    "Freelancer",
    "Project Manager",
    "Development Team",
    "Client / Reviewer",
]


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr
    workspace_name: str
    role: str
    email_verified: bool = False
    created_at: datetime
    updated_at: datetime


class UserUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    workspace_name: str | None = Field(default=None, min_length=2, max_length=120)
    role: RoleOption | None = None


class UserPasswordChangeRequest(BaseModel):
    current_password: str = Field(
        validation_alias=AliasChoices("current_password", "currentPassword"),
        min_length=8,
        max_length=128,
    )
    new_password: str = Field(
        validation_alias=AliasChoices("new_password", "newPassword"),
        min_length=8,
        max_length=128,
    )
    confirm_password: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("confirm_password", "confirmPassword"),
    )

    @model_validator(mode="after")
    def validate_passwords(self) -> "UserPasswordChangeRequest":
        if self.confirm_password is not None and self.new_password != self.confirm_password:
            raise ValueError("New passwords don't match.")
        return self
