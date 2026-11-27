"""Access requests: a user asks for a role in a project.

Anyone logged in can ask for a role in an active project, to join it or to
change the role they have. Two kinds of people decide:

- the project's managers (``projects.manage`` inside the project), who know
  the project best;
- instance reviewers (``requests.review``) and administrators, who see every
  request and act as a referee for the projects.

The owner role keeps the rule of member management: only an owner of the
project or an administrator can give it. Nobody decides their own request.
"""

import logging
from datetime import datetime
from typing import TYPE_CHECKING, Dict, List, Optional, Set, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query, status
from kink import di
from sqlalchemy import exc, select
from sqlalchemy.orm import Session, selectinload

from DashAI.back.api.api_v1.schemas.auth_params import RoleSummary
from DashAI.back.api.api_v1.schemas.request_params import (
    PersonSummary,
    ProjectSummary,
    RequestCreateParams,
    RequestDecisionParams,
    RequestResponse,
    RequestStatus,
)
from DashAI.back.auth.dependencies import get_current_user, get_user_permissions
from DashAI.back.dependencies.database.models import (
    Permission,
    Project,
    ProjectRequest,
    Role,
    User,
    UserRoleProject,
)

if TYPE_CHECKING:
    from sqlalchemy.orm import sessionmaker

logger = logging.getLogger(__name__)

router = APIRouter()

OWNER_ROLE_UID = "owner"
PENDING = "pending"


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _request_not_found() -> HTTPException:
    # Requests the user cannot see look the same as requests that do not exist
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND, detail="Request not found"
    )


def _person(user: Optional[User]) -> Optional[PersonSummary]:
    if user is None:
        return None
    return PersonSummary(
        id=user.id, username=user.username, social_name=user.social_name
    )


def _role_permissions(role: Role) -> Set[str]:
    return {p.uid for p in role.permissions}


def _covers(current: Role, wanted: Role) -> bool:
    """Whether ``current`` already allows everything ``wanted`` allows."""
    return _role_permissions(current) >= _role_permissions(wanted)


def _load_options():
    return (
        selectinload(ProjectRequest.project),
        selectinload(ProjectRequest.requester),
        selectinload(ProjectRequest.reviewer),
        selectinload(ProjectRequest.role).selectinload(Role.permissions),
    )


def _load(db: Session, request_id: int) -> ProjectRequest:
    request = db.execute(
        select(ProjectRequest)
        .options(*_load_options())
        .where(ProjectRequest.id == request_id)
    ).scalar_one_or_none()
    if request is None:
        raise _request_not_found()
    return request


def _membership(db: Session, user_id: int, project_id: int):
    return db.execute(
        select(UserRoleProject)
        .options(selectinload(UserRoleProject.role).selectinload(Role.permissions))
        .where(
            UserRoleProject.user_id == user_id,
            UserRoleProject.project_id == project_id,
        )
    ).scalar_one_or_none()


class _Reviewer:
    """What the current user can decide, computed once per request."""

    def __init__(self, db: Session, user: User):
        self.user = user
        permissions = get_user_permissions(user)
        self.everywhere = bool({"requests.review", "projects.oversee"} & permissions)
        self.oversees = "projects.oversee" in permissions

        rows = db.execute(
            select(UserRoleProject.project_id, Role.uid, Permission.uid)
            .join(Role, UserRoleProject.role_id == Role.id)
            .join(Role.permissions)
            .where(
                UserRoleProject.user_id == user.id,
                Permission.uid == "projects.manage",
            )
        ).all()
        self.managed: Set[int] = {project_id for project_id, _, _ in rows}
        self.owned: Set[int] = {
            project_id for project_id, role, _ in rows if role == OWNER_ROLE_UID
        }

    def reviews(self, project_id: int) -> bool:
        return self.everywhere or project_id in self.managed

    def can_give(self, role: Role, project_id: int) -> bool:
        if role.uid != OWNER_ROLE_UID:
            return True
        return self.oversees or project_id in self.owned

    def can_decide(self, request: ProjectRequest) -> bool:
        return (
            request.status == PENDING
            and request.requester_id != self.user.id
            and self.reviews(request.project_id)
            and not request.project.is_archived
            and request.requester.is_active
            and self.can_give(request.role, request.project_id)
        )


