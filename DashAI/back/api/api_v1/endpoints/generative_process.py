import logging
from typing import TYPE_CHECKING, Any, Dict

from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.responses import FileResponse
from kink import di
from sqlalchemy import exc, or_, select
from starlette.datastructures import UploadFile
from typing_extensions import Annotated

from DashAI.back.api.api_v1.endpoints.generative_session import (
    check_generative_session_access,
    generative_session_permission,
)
from DashAI.back.auth.dependencies import get_current_user
from DashAI.back.dependencies.database.models import (
    GenerativeProcess,
    GenerativeSession,
    ProcessData,
    User,
)
from DashAI.back.models.RAG.RAG_constants import RAG_PARAM_DOCUMENTS

if TYPE_CHECKING:
    from sqlalchemy.orm import Session, sessionmaker

    from DashAI.back.dependencies.registry import ComponentRegistry
    from DashAI.back.tasks.base_generative_task import BaseGenerativeTask

router = APIRouter()
log = logging.getLogger(__name__)


def check_process_access(
    db: "Session", user: User, process_id: int, permission: str
) -> GenerativeProcess:
    """Return the process if the user has ``permission`` in its session's project.

    Raises
    ------
    HTTPException
        404 if the process does not exist or is in a project the user cannot
        enter; 403 if the user lacks the permission, or the session has no
        project and the user is not an administrator.
    """
    process = db.get(GenerativeProcess, process_id)
    if process is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Generative process not found",
        )
    check_generative_session_access(
        db, user, process.session_id, permission, "Generative process"
    )
    return process


def process_permission(permission: str):
    """Build a dependency that checks ``permission`` on the path's process."""

    def dependency(
        process_id: int,
        user: User = Depends(get_current_user),
        session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    ) -> User:
        with session_factory() as db:
            check_process_access(db, user, process_id, permission)
        return user

    return dependency


#: Only RAG sessions require documents before they can answer.
_RAG_TASK_NAME = "RAGTask"


@router.post("/", status_code=status.HTTP_201_CREATED)
async def upload_generative_process(
    request: Request,
    session_id: Annotated[int, Form(...)],
    user: User = Depends(get_current_user),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    config: Dict[str, Any] = Depends(lambda: di["config"]),
):
    """Create a new generative process: a message sent to a session.

    The user needs ``generative.execute`` in the session's project.

    Parameters
    ----------
    request : Request
        The incoming HTTP request containing form data and files.
    session_id : int
        The ID of the generative session to which this process belongs.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.
    config : Dict[str, Any]
        A dictionary containing configuration settings, including the path for images.

    Returns
    -------
    dict
        A dictionary with the new generative session on the database
        and the input/output data.

    Raises
    ------
    HTTPException
        If there's an internal database error or if the session ID does not exist.
    """
    form = await request.form()
    input_items = []

    # Filter and sort only indexed keys like 'text_0', 'file_1'
    indexed_keys = [key for key in form if "_" in key and key.split("_")[1].isdigit()]
    for key in sorted(indexed_keys, key=lambda x: int(x.split("_")[1])):
        value = form[key]
        if isinstance(value, UploadFile):
            content = await value.read()
            input_items.append(content)  # raw image bytes
        else:
            input_items.append(str(value))  # text string

    with session_factory() as db:
        try:
            session = check_generative_session_access(
                db, user, session_id, "generative.execute"
            )

            # A RAG session is created empty and gains documents as they are
            # uploaded. Answer synchronously here rather than letting the job
            # fail deep inside the retriever, fitting an index over no text.
            if session.task_name == _RAG_TASK_NAME and not (
                (session.parameters or {}).get(RAG_PARAM_DOCUMENTS) or []
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        "Add at least one document to this session before "
                        "sending a message."
                    ),
                )

            task: "BaseGenerativeTask" = di["component_registry"][session.task_name][
                "class"
            ]()

            process = GenerativeProcess(
                session_id=session_id,
            )
            db.add(process)
            db.commit()
            db.refresh(process)

            processed_input = task.prepare_input_for_database(
                input_items, images_path=config["IMAGES_PATH"]
            )

            processed_data = []
            for data in processed_input:
                input_data = ProcessData(
                    data=data[0],
                    data_type=data[1],
                    is_input=True,
                    process_id=process.id,
                )
                processed_data.append(input_data)
            db.add_all(processed_data)
            db.commit()
            db.refresh(process)

            process = process.__dict__

            process["input"] = task.process_input_from_database(process["input"])

            return process
        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e


@router.get(
    "/{process_id}",
    status_code=status.HTTP_200_OK,
    response_model=None,
    dependencies=[Depends(process_permission("generative.read"))],
)
async def get_generative_process(
    process_id: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    component_registry: "ComponentRegistry" = Depends(lambda: di["component_registry"]),
):
    """Get a generative process by its session ID.

    Parameters
    ----------
    process_id : str
        The ID of the generative process to retrieve.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.

    Returns
    -------
    dict
        A dictionary with the generative process data.

    Raises
    ------
    HTTPException
        If the generative process is not found or if there's an internal database error.
    """
    with session_factory() as db:
        try:
            process = db.query(GenerativeProcess).filter_by(id=process_id).all()
            if not process:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Generative process with ID {process_id} does not exist.",
                )
            generative_session: GenerativeSession = db.get(
                GenerativeSession, process[0].session_id
            )

            task: "BaseGenerativeTask" = component_registry[
                generative_session.task_name
            ]["class"]()

            process = [p.__dict__ for p in process]

            process = [
                {
                    **p,
                    "input": task.process_input_from_database(p["input"]),
                    "output": task.process_output_from_database(p["output"]),
                }
                for p in process
            ]

            return process[0]
        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e


