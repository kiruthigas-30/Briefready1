from typing import Literal, Optional

from pydantic import AliasChoices, BaseModel, EmailStr, Field, model_validator

from app.schemas.user import RoleOption, UserResponse


class RegisterRequest(BaseModel):
    full_name: str = Field(
        validation_alias=AliasChoices("full_name", "fullName"),
        min_length=2,
        max_length=120,
    )
    email: EmailStr = Field(
        validation_alias=AliasChoices("email", "workEmail", "work_email"),
    )
    password: str = Field(min_length=8, max_length=128)
    confirm_password: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("confirm_password", "confirmPassword"),
    )
    workspace_name: str = Field(
        default="Default Workspace",
        validation_alias=AliasChoices("workspace_name", "workspaceName"),
        min_length=2,
        max_length=120,
    )
    role: RoleOption = "Freelancer"
    terms: bool = True

    @model_validator(mode="after")
    def validate_registration(self) -> "RegisterRequest":
        if len(self.password.encode("utf-8")) > 72:
            raise ValueError("Password cannot exceed 72 characters.")
        if self.confirm_password is not None and self.password != self.confirm_password:
            raise ValueError("Passwords don't match.")
        if not self.terms:
            raise ValueError("You need to accept the terms to continue.")
        return self


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    remember: bool = False
    expected_role: Optional[RoleOption] = Field(
        default=None,
        validation_alias=AliasChoices("expected_role", "expectedRole"),
    )


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = 3600
    user: UserResponse


class RegisterResponse(BaseModel):
    user: UserResponse
    message: str


class MeResponse(BaseModel):
    authenticated: bool
    user: Optional[UserResponse] = None


class LogoutResponse(BaseModel):
    ok: bool
    message: str


class GenericAuthResponse(BaseModel):
    ok: bool = True
    message: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=16, max_length=512)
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
    def validate_reset(self) -> "ResetPasswordRequest":
        if len(self.new_password.encode("utf-8")) > 72:
            raise ValueError("Password cannot exceed 72 characters.")
        if self.confirm_password is not None and self.new_password != self.confirm_password:
            raise ValueError("Passwords don't match.")
        return self


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=16, max_length=512)


class ResendVerificationRequest(BaseModel):
    email: Optional[EmailStr] = None


class RefreshTokenRequest(BaseModel):
    refresh_token: Optional[str] = Field(default=None, min_length=16, max_length=512)
