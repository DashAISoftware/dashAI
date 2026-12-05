"""Job endpoints: enqueue jobs and follow or cancel them.

Each user sees, follows and cancels only the jobs they enqueued. The queue is
one for the whole instance, so seeing and cancelling every job belongs to the
instance administrators (``instance.manage``), as do the jobs enqueued before
owners were recorded. Another user's job answers 404, as if it did not exist.
"""

import asyncio
import json
import logging
from contextlib import suppress
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Optional

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.exceptions import HTTPException
from kink import di, inject
from streaming_form_data import StreamingFormDataParser
from streaming_form_data.targets import FileTarget, ValueTarget
from streaming_form_data.validators import MaxSizeValidator

from DashAI.back.auth.dependencies import get_current_user, get_user_permissions
from DashAI.back.auth.job_access import ALLOWED_JOB_TYPES, check_job_access
from DashAI.back.dependencies.database.models import User
from DashAI.back.dependencies.job_queues.base_job_queue import JobQueueError
from DashAI.back.job.base_job import JobError

if TYPE_CHECKING:
    from sqlalchemy.orm import sessionmaker

    from DashAI.back.dependencies.job_queues import BaseJobQueue
    from DashAI.back.dependencies.registry import ComponentRegistry


logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

router = APIRouter()


# Kwargs only the server may set: they point at files on the server's disk,
# which jobs read and delete. A client could otherwise send any path
SERVER_ONLY_KWARGS = ("file_path", "temp_dir", "filename", "n_sample")
# Marks a manual input as a file the server saved; only the server writes it
IMAGE_FILE_MARKER = "__image_file__"


def _has_image_file_marker(value) -> bool:
    if isinstance(value, dict):
        return IMAGE_FILE_MARKER in value or any(
            _has_image_file_marker(v) for v in value.values()
        )
    if isinstance(value, list):
        return any(_has_image_file_marker(v) for v in value)
    return False


def _client_kwargs(kwargs_str: str) -> dict:
    """Parse the client's kwargs, keeping out what only the server may set.

    Answers 422 if the kwargs are not an object or carry the image file
    marker; drops the server-only kwargs, which the server sets afterwards
    when a file is uploaded.

    The kwargs nested under a ``kwargs`` key are merged over the rest here,
    as ``BaseJob`` does, so the access check and the filter see what the job
    will run with: otherwise a nested id or path would replace a checked one.
    """
    kwargs = json.loads(kwargs_str)
    if not isinstance(kwargs, dict):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="kwargs must be an object",
        )
    nested = kwargs.pop("kwargs", {})
    if not isinstance(nested, dict):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="kwargs must be an object",
        )
    kwargs = {**kwargs, **nested}
    if _has_image_file_marker(kwargs):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid kwargs",
        )
    for key in SERVER_ONLY_KWARGS:
        kwargs.pop(key, None)
    return kwargs


def _sees_every_job(user: User) -> bool:
    return "instance.manage" in get_user_permissions(user)


def _owner_filter(user: User) -> Optional[int]:
    """The owner to list jobs for: None (every job) for administrators."""
    return None if _sees_every_job(user) else user.id


def _job_not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")


def _check_owns(job_queue: "BaseJobQueue", job_id: str, user: User) -> None:
    """Answer 404 unless the job exists and the user may act on it."""
    if _sees_every_job(user):
        return
    try:
        owner = job_queue.owner_of(job_id)
    except JobQueueError as e:
        raise _job_not_found() from e
    if owner != user.id:
        raise _job_not_found()


@router.get("/is_empty")
@inject
async def is_queue_empty(
    job_queue: "BaseJobQueue" = Depends(lambda: di["job_queue"]),
):
    """
    Check if the job queue is empty.
    """
    try:
        logger.debug("Checking if job queue is empty")
        is_empty = job_queue.is_empty()
        logger.debug(f"Queue empty status: {is_empty}")
        return {"is_empty": is_empty}
    except Exception as e:
        logger.exception(f"Error checking if queue is empty: {e}")
        return {"is_empty": True, "error": str(e)}


