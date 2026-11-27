"""Schemas of project discovery and access requests."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from DashAI.back.api.api_v1.schemas.auth_params import RoleSummary

RequestStatus = Literal["pending", "approved", "rejected", "cancelled"]


def _strip_or_none(value: Optional[str]) -> Optional[str]:
    if value is None or not value.strip():
        return None
    return value.strip()


class PersonSummary(BaseModel):
    id: int
    username: str
    social_name: str


class ProjectSummary(BaseModel):
    id: int
    name: str


class DiscoverProjectResponse(BaseModel):
    """A project the user is not in, with only what is needed to ask to join.

    Never includes its datasets, models or anything else inside it.
    """

    id: int
    name: str
    description: Optional[str]
    member_count: int
    owners: List[PersonSummary]
    # The user's open request for this project, if any
    pending_request_id: Optional[int]


class RequestCreateParams(BaseModel):
    project_id: int
    role_uid: str = Field(min_length=1, max_length=50)
    reason: str = Field(min_length=1, max_length=2000)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Reason cannot be empty.")
        return value


class RequestDecisionParams(BaseModel):
    note: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("note")
    @classmethod
    def blank_to_none(cls, value: Optional[str]) -> Optional[str]:
        return _strip_or_none(value)


class RequestResponse(BaseModel):
    id: int
    project: ProjectSummary
    requester: PersonSummary
    role: RoleSummary
    # What the role asked for allows, so the reviewer sees what they grant
    role_permissions: List[str]
    # The requester's role in the project when the request is read; None if
    # they are not a member
    current_role: Optional[RoleSummary]
    reason: str
    status: RequestStatus
    reviewer: Optional[PersonSummary]
    review_note: Optional[str]
    reviewed_at: Optional[datetime]
    created: datetime
    # Whether the current user can approve or reject it now
    can_decide: bool
