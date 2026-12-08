from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field

MemberRoleOption = Literal[
    "Freelancer",
    "Client",
    "Project Manager",
    "Development Team",
    "Client / Reviewer",
]


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)


class OrganizationResponse(BaseModel):
    id: int
    name: str
    slug: str
    owner_user_id: int
    member_role: Optional[str] = None
    member_count: int = 1
    created_at: datetime
    updated_at: datetime


class OrganizationInviteCreate(BaseModel):
    email: EmailStr
    role: MemberRoleOption = "Development Team"
    expires_hours: int = Field(default=72, ge=1, le=720)


class OrganizationInviteAccept(BaseModel):
    token: str = Field(min_length=16, max_length=512)


class OrganizationInviteResponse(BaseModel):
    id: int
    organization_id: int
    email: EmailStr
    role: str
    status: str
    invited_by_user_id: int
    expires_at: datetime
    created_at: datetime
    invite_token: Optional[str] = None


class OrganizationMemberResponse(BaseModel):
    id: int
    organization_id: int
    user_id: int
    role: str
    status: str
    full_name: str = ""
    email: str = ""
    joined_at: datetime


class OrganizationMemberUpdate(BaseModel):
    role: MemberRoleOption


class ProjectMemberCreate(BaseModel):
    email: EmailStr
    role: MemberRoleOption = "Development Team"


class ProjectMemberResponse(BaseModel):
    id: int
    project_id: int
    user_id: int
    role: str
    status: str
    full_name: str = ""
    email: str = ""
    created_at: datetime
    updated_at: datetime