@router.get("/changes")
@inject
async def get_job_changes(
    since: str = Query(
        default="1970-01-01 00:00:00.000000",
        description="UTC ISO8601 or 'YYYY-MM-DD HH:MM:SS[.ffffff]'",
    ),
    job_queue: "BaseJobQueue" = Depends(lambda: di["job_queue"]),
    user: User = Depends(get_current_user),
):
    """
    Get jobs that have changed since the given timestamp (UTC).
    """
    from urllib.parse import unquote_plus

    try:
        since_decoded = unquote_plus(since)

        _now = datetime.now(timezone.utc)
        current_time = _now.strftime(
            f"%Y-%m-%d %H:%M:%S.{_now.microsecond // 1000:03d}"
        )

        jobs = job_queue.changes_since(since_decoded, _owner_filter(user))

        is_queue_empty = job_queue.is_empty()
        recently_completed = any(
            j.get("status") in ("finished", "error", "cancelled", "killed")
            for j in jobs
        )

        return {
            "jobs": jobs,
            "cursor": current_time,
            "server_now": current_time,
            "queue_empty": is_queue_empty,
            "recently_completed": recently_completed,
        }
    except Exception as e:
        logger.exception(f"Error retrieving job changes: {e}")
        _now = datetime.now(timezone.utc)
        current_time = _now.strftime(
            f"%Y-%m-%d %H:%M:%S.{_now.microsecond // 1000:03d}"
        )
        return {
            "jobs": [],
            "cursor": current_time,
            "server_now": current_time,
            "queue_empty": True,
            "recently_completed": False,
            "error": str(e),
        }


@router.get("/status/{task_id}")
@inject
async def get_job_status(
    task_id: str,
    job_queue: "BaseJobQueue" = Depends(lambda: di["job_queue"]),
    user: User = Depends(get_current_user),
):
    """Get status of a specific job."""
    _check_owns(job_queue, task_id, user)
    try:
        return job_queue.status(task_id)
    except JobQueueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e


@router.get("/{job_id}")
@inject
async def get_job(
    job_id: str,
    job_queue: "BaseJobQueue" = Depends(lambda: di["job_queue"]),
    user: User = Depends(get_current_user),
):
    """Return the selected job from the job queue."""
    _check_owns(job_queue, job_id, user)
    try:
        return job_queue.peek(job_id)
    except JobQueueError as e:
        logger.exception(e)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Job not found"
        ) from e


@router.get("/")
@inject
async def get_jobs(
    job_queue: "BaseJobQueue" = Depends(lambda: di["job_queue"]),
    user: User = Depends(get_current_user),
):
    """
    Get the user's jobs from the queue (every job for administrators).
    """
    try:
        return job_queue.to_list(_owner_filter(user))
    except Exception as e:
        logger.exception(f"Error retrieving jobs: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve jobs: {str(e)}",
        ) from e


@router.get("/{job_id}/details")
@inject
async def get_job_details(
    job_id: str,
    job_queue: "BaseJobQueue" = Depends(lambda: di["job_queue"]),
    user: User = Depends(get_current_user),
):
    """
    Get detailed information about a job, including its associated entity.
    """
    from DashAI.back.dependencies.database.utils import find_entity_by_huey_id

    _check_owns(job_queue, job_id, user)

    try:
        entity_info = find_entity_by_huey_id(job_id)
        if not entity_info:
            return {"id": job_id, "no_entity": True}

        task_info = job_queue.status(job_id)
        entity_info.update(task_info)

        return entity_info
    except JobQueueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error retrieving job details: {str(e)}",
        ) from e


