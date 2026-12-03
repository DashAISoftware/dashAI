import logging
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, status
from fastapi.exceptions import HTTPException
from kink import di, inject
from sqlalchemy import exc

from DashAI.back.api.api_v1.endpoints.notebook import (
    check_notebook_access,
    notebook_permission,
)
from DashAI.back.api.api_v1.schemas import converter_params as schemas
from DashAI.back.auth.dependencies import get_current_user
from DashAI.back.dependencies.database.models import Converter, User

if TYPE_CHECKING:
    from sqlalchemy.orm.session import sessionmaker

    from DashAI.back.dependencies.job_queues import BaseJobQueue

logger = logging.getLogger(__name__)
router = APIRouter()


def converter_permission(permission: str):
    """Build a dependency that checks ``permission`` on the path's converter.

    A converter belongs to a notebook, so the permission is checked in the
    notebook's project. Usage:
    ``dependencies=[Depends(converter_permission("notebooks.read"))]``.
    """

    def dependency(
        converter_id: int,
        user: User = Depends(get_current_user),
        session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    ) -> User:
        with session_factory() as db:
            converter = db.get(Converter, converter_id)
            if converter is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Converter not found",
                )
            check_notebook_access(
                db, user, converter.notebook_id, permission, "Converter"
            )
        return user

    return dependency


@router.post("/", status_code=status.HTTP_201_CREATED)
@inject
async def post_notebook_converter(
    params: schemas.ConverterParams,
    user: User = Depends(get_current_user),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Save a list of converters to apply to the notebook.

    Parameters
    ----------
    notebook_id : int
        ID of the notebook.
    converters : Dict[str, ConverterParams]
        A dictionary with the converters to apply to the notebook.
    user : User
        The current user, who needs ``notebooks.write`` in the notebook's
        project.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.

    Returns
    -------
    dict
        A dictionary with the ID of the converter list.

    Raises
    ------
    HTTPException
        If the notebook is not found or if there is an internal database error.
    """
    with session_factory() as db:
        check_notebook_access(db, user, params.notebook_id, "notebooks.write")
        try:
            converter_name = params.converter
            converter_parameters = params.parameters.serialize()

            converter = Converter(
                notebook_id=params.notebook_id,
                converter=converter_name,
                parameters=converter_parameters,
            )

            db.add(converter)
            db.commit()
            db.refresh(converter)

            return converter

        except exc.SQLAlchemyError as e:
            logger.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e


@router.get(
    "/{converter_id}",
    dependencies=[Depends(converter_permission("notebooks.read"))],
)
@inject
async def get_converter(
    converter_id: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Get a converter list from the database.

    Parameters
    ----------
    converter_id : int
        ID of the converter list.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.

    Returns
    -------
    Converter
        The converter list.

    Raises
    ------
    HTTPException
        If the converter list is not found or if there is an internal database error.
    """
    with session_factory() as db:
        try:
            return db.get(Converter, converter_id)

        except exc.SQLAlchemyError as e:
            logger.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e


@router.get(
    "/notebook/{notebook_id}",
    dependencies=[Depends(notebook_permission("notebooks.read"))],
)
@inject
async def get_converters_by_notebook(
    notebook_id: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Get a list of finished converters from the database by notebook ID.

    Parameters
    ----------
    notebook_id : int
        ID of the notebook.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.

    Returns
    -------
    List[Converter]
        A list of converter lists.

    Raises
    ------
    HTTPException
        If there is an internal database error.
    """
    from DashAI.back.core.enums.status import ConverterStatus

    with session_factory() as db:
        try:
            converters = (
                db.query(Converter)
                .filter(Converter.notebook_id == notebook_id)
                .filter(Converter.status == ConverterStatus.FINISHED)
                .all()
            )
            return converters

        except exc.SQLAlchemyError as e:
            logger.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e


@router.delete(
    "/{converter_id}",
    dependencies=[Depends(converter_permission("notebooks.write"))],
)
@inject
async def delete_converter(
    converter_id: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    job_queue: "BaseJobQueue" = Depends(lambda: di["job_queue"]),
):
    """Delete a converter and the converters and explorers made after it.

    The notebook's data is restored from its dataset and the earlier
    converters are enqueued again, so this needs ``notebooks.write``.
    """
    import shutil

    from DashAI.back.dependencies.database.models import Explorer
    from DashAI.back.job.converter_job import ConverterJob

    with session_factory() as db:
        try:
            converter = db.get(Converter, converter_id)
            notebook = converter.notebook

            previous_converters = (
                db.query(Converter)
                .filter(
                    Converter.notebook_id == converter.notebook_id,
                    Converter.created < converter.created,
                )
                .all()
            )

            next_converters = (
                db.query(Converter)
                .filter(
                    Converter.notebook_id == converter.notebook_id,
                    Converter.created >= converter.created,
                )
                .all()
            )

            next_explorers = (
                db.query(Explorer)
                .filter(
                    Explorer.notebook_id == converter.notebook_id,
                    Explorer.created >= converter.created,
                )
                .all()
            )

            # Replace dataset from notebook with the original dataset
            shutil.copytree(
                notebook.dataset.file_path,
                notebook.file_path,
                dirs_exist_ok=True,
            )
            # copytree preserves the source mtime, which may predate the API
            # cache entry. Touch data.arrow so the cache invalidation detects
            # the change even when no previous converters are re-run.
            import os
            import time

            arrow_path = os.path.join(notebook.file_path, "dataset", "data.arrow")
            if os.path.exists(arrow_path):
                now = time.time()
                os.utime(arrow_path, (now, now))

            # Enqueue all previous converters
            job_ids = []
            for converter in previous_converters:
                job = ConverterJob(converter_id=converter.id)
                enqueued = job_queue.put(job)
                job_ids.append(enqueued.id)

            # Delete all the converters after the current one
            for converter in next_converters:
                db.delete(converter)

            # Delete all the explorers after the current converter
            for explorer in next_explorers:
                db.delete(explorer)

            # Delete the current converter
            db.delete(converter)
            db.commit()

            last_job_id = job_ids[-1] if job_ids else None
            return {"jobId": last_job_id}

        except exc.SQLAlchemyError as e:
            logger.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e