# Deleting a message needs generative.delete, which collaborators lack, so
# the history of a chat stays as it was written
@router.delete(
    "/{process_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    dependencies=[Depends(process_permission("generative.delete"))],
)
async def delete_generative_process(
    process_id: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Delete a generative process by its ID.

    Parameters
    ----------
    process_id : str
        The ID of the generative process to delete.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.

    Returns
    -------
    None

    Raises
    ------
    HTTPException
        If the generative process is not found or if there's an internal database error.
    """
    with session_factory() as db:
        try:
            process = db.query(GenerativeProcess).filter_by(id=process_id).first()
            if not process:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Generative process with ID {process_id} does not exist.",
                )
            # Delete all associated input and output data
            db.query(ProcessData).filter_by(process_id=process.id).delete()
            # Delete the generative process itself
            db.delete(process)
            # Commit the changes to the database
            db.commit()
        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e


@router.get(
    "/session/{session_id}",
    status_code=status.HTTP_200_OK,
    response_model=None,
    dependencies=[Depends(generative_session_permission("generative.read"))],
)
async def get_generative_process_by_session_id(
    session_id: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    component_registry: "ComponentRegistry" = Depends(lambda: di["component_registry"]),
):
    """Get a generative process by its session ID.

    Parameters
    ----------
    session_id : str
        The ID of the generative process to retrieve.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.

    Returns
    -------
    dict
        A dictionary with the generative process data.

    Raises
    ------
    HTTPException
        If the generative process is not found or if there's an internal database error.
    """

    with session_factory() as db:
        try:
            process = db.query(GenerativeProcess).filter_by(session_id=session_id).all()
            generative_session: GenerativeSession = db.get(
                GenerativeSession, session_id
            )

            task: "BaseGenerativeTask" = component_registry[
                generative_session.task_name
            ]["class"]()

            process = [p.__dict__ for p in process]

            process = [
                {
                    **p,
                    "input": task.process_input_from_database(p["input"]),
                    "output": task.process_output_from_database(p["output"]),
                }
                for p in process
            ]

            return process
        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e


@router.get("/file/{filename}", status_code=200, response_model=None)
async def get_generative_file(
    filename: str,
    user: User = Depends(get_current_user),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    config: Dict[str, Any] = Depends(lambda: di["config"]),
):
    """Serve a generated media file with an auto-detected mime type.

    Files are inputs and outputs of processes, so the user needs
    ``generative.read`` in the project of a session that holds the file.

    Handles every modality produced by generative tasks (image, audio,
    video) by resolving the file under ``IMAGES_PATH`` and returning it
    with the mime type guessed from its extension. Falls back to
    ``application/octet-stream`` when the extension is unknown.

    Parameters
    ----------
    filename : str
        The relative path or filename of the file to retrieve inside
        ``IMAGES_PATH``.
    config : Dict[str, Any]
        Application configuration container; must expose
        ``IMAGES_PATH`` (injected via ``kink``).

    Returns
    -------
    FileResponse
        The file served with a guessed mime type.

    Raises
    ------
    HTTPException
        404 if no file exists at the resolved path, or if it resolves outside
        ``IMAGES_PATH``.
    """
    import mimetypes
    import os

    images_path = os.path.realpath(config["IMAGES_PATH"])
    # On Windows the name may carry "..\" or a whole absolute path, and
    # os.path.join drops IMAGES_PATH for an absolute one: only files that end
    # up inside the folder are served
    file_path = os.path.realpath(os.path.join(images_path, filename))
    inside = (
        os.path.normcase(os.path.commonpath([images_path, file_path]))
        == os.path.normcase(images_path)
        and file_path != images_path
    )

    if not inside or not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="File not found")

    with session_factory() as db:
        _check_file_access(db, user, os.path.basename(file_path))

    media_type, _ = mimetypes.guess_type(file_path)
    return FileResponse(file_path, media_type=media_type or "application/octet-stream")


def _check_file_access(db: "Session", user: User, filename: str) -> None:
    """Check ``generative.read`` on a session whose processes hold the file.

    Process data stores either the file name or its full path, so both are
    matched. A file no process holds, or held only in projects the user
    cannot enter, looks missing.

    Raises
    ------
    HTTPException
        404 if no process the user can see holds the file; 403 if the user
        sees it but lacks the permission.
    """
    candidates = db.execute(
        select(GenerativeProcess.session_id)
        .join(ProcessData, ProcessData.process_id == GenerativeProcess.id)
        .where(
            or_(
                ProcessData.data == filename,
                ProcessData.data.endswith("/" + filename, autoescape=True),
                ProcessData.data.endswith("\\" + filename, autoescape=True),
            )
        )
        .distinct()
    ).scalars()

    denied = None
    for session_id in candidates:
        try:
            check_generative_session_access(
                db, user, session_id, "generative.read", "File"
            )
            return
        except HTTPException as e:
            # A 403 says more than a 404, so it is the one reported
            if denied is None or e.status_code == status.HTTP_403_FORBIDDEN:
                denied = e
    raise denied or HTTPException(status_code=404, detail="File not found")