@router.post("/", status_code=status.HTTP_201_CREATED)
@inject
async def enqueue_job(
    request: Request,
    component_registry: "ComponentRegistry" = Depends(lambda: di["component_registry"]),
    job_queue: "BaseJobQueue" = Depends(lambda: di["job_queue"]),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    user: User = Depends(get_current_user),
):
    """Create a runner job and put it in the job queue.

    Only the job types the app uses are accepted, and each one needs the
    user's permission on the project of the object it works on.
    """
    import os
    import tempfile

    try:
        logger.debug("Starting job enqueue process")
        MAX_FILE_SIZE = 4 * 1024**3  # 4GB
        content_type = request.headers.get("content-type", "")
        logger.debug(f"Request content type: {content_type}")

        # parse multipart/form-data with file
        if "multipart/form-data" in content_type and "filename" in request.headers:
            filename = request.headers.get("filename", "uploaded_file")
            temp_dir = tempfile.mkdtemp()
            file_path = os.path.join(temp_dir, filename)

            parser = StreamingFormDataParser(headers=request.headers)
            parser.register(
                "file", FileTarget(file_path, validator=MaxSizeValidator(MAX_FILE_SIZE))
            )
            job_type_target = ValueTarget()
            kwargs_target = ValueTarget()
            n_sample_target = ValueTarget()
            parser.register("job_type", job_type_target)
            parser.register("kwargs", kwargs_target)
            parser.register("n_sample", n_sample_target)

            async for chunk in request.stream():
                parser.data_received(chunk)

            job_type = job_type_target.value.decode() if job_type_target.value else None
            kwargs_str = kwargs_target.value.decode() if kwargs_target.value else None
            n_sample = (
                int(n_sample_target.value.decode()) if n_sample_target.value else None
            )

            if not job_type or not kwargs_str:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Missing job_type or kwargs",
                )

            kwargs = _client_kwargs(kwargs_str)
            kwargs.update(
                file_path=file_path,
                temp_dir=temp_dir,
                filename=filename,
                n_sample=n_sample,
            )

        # parse regular form data
        else:
            form = await request.form()
            job_type = form.get("job_type")
            kwargs_str = form.get("kwargs")

            if not job_type or not kwargs_str:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Missing job_type or kwargs",
                )

            kwargs = _client_kwargs(kwargs_str)

            # Handle image files for manual predictions
            import re

            manual_input = kwargs.get("manual_input_data")
            if manual_input and isinstance(manual_input, list):
                file_key_regex = re.compile(r"^file_(\d+)_(.+)$")
                temp_dir = tempfile.mkdtemp()
                for field_name in form:
                    upload = form[field_name]
                    if not hasattr(upload, "read"):
                        continue
                    match = file_key_regex.match(field_name)
                    if not match:
                        continue
                    row_idx = int(match.group(1))
                    col_name = match.group(2)
                    if row_idx < 0 or row_idx >= len(manual_input):
                        continue
                    if manual_input[row_idx].get(col_name) != field_name:
                        continue
                    file_bytes = await upload.read()
                    file_path = os.path.join(temp_dir, f"{row_idx}_{col_name}")
                    with open(file_path, "wb") as f:
                        f.write(file_bytes)
                    manual_input[row_idx][col_name] = {IMAGE_FILE_MARKER: file_path}

        if job_type not in ALLOWED_JOB_TYPES:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Unknown job type",
            )
        with session_factory() as db:
            check_job_access(db, user, job_type, kwargs)

        # instantiate job with only primitive args
        JobClass = component_registry[job_type]["class"]
        job = JobClass(**kwargs)

        # mark delivered
        try:
            job.set_status_as_delivered()
        except JobError as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Job not delivered",
            ) from e

        # enqueue
        try:
            job_id = job_queue.put(job).id
            return {"id": job_id}
        except JobQueueError as e:
            with suppress(Exception):
                job.set_status_as_error()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Job not enqueued: {str(e)}",
            ) from e
        except Exception as e:
            with suppress(Exception):
                job.set_status_as_error()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Unexpected error: {str(e)}",
            ) from e
    except Exception as e:
        logging.exception(f"Uncaught error in enqueue_job: {e}")
        raise


@router.delete("/all")
@inject
async def cancel_all_jobs(
    job_queue: "BaseJobQueue" = Depends(lambda: di["job_queue"]),
    user: User = Depends(get_current_user),
):
    """Cancel the user's jobs (both queued and running); every job of the
    instance for administrators.

    Queued jobs are cancelled first. Cancelling the running job frees the
    consumer, which would otherwise start the next queued job before the loop
    reaches it.

    Parameters
    ----------
    job_queue : BaseJobQueue
        The job queue, injected.
    user : User
        The current user, injected.

    Returns
    -------
    dict
        ``{"cancelled": n}`` with the number of jobs cancelled.

    Raises
    ------
    HTTPException
        500 if listing or cancelling the jobs fails.
    """
    try:
        all_jobs = sorted(
            job_queue.to_list(_owner_filter(user)),
            key=lambda j: j.get("status") != "not_started",
        )
        cancelled = 0
        for job_info in all_jobs:
            job_id = job_info.get("id")
            if not job_id:
                continue
            job_status = job_info.get("status", "")
            if job_status in ("finished", "error", "cancelled", "killed", "deleted"):
                continue
            if await asyncio.to_thread(job_queue.cancel, job_id):
                cancelled += 1
        return {"cancelled": cancelled}
    except Exception as e:
        logging.exception(e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error canceling all jobs: {str(e)}",
        ) from e


@router.delete("/{job_id}")
@inject
async def cancel_job(
    job_id: str,
    job_queue: "BaseJobQueue" = Depends(lambda: di["job_queue"]),
    user: User = Depends(get_current_user),
):
    """Cancel the job with id job_id (queued or running)."""
    _check_owns(job_queue, job_id, user)
    try:
        # cancel() may call _await_exit which busy-waits up to 30 s on POSIX;
        # run it in a thread so the event loop stays responsive (fix #5).
        success = await asyncio.to_thread(job_queue.cancel, job_id)
        if success:
            return Response(status_code=status.HTTP_204_NO_CONTENT)
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Job not found"
            )
    except HTTPException:
        raise
    except Exception as e:
        logging.exception(e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error canceling job: {str(e)}",
        ) from e


@router.patch("/")
async def update_job():
    """Placeholder for job update."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="Method not implemented"
    )
