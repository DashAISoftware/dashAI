"""Schemas of the instance administration: accounts and roles."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, model_validator

from DashAI.back.api.api_v1.schemas.auth_params import RoleSummary


class UserProjectSummary(BaseModel):
    id: int
    name: str
    role: RoleSummary


class ManagedUserResponse(BaseModel):
    """An account as an administrator sees it.

    Never includes the password hash or the token version.
    """

    id: int
    username: str
    email: str
    social_name: str
    global_role: RoleSummary
    is_active: bool
    # The administration account: its role and access cannot change
    is_system: bool
    projects: List[UserProjectSummary]
    last_login: Optional[datetime]
    created: datetime


class UserAccessParams(BaseModel):
    """What an administrator can change of an account. Fields left out stay."""

    model_config = ConfigDict(extra="forbid")

    global_role_uid: Optional[str] = None
    is_active: Optional[bool] = None

    @model_validator(mode="after")
    def at_least_one_change(self) -> "UserAccessParams":
        if self.global_role_uid is None and self.is_active is None:
            raise ValueError("Nothing to change")
        return self


class PermissionResponse(BaseModel):
    uid: str
    name: str
    # Groups permissions in the UI ("Datos", "Modelos", "Instancia", ...)
    category: str
    # Instance permissions only make sense in a global role
    instance: bool


class RoleResponse(BaseModel):
    uid: str
    name: str
    description: Optional[str]
    scope: str
    # Fixed roles get their permissions from the catalog and cannot be edited
    is_system: bool
    permissions: List[str]
