"""Stop a running text generation when the user cancels it.

A job opens ``cancel_scope(check)`` around a turn, where ``check`` tells
whether the user cancelled the job. A model that samples token by token with
llama.cpp passes ``cancel_logits_processor(llama)`` to its call. llama.cpp runs
logits processors inside a native sampler callback, where a raised exception is
swallowed, so the processor cannot raise. Once the check reports a cancel, it
leaves the end of sequence token as the only choice instead, and llama.cpp ends
the call at the next token. The job then calls ``raise_if_cancelled``, which
raises ``GenerationCancelledError``.
"""

import logging
import time
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Callable, Iterator, Optional

import numpy as np

log = logging.getLogger(__name__)

#: The shortest time between two reads of the cancel state while tokens are
#: sampled, so the check never runs once per token.
CHECK_INTERVAL_SECONDS = 0.5


class GenerationCancelledError(Exception):
    """Raised when the user cancelled the generation that was running."""


class _CancelScope:
    """Reads the cancel state of a job, at most once per interval.

    Parameters
    ----------
    check : Callable[[], bool]
        Tells whether the user cancelled the job.
    interval : float
        The shortest time between two calls to ``check``, in seconds.
    """

    def __init__(self, check: Callable[[], bool], interval: float) -> None:
        self._check = check
        self._interval = interval
        self._next_check = 0.0
        self._cancelled = False
        self._failure_logged = False

    def requested(self, fresh: bool = False) -> bool:
        """Tell whether the user cancelled the job, never raising.

        A cancel, once seen, is kept. A failed check counts as no cancel.

        Parameters
        ----------
        fresh : bool, optional
            True to call ``check`` even when the interval has not passed, by
            default False.

        Returns
        -------
        bool
            True once a cancel was seen.
        """
        if self._cancelled:
            return True
        now = time.monotonic()
        if not fresh and now < self._next_check:
            return False
        self._next_check = now + self._interval
        try:
            self._cancelled = bool(self._check())
        except Exception:
            if not self._failure_logged:
                self._failure_logged = True
                log.warning("Could not read the generation cancel state", exc_info=True)
            return False
        return self._cancelled


_current_scope: ContextVar[Optional[_CancelScope]] = ContextVar(
    "generation_cancel_scope", default=None
)


@contextmanager
def cancel_scope(
    check: Callable[[], bool], interval: Optional[float] = None
) -> Iterator[None]:
    """Let the generations started inside the block stop on a cancel.

    Parameters
    ----------
    check : Callable[[], bool]
        Tells whether the user cancelled the job. It is called at most once
        per ``interval`` while tokens are sampled.
    interval : float, optional
        The shortest time between two calls to ``check``, in seconds. By
        default ``CHECK_INTERVAL_SECONDS``.

    Yields
    ------
    None
        Nothing.
    """
    if interval is None:
        interval = CHECK_INTERVAL_SECONDS
    token = _current_scope.set(_CancelScope(check, interval))
    try:
        yield
    finally:
        _current_scope.reset(token)


def raise_if_cancelled() -> None:
    """Raise when the user cancelled the job of the open scope.

    Nothing happens outside a ``cancel_scope`` block.

    Raises
    ------
    GenerationCancelledError
        If the user cancelled the job.
    """
    scope = _current_scope.get()
    if scope is not None and scope.requested(fresh=True):
        raise GenerationCancelledError("The generation was cancelled.")


class LogitsProcessors(list):
    """Logits processors applied in order, as llama.cpp expects them.

    Mirrors ``llama_cpp.LogitsProcessorList`` so this module does not need the
    optional llama.cpp package.
    """

    def __call__(self, input_ids: np.ndarray, scores: np.ndarray) -> np.ndarray:
        """Apply every processor to the scores of the next token.

        Parameters
        ----------
        input_ids : np.ndarray
            Tokens of the call so far.
        scores : np.ndarray
            Logits of the next token.

        Returns
        -------
        np.ndarray
            The scores after every processor.
        """
        for processor in self:
            scores = processor(input_ids, scores)
        return scores


def cancel_logits_processor(llama: Any) -> Optional[Any]:
    """Build the logits processor that ends a llama.cpp call on a cancel.

    The processor is built per call and is never stored on the model.

    Parameters
    ----------
    llama : llama_cpp.Llama
        The loaded model the call runs on.

    Returns
    -------
    LogitsProcessors or None
        The processor, or None outside a ``cancel_scope`` block or when the
        model has no end of sequence token, so the call stays unchanged.
    """
    scope = _current_scope.get()
    if scope is None:
        return None
    eos_token_id = llama.token_eos()
    if eos_token_id is None or eos_token_id < 0:
        return None

    def end_on_cancel(input_ids: np.ndarray, scores: np.ndarray) -> np.ndarray:
        if scope.requested():
            scores[:] = -np.inf
            scores[eos_token_id] = 0.0
        return scores

    return LogitsProcessors([end_on_cancel])
