from datetime import datetime, timezone
from typing import Any, Literal, Optional

from pydantic import AliasChoices, BaseModel, ConfigDict, EmailStr, Field, model_validator

RoleOption = Literal[
    "Freelancer",
    "Client",
]


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr
    workspace_name: str = "Default Workspace"
    role: str = "Freelancer"
    email_verified: bool = False
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @model_validator(mode="before")
    @classmethod
    def _normalize_legacy_user(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        normalized = dict(data)
        if not normalized.get("workspace_name"):
            normalized["workspace_name"] = "Default Workspace"
        if not normalized.get("role"):
            normalized["role"] = "Freelancer"
        normalized["email_verified"] = bool(normalized.get("email_verified", False))
        now = datetime.now(timezone.utc)
        if normalized.get("created_at") is None:
            normalized["created_at"] = now
        if normalized.get("updated_at") is None:
            normalized["updated_at"] = normalized["created_at"]
        return normalized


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
        if len(self.new_password.encode("utf-8")) > 72:
            raise ValueError("New password cannot exceed 72 characters.")
        if self.confirm_password is not None and self.new_password != self.confirm_password:
            raise ValueError("New passwords don't match.")
        return self
