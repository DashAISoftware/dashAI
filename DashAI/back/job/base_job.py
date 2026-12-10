"""Base Job abstract class."""

import logging
import traceback
from abc import ABCMeta, abstractmethod
from typing import Final, Optional

logger = logging.getLogger(__name__)


def _release_frames(error: BaseException) -> None:
    """Drop the local variables that an exception chain's tracebacks pin.

    A model that fails inside ``from_pretrained`` or ``generate`` leaves its
    weights reachable from the traceback frames (``self`` in ``generate``, the
    half-moved pipeline in ``.to()``). The job worker is persistent, so those
    weights would keep their VRAM until the exception object dies. File and
    line information is kept, so the traceback still logs normally.

    Parameters
    ----------
    error : BaseException
        The failure (typically captured in a job's ``except BaseException``)
        whose ``__cause__`` / ``__context__`` chain should be released.
    """
    pending = [error]
    seen = set()
    while pending:
        current = pending.pop()
        if current is None or id(current) in seen:
            continue
        seen.add(id(current))
        traceback.clear_frames(current.__traceback__)
        pending.extend([current.__cause__, current.__context__])


class BaseJob(metaclass=ABCMeta):
    """Abstract class for all Jobs."""

    TYPE: Final[str] = "Job"

    # Set to False to run this job inline in the consumer (no subprocess isolation).
    # Use for jobs that mutate in-process singletons (e.g. ComponentRegistry) or
    # that receive non-serializable arguments (e.g. a live SQLAlchemy Session).
    ISOLATED: bool = True

    # Set to True when the job mutates the consumer's ComponentRegistry so that
    # the persistent worker subprocess is restarted after this job completes,
    # ensuring the worker's DI container picks up the new registry state.
    RESETS_WORKER: bool = False

    def __init__(self, **kwargs):
        """Constructor of the ModelJob class.

        Parameters
        ----------
        kwargs: dict
            dictionary containing the parameters of the job.
        """
        job_kwargs = kwargs.pop("kwargs", {})
        self.kwargs = {**kwargs, **job_kwargs}

    def report_progress(
        self, fraction: Optional[float], message: Optional[str] = None
    ) -> None:
        """Report the job's progress to the job queue.

        Jobs opt in by calling this at meaningful checkpoints. It is safe to
        call from any job: it never raises and does nothing when the job has no
        Huey id (e.g. immediate mode used in tests) or the queue is unavailable.

        Parameters
        ----------
        fraction: Optional float
            Completion in the range 0-1, or None when the total work is unknown
            (the frontend then shows an indeterminate bar).
        message: Optional str
            Short description of the current phase.
        """
        try:
            from kink import di

            huey_id = self.kwargs.get("huey_id")
            if not huey_id:
                return

            progress = None if fraction is None else max(0.0, min(1.0, fraction)) * 100
            di["job_queue"].report_progress(huey_id, progress, message)
        except Exception as e:  # pragma: no cover - progress must never break a job
            logger.debug(f"Could not report job progress: {e}")

    def stops_on_cancel(self) -> bool:
        """Tell whether a cancel lets this job stop on its own.

        The queue asks this when the user cancels the job while it runs. A job
        that answers True keeps its worker: the queue only marks the cancel,
        and the job checks ``cancel_requested`` as it runs, stops its work and
        leaves its entity cancelled. Any other job has its worker killed. The
        default answers False.

        Returns
        -------
        bool
            True when the job stops on its own after a cancel.
        """
        return False

    def cancel_requested(self) -> bool:
        """Tell whether the user cancelled this job while it runs.

        It reads the job queue, so a job should not call it in a tight loop.
        It never raises, and answers False when the job has no Huey id (a
        direct ``run`` outside the queue) or the queue cannot be read.

        Returns
        -------
        bool
            True once the job was cancelled.
        """
        try:
            from kink import di

            huey_id = self.kwargs.get("huey_id")
            if not huey_id:
                return False
            return di["job_queue"].cancel_requested(huey_id)
        except Exception as e:
            logger.debug(f"Could not read the job cancel state: {e}")
            return False

    @abstractmethod
    def set_status_as_delivered(self) -> None:
        """Set the status of the job as delivered."""
        raise NotImplementedError

    @abstractmethod
    def set_status_as_error(self) -> None:
        """Set the status of the job as error."""
        raise NotImplementedError

    def set_status_as_cancelled(self) -> None:
        """Set the status of the job as cancelled.

        The queue calls this instead of ``set_status_as_error`` when the user
        cancels the job. Jobs whose entity has no cancelled status keep this
        default, which leaves it in error.
        """
        self.set_status_as_error()

    @abstractmethod
    def get_job_name(self) -> str:
        """Get a descriptive name for the job."""
        raise NotImplementedError

    @abstractmethod
    def run() -> None:
        """Run the job."""
        raise NotImplementedError

    def on_cancel(self) -> None:  # noqa: B027
        """Called in the consumer process after the worker subprocess is killed.

        Override in subclasses to clean up partially-written artifacts (files,
        DB records) that would otherwise be left in an inconsistent state.
        The default implementation is a no-op.
        Failures must be silently swallowed — never re-raise from here.
        """


class JobError(Exception):
    """Exception raised when the job proccess fails."""


def join_error_messages(*messages: object) -> str:
    """Join error messages so that each one reads as its own sentence.

    Parameters
    ----------
    *messages : object
        The messages to join, the outermost context first and the underlying
        cause last. Exceptions are read through ``str``.

    Returns
    -------
    str
        The non empty messages, stripped and separated by a space, each ending
        with a full stop unless it already ends with ``.``, ``!`` or ``?``.
    """
    sentences = []
    for message in messages:
        text = str(message).strip()
        if not text:
            continue
        if not text.endswith((".", "!", "?")):
            text = f"{text}."
        sentences.append(text)
    return " ".join(sentences)
