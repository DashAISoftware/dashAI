"""User endpoints: administrators list the accounts and manage their access.

Needs ``users.manage``. Accounts are deactivated rather than deleted, so their
projects and results keep an author. Three accounts cannot be changed here:

- the administration account (``is_system``), so the instance always keeps an
  administrator;
- the caller's own, so nobody locks themselves out by mistake;
- any account whose role grants something the caller lacks, and no role can
  be given that grants something the caller lacks, so ``users.manage`` alone
  is not a way to become administrator.
"""

import logging
from typing import TYPE_CHECKING, List

from fastapi import APIRouter, Depends, HTTPException, status
from kink import di
from sqlalchemy import exc, select
from sqlalchemy.orm import Session, selectinload

from DashAI.back.api.api_v1.schemas.auth_params import RoleSummary
from DashAI.back.api.api_v1.schemas.user_params import (
    ManagedUserResponse,
    UserAccessParams,
    UserProjectSummary,
)
from DashAI.back.auth.dependencies import get_user_permissions, require_permission
from DashAI.back.dependencies.database.models import Role, User, UserRoleProject

if TYPE_CHECKING:
    from sqlalchemy.orm import sessionmaker

logger = logging.getLogger(__name__)

router = APIRouter()


def _load_options():
    return (
        selectinload(User.global_role).selectinload(Role.permissions),
        selectinload(User.project_roles).selectinload(UserRoleProject.project),
        selectinload(User.project_roles).selectinload(UserRoleProject.role),
    )


def _to_response(user: User) -> ManagedUserResponse:
    return ManagedUserResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        social_name=user.social_name,
        global_role=RoleSummary(uid=user.global_role.uid, name=user.global_role.name),
        is_active=user.is_active,
        is_system=user.is_system,
        projects=[
            UserProjectSummary(
                id=membership.project.id,
                name=membership.project.name,
                role=RoleSummary(uid=membership.role.uid, name=membership.role.name),
            )
            for membership in sorted(
                user.project_roles, key=lambda m: m.project.name.lower()
            )
        ],
        last_login=user.last_login,
        created=user.created,
    )


def _global_role(db: Session, role_uid: str) -> Role:
    """Return a global role by uid, or answer 422."""
    role = db.execute(
        select(Role)
        .options(selectinload(Role.permissions))
        .where(Role.uid == role_uid, Role.scope == "global")
    ).scalar_one_or_none()
    if role is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Unknown global role",
        )
    return role


def _check_within_reach(role: Role, caller_permissions: set) -> None:
    """Answer 403 if ``role`` grants a permission the caller does not have."""
    if not {p.uid for p in role.permissions} <= caller_permissions:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="That role grants permissions you do not have",
        )


@router.get("/", response_model=List[ManagedUserResponse])
def list_users(
    _: User = Depends(require_permission("users.manage")),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """List every account with its global role, state and projects."""
    with session_factory() as db:
        users = db.execute(
            select(User).options(*_load_options()).order_by(User.username)
        ).scalars()
        return [_to_response(user) for user in users]


@router.patch("/{user_id}", response_model=ManagedUserResponse)
def change_user_access(
    user_id: int,
    params: UserAccessParams,
    caller: User = Depends(require_permission("users.manage")),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Change the global role of an account or activate and deactivate it."""
    caller_permissions = get_user_permissions(caller)

    with session_factory() as db:
        try:
            user = db.execute(
                select(User).options(*_load_options()).where(User.id == user_id)
            ).scalar_one_or_none()
            if user is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User not found",
                )

            role = (
                _global_role(db, params.global_role_uid)
                if params.global_role_uid is not None
                else user.global_role
            )
            is_active = (
                params.is_active if params.is_active is not None else user.is_active
            )
            if role.id == user.global_role_id and is_active == user.is_active:
                return _to_response(user)

            if user.is_system:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="The administration account keeps its role and access",
                )
            if user.id == caller.id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="You cannot change your own role or access",
                )
            _check_within_reach(user.global_role, caller_permissions)
            _check_within_reach(role, caller_permissions)

            if not is_active and user.is_active:
                # Tokens issued before stay invalid even if the account is
                # reactivated later
                user.token_version += 1
            user.global_role_id = role.id
            user.is_active = is_active
            db.commit()
        except HTTPException:
            raise
        except exc.SQLAlchemyError as e:
            db.rollback()
            logger.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e

        db.expire_all()
        user = db.execute(
            select(User).options(*_load_options()).where(User.id == user_id)
        ).scalar_one()
        return _to_response(user)