def _current_roles(
    db: Session, requests: List[ProjectRequest]
) -> Dict[Tuple[int, int], Role]:
    if not requests:
        return {}
    memberships = db.execute(
        select(UserRoleProject)
        .options(selectinload(UserRoleProject.role))
        .where(
            UserRoleProject.project_id.in_({r.project_id for r in requests}),
            UserRoleProject.user_id.in_({r.requester_id for r in requests}),
        )
    ).scalars()
    return {(m.user_id, m.project_id): m.role for m in memberships}


def _to_responses(
    db: Session, requests: List[ProjectRequest], reviewer: Optional[_Reviewer]
) -> List[RequestResponse]:
    current = _current_roles(db, requests)
    responses = []
    for request in requests:
        role_now = current.get((request.requester_id, request.project_id))
        responses.append(
            RequestResponse(
                id=request.id,
                project=ProjectSummary(
                    id=request.project.id, name=request.project.name
                ),
                requester=_person(request.requester),
                role=RoleSummary(uid=request.role.uid, name=request.role.name),
                role_permissions=sorted(_role_permissions(request.role)),
                current_role=(
                    RoleSummary(uid=role_now.uid, name=role_now.name)
                    if role_now
                    else None
                ),
                reason=request.reason,
                status=request.status,
                reviewer=_person(request.reviewer),
                review_note=request.review_note,
                reviewed_at=request.reviewed_at,
                created=request.created,
                can_decide=reviewer.can_decide(request) if reviewer else False,
            )
        )
    return responses


def _respond(db: Session, request_id: int, user: User) -> RequestResponse:
    db.expire_all()
    request = _load(db, request_id)
    return _to_responses(db, [request], _Reviewer(db, user))[0]


def _database_error(e: Exception) -> HTTPException:
    logger.exception(e)
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Internal database error",
    )


# Asking


