from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from DashAI.back.api.api_v1.schemas.auth_params import RoleSummary
from DashAI.back.api.api_v1.schemas.request_params import PersonSummary


class ProjectCreateParams(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    description: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name cannot be empty.")
        return value

    @field_validator("description")
    @classmethod
    def blank_to_none(cls, value: Optional[str]) -> Optional[str]:
        if value is None or not value.strip():
            return None
        return value.strip()


class ProjectUpdateParams(BaseModel):
    """Name and description of a project. Fields left out stay; sending
    ``description`` as null or blank clears it."""

    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    description: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            raise ValueError("Name cannot be empty.")
        value = value.strip()
        if not value:
            raise ValueError("Name cannot be empty.")
        return value

    @field_validator("description")
    @classmethod
    def blank_to_none(cls, value: Optional[str]) -> Optional[str]:
        if value is None or not value.strip():
            return None
        return value.strip()

    @model_validator(mode="after")
    def at_least_one_change(self) -> "ProjectUpdateParams":
        if not self.model_fields_set:
            raise ValueError("Nothing to change")
        return self


class MemberAddParams(BaseModel):
    # Members are added by their username, which is public, not by email
    username: str = Field(min_length=1, max_length=50)
    role_uid: str = Field(min_length=1, max_length=50)


class MemberRoleParams(BaseModel):
    role_uid: str = Field(min_length=1, max_length=50)


class ProjectResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    created: datetime
    member_count: int
    # The current user's role in the project; None for an administrator who
    # is not a member
    my_role: Optional[RoleSummary]
    # What the current user can do inside the project, so the frontend can
    # hide what is not allowed
    my_permissions: List[str]


class OverseenProjectResponse(BaseModel):
    """A project as an administrator sees it, archived ones included."""

    id: int
    name: str
    description: Optional[str]
    created: datetime
    is_archived: bool
    member_count: int
    owners: List[PersonSummary]


class MemberResponse(BaseModel):
    user_id: int
    username: str
    social_name: str
    role: RoleSummary
    joined: datetime
