import asyncio
import logging
from contextlib import suppress
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.exceptions import HTTPException
from kink import di, inject
from streaming_form_data import StreamingFormDataParser
from streaming_form_data.targets import FileTarget, ValueTarget
from streaming_form_data.validators import MaxSizeValidator

from DashAI.back.dependencies.job_queues.base_job_queue import JobQueueError
from DashAI.back.job.base_job import BaseJob, JobError

if TYPE_CHECKING:
    from DashAI.back.dependencies.job_queues import BaseJobQueue
    from DashAI.back.dependencies.registry import ComponentRegistry


logger = logging.getLogger(__name__)

router = APIRouter()

# The jobs the app creates through ``POST /job/``. Every other job (RAG turns,
# preprocessing, downloads, component sync) is created by the backend itself,
# and the registry also holds models, converters and other classes that must
# never be built from a request.
CLIENT_JOB_TYPES = frozenset(
    {
        "ConverterJob",
        "DatafileJob",
        "DatasetJob",
        "DocumentJob",
        "ExplainerJob",
        "ExplorerJob",
        "GenerativeJob",
        "ModelJob",
        "PredictJob",
        "ReportJob",
    }
)


def _client_job_class(job_type: str, component_registry: "ComponentRegistry") -> type:
    """The job class a request may create, refused before it is built.

    Raises
    ------
    HTTPException
        400 if ``job_type`` is not one of ``CLIENT_JOB_TYPES`` or does not
        name a registered job.
    """
    if job_type not in CLIENT_JOB_TYPES or job_type not in component_registry:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This job type cannot be created through the API.",
        )
    job_class = component_registry[job_type]["class"]
    if not (isinstance(job_class, type) and issubclass(job_class, BaseJob)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This job type cannot be created through the API.",
        )
    return job_class


# Paths the server sets itself when a file is uploaded. A client value would
# make a job read any file (``file_path``) or delete any folder (``temp_dir``)
# when it ends, so whatever the request sends under these names is dropped.
SERVER_ONLY_KWARGS = ("file_path", "temp_dir", "filename")

# Marks an uploaded image the server saved for a manual prediction; the job
# reads the file it points at, so only the server may write it.
IMAGE_FILE_MARK = "__image_file__"


def _bad_request(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)


def _client_kwargs(kwargs: Any) -> dict:
    """The job arguments of a request, stripped of what only the server sets.

    ``BaseJob`` merges a nested ``kwargs`` dict into the top level, so both
    levels are checked.

    Raises
    ------
    HTTPException
        400 if the arguments are not an object, ``url`` is not an http(s)
        URL, or a manual input row carries a file path.
    """
    if not isinstance(kwargs, dict):
        raise _bad_request("kwargs must be a JSON object.")
    levels = [kwargs]
    if isinstance(kwargs.get("kwargs"), dict):
        levels.append(kwargs["kwargs"])
    for level in levels:
        for key in SERVER_ONLY_KWARGS:
            level.pop(key, None)
        url = level.get("url")
        if url and not (
            isinstance(url, str) and url.lower().startswith(("http://", "https://"))
        ):
            raise _bad_request("url must be an http or https URL.")
        rows = level.get("manual_input_data")
        if isinstance(rows, list):
            for row in rows:
                values = row.values() if isinstance(row, dict) else []
                if any(
                    isinstance(value, dict) and IMAGE_FILE_MARK in value
                    for value in values
                ):
                    raise _bad_request("Manual input cannot name a file path.")
    return kwargs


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
):
    """
    Get jobs that have changed since the given timestamp (UTC).
    """
    from urllib.parse import unquote_plus

    try:
        since_decoded = unquote_plus(since)

        _now = datetime.now(timezone.utc)
        current_time = _now.strftime(
            f"%Y-%m-%dT%H:%M:%S.{_now.microsecond // 1000:03d}Z"
        )

        jobs = job_queue.changes_since(since_decoded)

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
            f"%Y-%m-%dT%H:%M:%S.{_now.microsecond // 1000:03d}Z"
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
):
    """Get status of a specific job."""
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
):
    """Return the selected job from the job queue."""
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
):
    """
    Get all jobs from the queue.
    """
    try:
        return job_queue.to_list()
    except Exception as e:
        logger.exception(f"Error retrieving jobs: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve jobs: {str(e)}",
        ) from e


@router.get("/{job_id}/details")
@inject
async def get_job_details(
    job_id: str, job_queue: "BaseJobQueue" = Depends(lambda: di["job_queue"])
):
    """
    Get detailed information about a job, including its associated entity.
    """
    from DashAI.back.dependencies.database.utils import find_entity_by_huey_id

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
):
    """Create a runner job and put it in the job queue."""
    import json
    import os
    import shutil
    import tempfile

    try:
        logger.debug("Starting job enqueue process")
        MAX_FILE_SIZE = 4 * 1024**3  # 4GB
        content_type = request.headers.get("content-type", "")
        logger.debug(f"Request content type: {content_type}")

        # parse multipart/form-data with file
        if "multipart/form-data" in content_type and "filename" in request.headers:
            raw_filename = request.headers.get("filename", "uploaded_file")
            # Never trust the client-supplied name as a path. Keep only the
            # final path component so an absolute path or ".." in the header
            # cannot make the upload land outside temp_dir (os.path.join drops
            # temp_dir entirely when handed an absolute path).
            filename = os.path.basename(raw_filename)
            if filename in ("", ".", ".."):
                filename = "uploaded_file"
            temp_dir = tempfile.mkdtemp()
            file_path = os.path.join(temp_dir, filename)
            # Defense in depth: refuse anything that still resolves outside
            # temp_dir before a single byte is written.
            if os.path.commonpath(
                [os.path.realpath(file_path), os.path.realpath(temp_dir)]
            ) != os.path.realpath(temp_dir):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid filename",
                )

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
                shutil.rmtree(temp_dir, ignore_errors=True)
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Missing job_type or kwargs",
                )
            try:
                JobClass = _client_job_class(job_type, component_registry)
            except HTTPException:
                shutil.rmtree(temp_dir, ignore_errors=True)
                raise

            try:
                kwargs = _client_kwargs(json.loads(kwargs_str))
            except HTTPException:
                shutil.rmtree(temp_dir, ignore_errors=True)
                raise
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
            JobClass = _client_job_class(job_type, component_registry)

            kwargs = _client_kwargs(json.loads(kwargs_str))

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
                    manual_input[row_idx][col_name] = {IMAGE_FILE_MARK: file_path}

        # instantiate job with only primitive args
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
):
    """Cancel all jobs in the queue (both queued and running).

    Queued jobs are cancelled first. Cancelling the running job frees the
    consumer, which would otherwise start the next queued job before the loop
    reaches it.

    Parameters
    ----------
    job_queue : BaseJobQueue
        The job queue, injected.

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
            job_queue.to_list(), key=lambda j: j.get("status") != "not_started"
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
):
    """Cancel the job with id job_id (queued or running)."""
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
