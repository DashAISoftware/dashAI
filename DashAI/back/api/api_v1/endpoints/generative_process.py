import asyncio
import logging
from typing import TYPE_CHECKING, Any, Dict

from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.responses import FileResponse
from kink import di
from sqlalchemy import exc
from starlette.datastructures import UploadFile
from typing_extensions import Annotated

from DashAI.back.core.enums.status import RunStatus
from DashAI.back.dependencies.database.models import (
    GenerativeProcess,
    GenerativeSession,
    ProcessData,
)
from DashAI.back.services.workflows import WorkflowSessionError, session_service_for

if TYPE_CHECKING:
    from sqlalchemy.orm import sessionmaker

    from DashAI.back.dependencies.job_queues.base_job_queue import BaseJobQueue
    from DashAI.back.dependencies.registry import ComponentRegistry
    from DashAI.back.tasks.base_generative_task import BaseGenerativeTask

router = APIRouter()
log = logging.getLogger(__name__)

_TURN_JOB_TYPES = ("GenerativeJob", "RAGJob")
_ENDED_STATUSES = (RunStatus.FINISHED, RunStatus.ERROR, RunStatus.CANCELLED)


@router.post("/", status_code=status.HTTP_201_CREATED)
async def upload_generative_process(
    request: Request,
    session_id: Annotated[int, Form(...)],
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    config: Dict[str, Any] = Depends(lambda: di["config"]),
):
    """Create a new generative session.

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
            session = db.query(GenerativeSession).filter_by(id=session_id).first()
            if not session:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Session with ID {session_id} does not exist.",
                )

            try:
                session_service_for(
                    session.workflow_name,
                    db,
                    di["component_registry"],
                    di["job_queue"],
                ).check_ready(session)
            except WorkflowSessionError as e:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=str(e),
                ) from e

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


@router.get("/{process_id}", status_code=status.HTTP_200_OK, response_model=None)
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


@router.delete(
    "/{process_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None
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


@router.post("/{process_id}/retry", status_code=status.HTTP_200_OK, response_model=None)
async def retry_generative_process(
    process_id: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    component_registry: "ComponentRegistry" = Depends(lambda: di["component_registry"]),
):
    """Reset a failed or cancelled turn so it can run again with the same input.

    The turn keeps its id, its place in the conversation and its input, so a
    turn with files does not need them uploaded again. Its error detail is
    removed and it goes back to not started; the caller enqueues its job, as
    for a new turn.

    Parameters
    ----------
    process_id : int
        The ID of the failed or cancelled generative process.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
    component_registry : ComponentRegistry
        Resolves the session's task, to answer as the GET endpoint does.

    Returns
    -------
    dict
        The reset generative process, as ``GET /{process_id}`` returns it.

    Raises
    ------
    HTTPException
        404 if the process does not exist, 409 if it has neither failed nor
        been cancelled, 500 on an internal database error.
    """
    with session_factory() as db:
        try:
            process = db.get(GenerativeProcess, process_id)
            if not process:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Generative process with ID {process_id} does not exist.",
                )
            if process.status not in (RunStatus.ERROR, RunStatus.CANCELLED):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        "Only a failed or cancelled generative process can be retried."
                    ),
                )
            db.query(ProcessData).filter_by(
                process_id=process.id, is_input=False
            ).delete()
            process.status = RunStatus.NOT_STARTED
            process.delivery_time = None
            process.start_time = None
            process.end_time = None
            process.progress = None
            process.generation_metadata = None
            db.commit()
        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e

    return await get_generative_process(process_id, session_factory, component_registry)


@router.post(
    "/{process_id}/cancel", status_code=status.HTTP_202_ACCEPTED, response_model=None
)
async def cancel_generative_process(
    process_id: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    component_registry: "ComponentRegistry" = Depends(lambda: di["component_registry"]),
    job_queue: "BaseJobQueue" = Depends(lambda: di["job_queue"]),
):
    """Stop a turn that is waiting or generating.

    The turn's job is cancelled through the job queue. A text reply of an
    inference session stops at its next token, and its worker and loaded
    model are kept; any other turn has its worker killed. A turn whose job is
    gone is marked cancelled at once. The turn ends cancelled: it keeps its
    input, drops its reply and can be retried. The stop may finish after this
    returns, so the caller polls the turn until it is cancelled.

    Parameters
    ----------
    process_id : int
        The ID of the generative process to stop.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
    component_registry : ComponentRegistry
        Resolves the session's task, to answer as the GET endpoint does.
    job_queue : BaseJobQueue
        The queue that runs the turn's job.

    Returns
    -------
    dict
        The generative process, as ``GET /{process_id}`` returns it.

    Raises
    ------
    HTTPException
        404 if the process does not exist, 409 if it already ended, 500 on an
        internal database error.
    """
    with session_factory() as db:
        try:
            process = db.get(GenerativeProcess, process_id)
        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e
        if not process:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Generative process with ID {process_id} does not exist.",
            )
        if process.status in _ENDED_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Only a generative process that has not ended can be stopped.",
            )

    job_id = await asyncio.to_thread(
        job_queue.find_live_job, _TURN_JOB_TYPES, generative_process_id=process_id
    )
    cancelled = job_id is not None and await asyncio.to_thread(job_queue.cancel, job_id)
    if not cancelled:
        with session_factory() as db:
            try:
                process = db.get(GenerativeProcess, process_id)
                if process is not None and process.status not in _ENDED_STATUSES:
                    process.set_status_as_cancelled()
                    process.set_progress(None)
                    db.commit()
            except exc.SQLAlchemyError as e:
                log.exception(e)
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Internal database error",
                ) from e

    return await get_generative_process(process_id, session_factory, component_registry)


@router.get(
    "/session/{session_id}", status_code=status.HTTP_200_OK, response_model=None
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
            if generative_session is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Generative session {session_id} does not exist in DB.",
                )

            try:
                task: "BaseGenerativeTask" = component_registry[
                    generative_session.task_name
                ]["class"]()
            except KeyError as e:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=(
                        f"Task '{generative_session.task_name}' is not registered"
                        " in the component registry."
                    ),
                ) from e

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
    config: Dict[str, Any] = Depends(lambda: di["config"]),
):
    """Serve a generated media file with an auto-detected mime type.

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
        404 if no file exists at the resolved path.
    """
    import mimetypes
    import os

    file_path = os.path.join(config["IMAGES_PATH"], filename)

    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="File not found")

    media_type, _ = mimetypes.guess_type(file_path)
    return FileResponse(file_path, media_type=media_type or "application/octet-stream")
