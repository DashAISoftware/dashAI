"""Folders grouping datasets in the sidebar.

A folder belongs to the project it was created in, like a dataset. Folders
without a project are universal: every project lists them, and only
administrators rename or delete them. Creating, renaming and deleting a
folder needs ``datasets.write``: deleting one only ungroups its datasets.
"""

import logging
from typing import TYPE_CHECKING, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status

if TYPE_CHECKING:
    from sqlalchemy.orm import Session, sessionmaker
from kink import di, inject
from sqlalchemy import exc, select

from DashAI.back.api.api_v1.schemas.folders_params import (
    Folder as FolderSchema,
)
from DashAI.back.api.api_v1.schemas.folders_params import (
    FolderCreateParams,
    FolderUpdateParams,
)
from DashAI.back.auth.dependencies import (
    ProjectAccess,
    check_project_permission,
    get_current_user,
    require_project_permission,
    resolve_project_access,
)
from DashAI.back.dependencies.database.models import Folder, User

logger = logging.getLogger(__name__)

router = APIRouter()


def _forbidden() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to perform this action",
    )


def check_folder_access(db: "Session", user: User, folder_id: int) -> Folder:
    """Return the folder if the user may change it.

    Raises
    ------
    HTTPException
        404 if the folder does not exist or is in a project the user cannot
        enter; 403 if the user lacks ``datasets.write``, or the folder is
        universal and the user is not an administrator.
    """
    folder = db.get(Folder, folder_id)
    if folder is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Folder not found"
        )
    check_project_permission(db, user, folder.project_id, "datasets.write", "Folder")
    return folder


def _name_taken(
    db: "Session", name: str, project_id: Optional[int], folder_id: int = None
) -> bool:
    """Whether the sidebar of the project already shows a folder with the name.

    That is a folder of the project or a universal one, which every project
    lists too.
    """
    query = select(Folder.id).where(
        Folder.name == name,
        Folder.project_id.is_(None)
        if project_id is None
        else (Folder.project_id == project_id) | Folder.project_id.is_(None),
    )
    if folder_id is not None:
        query = query.where(Folder.id != folder_id)
    return db.execute(query).scalar() is not None


@router.get("/", response_model=List[FolderSchema])
@inject
async def get_folders(
    project_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Retrieve the folders ordered by name.

    Universal folders are always listed. With ``project_id``, the folders of
    that project are listed too, which needs ``datasets.read`` inside it, as
    the dataset list does.
    """
    with session_factory() as db:
        if project_id is not None:
            access = resolve_project_access(db, user, project_id)
            if access is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Project not found",
                )
            if "datasets.read" not in access.permissions:
                raise _forbidden()
        try:
            folders = (
                db.query(Folder)
                .filter(Folder.project_id.is_(None) | (Folder.project_id == project_id))
                .order_by(Folder.name)
                .all()
            )
        except exc.SQLAlchemyError as e:
            logger.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e
    return folders


@router.post("/", response_model=FolderSchema, status_code=status.HTTP_201_CREATED)
@inject
async def create_folder(
    params: FolderCreateParams,
    access: ProjectAccess = Depends(require_project_permission("datasets.write")),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Create a folder in the project given in the ``project_id`` query parameter."""
    if not params.name or not params.name.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Folder name cannot be empty",
        )
    name = params.name.strip()
    with session_factory() as db:
        try:
            if _name_taken(db, name, access.project.id):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"A folder with the name '{params.name}' already exists",
                )
            folder = Folder(name=name, project_id=access.project.id)
            db.add(folder)
            db.commit()
            db.refresh(folder)
            return folder
        except HTTPException:
            raise
        except exc.IntegrityError as e:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"A folder with the name '{params.name}' already exists",
            ) from e
        except exc.SQLAlchemyError as e:
            db.rollback()
            logger.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e


@router.patch("/{folder_id}", response_model=FolderSchema)
@inject
async def update_folder(
    folder_id: int,
    params: FolderUpdateParams,
    user: User = Depends(get_current_user),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Rename a folder."""
    if not params.name or not params.name.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Folder name cannot be empty",
        )
    with session_factory() as db:
        folder = check_folder_access(db, user, folder_id)
        new_name = params.name.strip()
        if new_name == folder.name:
            return folder
        if _name_taken(db, new_name, folder.project_id, folder_id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Folder name already exists",
            )
        folder.name = new_name
        try:
            db.commit()
            db.refresh(folder)
            return folder
        except exc.IntegrityError as e:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Folder name already exists",
            ) from e
        except exc.SQLAlchemyError as e:
            db.rollback()
            logger.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e


@router.delete("/{folder_id}", status_code=status.HTTP_204_NO_CONTENT)
@inject
async def delete_folder(
    folder_id: int,
    user: User = Depends(get_current_user),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Delete a folder. Datasets in the folder are moved to no folder (SET NULL)."""
    with session_factory() as db:
        folder = check_folder_access(db, user, folder_id)
        try:
            for dataset in folder.datasets:
                dataset.folder_id = None
            db.delete(folder)
            db.commit()
        except exc.SQLAlchemyError as e:
            db.rollback()
            logger.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e
