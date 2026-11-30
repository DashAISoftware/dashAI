"""Role endpoints: list the roles of the instance and their permissions."""

from typing import TYPE_CHECKING, List

from fastapi import APIRouter, Depends
from kink import di
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from DashAI.back.api.api_v1.schemas.user_params import (
    PermissionResponse,
    RoleResponse,
)
from DashAI.back.auth.catalog import PERMISSIONS
from DashAI.back.dependencies.database.models import Role

if TYPE_CHECKING:
    from sqlalchemy.orm import sessionmaker

router = APIRouter()


@router.get("/", response_model=List[RoleResponse])
def list_roles(
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """List every role, global and per project, with its permissions.

    Open to any logged-in user: the forms that assign roles need the list,
    and knowing what a role allows is not sensitive.
    """
    with session_factory() as db:
        roles = db.execute(
            select(Role).options(selectinload(Role.permissions)).order_by(Role.id)
        ).scalars()
        return [
            RoleResponse(
                uid=role.uid,
                name=role.name,
                description=role.description,
                scope=role.scope,
                is_system=role.is_system,
                permissions=sorted(p.uid for p in role.permissions),
            )
            for role in roles
        ]


@router.get("/permissions", response_model=List[PermissionResponse])
def list_permissions():
    """List every permission of the catalog, in its order and by category.

    Read from the catalog, which is synchronized with the database on
    startup and is the only one that knows which permissions are instance
    ones. Open to any logged-in user, like the roles.
    """
    return [
        PermissionResponse(
            uid=p.uid, name=p.name, category=p.category, instance=p.instance
        )
        for p in PERMISSIONS
    ]