@router.post("/", response_model=RequestResponse, status_code=status.HTTP_201_CREATED)
def create_request(
    params: RequestCreateParams,
    user: User = Depends(get_current_user),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Ask for a role in a project, to join it or to change the current one."""
    with session_factory() as db:
        project = db.get(Project, params.project_id)
        if project is None or project.is_archived:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Project not found"
            )
        role = db.execute(
            select(Role)
            .options(selectinload(Role.permissions))
            .where(Role.uid == params.role_uid, Role.scope == "project")
        ).scalar_one_or_none()
        if role is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Unknown project role",
            )

        membership = _membership(db, user.id, project.id)
        if membership is not None and _covers(membership.role, role):
            raise _conflict("You already have that access")

        pending = db.execute(
            select(ProjectRequest.id).where(
                ProjectRequest.project_id == project.id,
                ProjectRequest.requester_id == user.id,
                ProjectRequest.status == PENDING,
            )
        ).first()
        if pending is not None:
            raise _conflict("You already have a pending request for this project")

        request = ProjectRequest(
            project_id=project.id,
            requester_id=user.id,
            role_id=role.id,
            reason=params.reason,
        )
        db.add(request)
        try:
            db.commit()
        except exc.IntegrityError as e:
            # Another request for the same project was sent meanwhile
            db.rollback()
            raise _conflict(
                "You already have a pending request for this project"
            ) from e
        except exc.SQLAlchemyError as e:
            db.rollback()
            raise _database_error(e) from e

        return _respond(db, request.id, user)


@router.get("/mine", response_model=List[RequestResponse])
def list_my_requests(
    user: User = Depends(get_current_user),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """List the requests the current user made, newest first."""
    with session_factory() as db:
        requests = (
            db.execute(
                select(ProjectRequest)
                .options(*_load_options())
                .where(ProjectRequest.requester_id == user.id)
                .order_by(ProjectRequest.created.desc(), ProjectRequest.id.desc())
            )
            .scalars()
            .all()
        )
        return _to_responses(db, requests, None)


@router.post("/{request_id}/cancel", response_model=RequestResponse)
def cancel_request(
    request_id: int,
    user: User = Depends(get_current_user),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Withdraw a pending request. Only the person who made it can."""
    with session_factory() as db:
        request = _load(db, request_id)
        if request.requester_id != user.id:
            raise _request_not_found()
        if request.status != PENDING:
            raise _conflict("This request was already decided")

        request.status = "cancelled"
        db.commit()
        return _respond(db, request.id, user)


# Reviewing


@router.get("/", response_model=List[RequestResponse])
def list_requests_to_review(
    status_filter: Optional[RequestStatus] = Query(default=None, alias="status"),
    user: User = Depends(get_current_user),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """List the requests the current user can review, newest first.

    Instance reviewers and administrators see every request; project managers
    see the requests of the projects they manage. Anyone else gets an empty
    list.
    """
    with session_factory() as db:
        reviewer = _Reviewer(db, user)
        query = select(ProjectRequest).options(*_load_options())
        if not reviewer.everywhere:
            if not reviewer.managed:
                return []
            query = query.where(ProjectRequest.project_id.in_(reviewer.managed))
        if status_filter is not None:
            query = query.where(ProjectRequest.status == status_filter)

        requests = (
            db.execute(
                query.order_by(ProjectRequest.created.desc(), ProjectRequest.id.desc())
            )
            .scalars()
            .all()
        )
        return _to_responses(db, requests, reviewer)


def _load_for_decision(db: Session, request_id: int, user: User):
    request = _load(db, request_id)
    reviewer = _Reviewer(db, user)
    if not reviewer.reviews(request.project_id):
        raise _request_not_found()
    if request.status != PENDING:
        raise _conflict("This request was already decided")
    if request.requester_id == user.id:
        raise _conflict("You cannot decide your own request")
    return request, reviewer


def _close(request: ProjectRequest, new_status: str, user: User, note) -> None:
    request.status = new_status
    request.reviewer_id = user.id
    request.review_note = note
    request.reviewed_at = datetime.now()


@router.post("/{request_id}/approve", response_model=RequestResponse)
def approve_request(
    request_id: int,
    params: RequestDecisionParams,
    user: User = Depends(get_current_user),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Approve a request: the requester joins the project or changes role.

    If the requester already has a role that allows everything asked for, the
    request is closed as approved without changing it, so it never demotes.
    """
    with session_factory() as db:
        request, reviewer = _load_for_decision(db, request_id, user)
        if request.project.is_archived:
            raise _conflict("The project is archived")
        if not request.requester.is_active:
            raise _conflict("The requester's account is disabled")
        if not reviewer.can_give(request.role, request.project_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only an owner can change who owns the project",
            )

        membership = _membership(db, request.requester_id, request.project_id)
        if membership is None:
            db.add(
                UserRoleProject(
                    user_id=request.requester_id,
                    project_id=request.project_id,
                    role_id=request.role_id,
                )
            )
        elif not _covers(membership.role, request.role):
            membership.role_id = request.role_id

        _close(request, "approved", user, params.note)
        try:
            db.commit()
        except exc.SQLAlchemyError as e:
            db.rollback()
            raise _database_error(e) from e
        return _respond(db, request.id, user)


@router.post("/{request_id}/reject", response_model=RequestResponse)
def reject_request(
    request_id: int,
    params: RequestDecisionParams,
    user: User = Depends(get_current_user),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Reject a request, optionally saying why."""
    with session_factory() as db:
        request, _ = _load_for_decision(db, request_id, user)
        _close(request, "rejected", user, params.note)
        db.commit()
        return _respond(db, request.id, user)
