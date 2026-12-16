"""Abstract base for agentic composite retrievers.

Both concrete retrievers share the same idea: retrieve a pool of chunks, ask a
language model whether that pool is sufficient to answer the query, and — when
it is not — retrieve again according to the model's verdict. The language model
is a parameter *of the retriever itself* (not of the RAG pipeline). Any parse or
validation failure of the verdict raises; there are no silent fallbacks.

The verdict is obtained through ``generate_function_call`` with the subclass's
JSON schema, so the arguments shape is constrained by the backend. The
configured ``llm_model`` must support function calling.
Any invalid retriever index, chunk reference, contradictory operation, capacity
violation or empty-refill-less decision rejects the whole verdict and is retried
on the function-calling route up to ``function_call_max_trials`` attempts.
Verdict application is transactional: the pool is cloned, validated and only
then adopted, so a failed attempt never mutates the real pool.

The model asks for *additional* chunks, never for an absolute size. Both
subclasses turn that request into a cumulative child call with
:func:`plan_incremental_fetch`, then merge only the chunk identities the child
had not contributed before. Identity tracking (rather than raw response
lengths) keeps a child that over-returns or reorders its results from hiding
unseen chunks or being skipped forever, and the identities are taken in the
child's own ranking order so the highest-ranked unseen chunks are the ones that
enter the pool.

Subclasses differ only in how they choose the next retrieval: the depth
retriever asks its single child for more chunks, while the ensemble retriever
asks the model to pick which of its children to consult and how many additional
chunks each should return.
"""

from __future__ import annotations

import logging
from abc import ABC
from dataclasses import dataclass, replace
from typing import Any, Callable, ClassVar, Dict, List, Set, Tuple

from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.documents import Chunk
from DashAI.back.models.RAG.exceptions import (
    RAGRetrieverCompositeValidationError,
    RAGRetrieverEvaluationError,
)
from DashAI.back.models.RAG.progress_utils import report_progress
from DashAI.back.models.RAG.prompts.evaluation import AgenticRetrieverPrompt
from DashAI.back.models.RAG.RAG_constants import (
    RAG_LLM_MODEL_KEY,
    RAG_PARAM_PROMPT,
    RAG_PROGRESS_JUSTIFICATION_KEY,
    RAG_PROGRESS_MESSAGE_KEY,
    RAG_PROGRESS_STAGE_RETRIEVING,
)
from DashAI.back.models.RAG.RAG_defaults import (
    DEFAULT_FUNCTION_CALL_MAX_TRIALS,
    MAX_FUNCTION_CALL_TRIALS,
)
from DashAI.back.models.RAG.retrievers.composite.agentic_retriever_support import (
    close_llm,
    pop_positive_int,
    pop_required,
)
from DashAI.back.models.RAG.retrievers.composite.composite_retriever import (
    CompositeRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.evaluation_output import (
    RetrievalVerdict,
)
from DashAI.back.models.RAG.retrievers.composite.retrieval_context import (
    RetrievalContext,
)
from DashAI.back.models.RAG.retrievers.composite.retrieval_evaluator import (
    RetrievalEvaluator,
)
from DashAI.back.models.RAG.retrievers.composite.retrieval_pool import (
    ChunkKey,
    RetrievalPool,
    chunk_key,
)
from DashAI.back.models.RAG.retrievers.composite.structured_output import (
    cap_errors,
)
from DashAI.back.models.RAG.retrievers.retrieval_contracts import (
    CALL_RETRIEVERS_KEY,
    DISCARD_KEY,
    DROPPED_OPERATIONS_KEY,
    REQUEST_CHUNKS_KEY,
    unpack_retrieval_result,
)
from DashAI.back.models.RAG.retrievers.trace_utils import retriever_trace

log = logging.getLogger(__name__)

#: Schema/param key names hoisted to avoid magic strings.
_PARAM_MAX_ITERS = "max_iters"
_PARAM_MAX_CHUNKS = "max_chunks"
_PARAM_FUNCTION_CALL_MAX_TRIALS = "function_call_max_trials"

#: Trace round-entry keys hoisted to avoid magic strings.
_ENTRY_VERDICT_KEY = "verdict"
_ENTRY_APPLIED_KEY = "applied"


class _NoCapacityForRetrieverCallError(RAGRetrieverEvaluationError):
    """A decision that asks for retrievers although the pool is already full.

    It is raised inside the evaluation retry loop like any other rejected
    decision, so the model receives the capacity feedback and may correct
    itself. When the rest of the decision is valid it also carries that
    decision without its retriever call and the pool it leaves, so a round whose
    every attempt insists on a call can continue with the current pool instead
    of failing the whole retrieval.

    Parameters
    ----------
    message : str
        The capacity error reported to the model.
    fallback : Tuple[RetrievalVerdict, RetrievalPool] | None
        The decision without its retriever call and the prepared pool, or
        ``None`` when the rest of the decision is invalid too.
    """

    def __init__(
        self,
        message: str,
        fallback: Tuple[RetrievalVerdict, RetrievalPool] | None,
    ) -> None:
        super().__init__(message)
        self.fallback = fallback


@dataclass(frozen=True)
class IncrementalFetch:
    """Cumulative fetch plan for one request of additional chunks.

    Attributes
    ----------
    top_k : int
        Actual cumulative retrieval size passed to the child: the identities the
        child has already contributed plus the additional chunks this request may
        add.
    additional : int
        Maximum number of new chunks this request may add. ``0`` when the
        remaining capacity cannot use one more chunk from this child.
    """

    top_k: int
    additional: int

    def select_new(
        self, chunks: List[Chunk], contributed: Set[ChunkKey]
    ) -> List[Chunk]:
        """Return up to :attr:`additional` leading unseen chunks.

        The child is treated as an opaque ranked list. Identities it already
        contributed are ignored, duplicates inside one response are collapsed,
        and the first :attr:`additional` remaining chunks are returned in their
        natural response order, so the highest-ranked unseen chunks are the ones
        that enter the pool. Identity tracking, rather than a positional offset,
        stops a child that over-returns or reorders its results from hiding
        unseen chunks or being skipped forever.

        A child that honours the cumulative size returns the prefix of its
        ranking, and the new suffix of that prefix is precisely this selection.
        A child that ignores the requested size or reorders its results between
        calls contributes the leading unseen identities of *this* response
        instead of its tail, which preserves ranking as far as the response
        allows. A response with no unseen identity adds nothing, so ``added``
        can be ``0``; the retriever does not retry on its own and still stops at
        its bounded ``max_iters``.

        Parameters
        ----------
        chunks : List[Chunk]
            Raw cumulative result returned by the child for :attr:`top_k`.
        contributed : Set[ChunkKey]
            Identities this child contributed in earlier rounds.

        Returns
        -------
        List[Chunk]
            At most :attr:`additional` unseen chunks, in response order.
        """
        if self.additional <= 0:
            return []
        unseen: List[Chunk] = []
        seen: Set[ChunkKey] = set(contributed)
        for chunk in chunks:
            key = chunk_key(chunk)
            if key in seen:
                continue
            seen.add(key)
            unseen.append(chunk)
        return unseen[: self.additional]


def plan_incremental_fetch(
    fetched: int, requested: int, call_limit: int
) -> IncrementalFetch:
    """Plan a cumulative child call for ``requested`` additional chunks.

    The model never supplies an absolute size: a child already consulted is
    called with the identities it has contributed plus the new request, so only
    the newly selected chunks enter the pool. ``call_limit`` bounds the
    cumulative size to what the pool plus its discarded slots can still use.

    Parameters
    ----------
    fetched : int
        Identities already contributed by this child across previous rounds.
    requested : int
        Additional chunks asked for by the model (``>= 1``).
    call_limit : int
        Largest cumulative size that can still be used by the pool.

    Returns
    -------
    IncrementalFetch
        The cumulative ``top_k`` and how many new chunks may be added.
    """
    additional = max(min(requested, call_limit - fetched), 0)
    return IncrementalFetch(top_k=fetched + additional, additional=additional)


class AgenticRetriever(CompositeRetriever, ABC):
    """Shared behaviour of the agentic composite retrievers.

    Handles construction/validation of the common parameters, the delegation
    contract, the pool merge/cap rules and the prompt rendering + LLM call +
    verdict parsing pipeline. Concrete subclasses implement :meth:`retrieve` and
    :meth:`score_chunks`.

    Attributes:
        max_iters: Maximum number of retrieval rounds (``>= 1``).
        max_chunks: Maximum number of chunks the pool may hold (``>= 1``).
        prompt: The :class:`AgenticRetrieverPrompt` instance used to judge
            the pool. Required — no artificial default is assumed.
        llm_model: The :class:`TextToTextGenerationTaskModel` used to judge the
            pool. It must support function calling. Required — no artificial
            default is assumed.
        function_call_max_trials: Maximum number of evaluation attempts, the
            first call included. Unusable verdicts are retried on the
            function-calling route.
            Defaults to :data:`DEFAULT_FUNCTION_CALL_MAX_TRIALS`.
        EXPECTED_FUNCTION: The function name a function-calling model must call.
        FUNCTION_DESCRIPTION: Human-readable description of that function.
        FUNCTION_PARAMETERS: JSON schema of the function's arguments.
    """

    #: Nested ``{component, params}`` reference parameters the factories must
    #: resolve into live component instances before construction.
    COMPONENT_PARAMS: tuple[str, ...] = (RAG_LLM_MODEL_KEY, RAG_PARAM_PROMPT)
    EVALUATION_PROMPT_BASE = AgenticRetrieverPrompt

    #: Function-calling contract declared by each concrete retriever.
    EXPECTED_FUNCTION: ClassVar[str] = ""
    FUNCTION_DESCRIPTION: ClassVar[str] = ""
    FUNCTION_PARAMETERS: ClassVar[Dict[str, Any]] = {}

    def __init__(self, **kwargs: Any) -> None:
        """Initialize the retriever with its common parameters.

        Parameters
        ----------
        **kwargs
            Must contain ``children`` (handled by the composite base),
            ``max_iters``, ``max_chunks``, ``prompt`` and ``llm_model``.
            ``function_call_max_trials`` is optional and defaults to
            :data:`DEFAULT_FUNCTION_CALL_MAX_TRIALS`.

        Raises
        ------
        RAGRetrieverMissingParameterError
            If ``max_iters``, ``max_chunks``, ``prompt`` or ``llm_model`` is
            absent.
        RAGRetrieverCompositeValidationError
            If ``max_iters``, ``max_chunks`` or ``function_call_max_trials`` is
            not a positive integer, or if ``llm_model`` does not support
            function calling.
        """
        super().__init__(**kwargs)
        self.max_iters = pop_positive_int(
            self.params,
            _PARAM_MAX_ITERS,
            component_label="agentic retriever",
        )
        self.max_chunks = pop_positive_int(
            self.params,
            _PARAM_MAX_CHUNKS,
            component_label="agentic retriever",
        )
        self.function_call_max_trials = pop_positive_int(
            self.params,
            _PARAM_FUNCTION_CALL_MAX_TRIALS,
            component_label="agentic retriever",
            default=DEFAULT_FUNCTION_CALL_MAX_TRIALS,
            maximum=MAX_FUNCTION_CALL_TRIALS,
        )
        self.prompt = pop_required(
            self.params,
            RAG_PARAM_PROMPT,
            component_label="agentic retriever",
        )
        self.llm_model = pop_required(
            self.params,
            RAG_LLM_MODEL_KEY,
            component_label="agentic retriever",
        )
        if not self.llm_model.supports_function_calling():
            raise RAGRetrieverCompositeValidationError(
                f"{type(self).__name__} requires an llm_model with function "
                f"calling support; {type(self.llm_model).__name__} does not "
                "support function calling."
            )
        self._evaluator = RetrievalEvaluator(
            self.prompt,
            self.llm_model,
            self.EXPECTED_FUNCTION,
            self.FUNCTION_DESCRIPTION,
            self.FUNCTION_PARAMETERS,
            self.function_call_max_trials,
        )

    REPRESENTATION = MultilingualString(
        en="max_iters {max_iters}, max_chunks {max_chunks}, {prompt}",
        es="máx. iteraciones {max_iters}, máx. segmentos {max_chunks}, {prompt}",
        pt="máx. iterações {max_iters}, máx. trechos {max_chunks}, {prompt}",
        de="max. Iterationen {max_iters}, max. Chunks {max_chunks}, {prompt}",
        zh="最大迭代 {max_iters}，最大片段 {max_chunks}，{prompt}",
    )

    #: The agentic loop, its pool cap, prompt, language model and retry budget
    #: act at query time; the children are the only persisted state.
    NON_PERSISTENT_PARAMS = CompositeRetriever.NON_PERSISTENT_PARAMS + (
        _PARAM_MAX_ITERS,
        _PARAM_MAX_CHUNKS,
        RAG_PARAM_PROMPT,
        RAG_LLM_MODEL_KEY,
        _PARAM_FUNCTION_CALL_MAX_TRIALS,
    )

    @classmethod
    def _get_main_parameters(cls) -> Dict[str, str]:
        """Return the round and pool budget paths."""
        return {"max_iters": "max_iters", "max_chunks": "max_chunks"}

    def close(self) -> None:
        """Release the evaluation LLM and nested agentic children.

        The LLM is closed when it exposes a ``close`` hook; a failure while
        closing it is suppressed so cleanup never masks the retrieval failure
        that ended the stage. Nested composites are released through the
        composite base, which also covers deeper agentic descendants.

        Returns
        -------
        None
            Nothing.
        """
        close_llm(self.llm_model, type(self).__name__, "evaluation LLM", log)
        super().close()

    @property
    def retrieval_top_k(self) -> int:
        """Return the pool cap (``max_chunks``)."""
        return self.max_chunks

    def _delegate(
        self, child: Any, query: str, top_k: int | None
    ) -> Tuple[List[Chunk], Dict[str, Any]]:
        """Retrieve from a child retriever under the shared delegation contract.

        ``top_k`` is a **retrieval-size hint**, not a hard final count. Unit
        children (BM25/TFIDF/dense) honour it as the number of candidates to
        return; composite children interpret it per their own contract, e.g. the
        cross-encoder treats it as a final count and the MMR reranker ignores it.
        That asymmetry is accepted and documented here rather than worked around
        at the call site.

        The agentic subclasses pass a *cumulative* size: a child consulted again
        is asked for the identities it already contributed plus the new request,
        and only identities it had not contributed before are merged into the
        pool. Because a child may ignore ``top_k`` or reorder its results, the
        selection is identity-based in the child's own ranking order and never
        assumes response lengths match the request.

        Parameters
        ----------
        child : BaseRetriever
            The child retriever to delegate to.
        query : str
            The search query string.
        top_k : int | None
            The retrieval-size hint, or ``None`` to let the child use its own
            configured size.

        Returns
        -------
        Tuple[List[Chunk], Dict[str, Any]]
            The child's ``(chunks, trace node)``.
        """
        if top_k is None:
            return unpack_retrieval_result(child.retrieve(query))
        return unpack_retrieval_result(child.retrieve(query, top_k=top_k))

    def _prepare_insufficient_verdict(
        self,
        pool: RetrievalPool,
        verdict: RetrievalVerdict,
    ) -> RetrievalPool:
        """Apply an insufficient verdict transactionally and validate capacity.

        The actions are applied to an isolated clone, so a rejected decision
        never mutates the real pool. Any invalid chunk reference, missing
        capacity for the requested retrievers, requested chunk that does not fit
        the cap, or empty-refill-less decision raises
        :class:`RAGRetrieverEvaluationError`; the caller runs this inside the
        evaluation retry loop. Missing capacity raises the
        :class:`_NoCapacityForRetrieverCallError` subclass, which also carries the
        decision without its retriever call when that remainder is valid.

        Parameters
        ----------
        pool : RetrievalPool
            The real pool to clone and leave untouched on failure.
        verdict : RetrievalVerdict
            The finalized insufficient verdict.

        Returns
        -------
        RetrievalPool
            The cloned and validated pool to use for the next round.

        Raises
        ------
        RAGRetrieverEvaluationError
            If the decision is invalid or cannot make progress.
        """
        candidate = pool.clone()
        drops = candidate.discard(verdict.discard_specific_chunks)
        drops.extend(candidate.request(verdict.request_specific_chunks))
        if drops:
            raise RAGRetrieverEvaluationError(
                "Invalid chunk references in the decision: "
                + "; ".join(cap_errors(drops))
            )
        if verdict.call_retrievers and candidate.size() >= self.max_chunks:
            message = (
                "The decision leaves no capacity to consult the requested "
                f"retrievers: the pool already holds {candidate.size()} of "
                f"{self.max_chunks} chunks."
            )
            raise _NoCapacityForRetrieverCallError(
                message, self._without_retriever_call(candidate, verdict, message)
            )
        materialized = candidate.materialized_keys()
        for document_id, positions in verdict.request_specific_chunks.items():
            for position in positions:
                if (document_id, position) not in materialized:
                    raise RAGRetrieverEvaluationError(
                        "The decision requests more chunks than the maximum pool "
                        f"capacity ({self.max_chunks}); requested chunk "
                        f"{document_id}_{position} does not fit."
                    )
        if (
            candidate.size() == 0
            and not verdict.call_retrievers
            and not verdict.request_specific_chunks
        ):
            raise RAGRetrieverEvaluationError(
                "The decision leaves the pool empty and requests no retriever or chunk."
            )
        return candidate

    def _without_retriever_call(
        self,
        candidate: RetrievalPool,
        verdict: RetrievalVerdict,
        reason: str,
    ) -> Tuple[RetrievalVerdict, RetrievalPool] | None:
        """Return a full-pool decision without its retriever call, if valid.

        Used only as a last resort, after every attempt asked for retrievers
        with the pool already full. The call is dropped and recorded in
        ``dropped_operations``; the discards and chunk requests are kept. A pool
        that is full cannot be empty, so the only remaining check is that every
        requested chunk fits the cap.

        Parameters
        ----------
        candidate : RetrievalPool
            The clone with the decision's discards and requests applied.
        verdict : RetrievalVerdict
            The finalized insufficient verdict.
        reason : str
            Why the retriever call cannot run, recorded with the drop.

        Returns
        -------
        Tuple[RetrievalVerdict, RetrievalPool] | None
            The decision without its retriever call and the prepared pool, or
            ``None`` when a requested chunk does not fit the cap either.
        """
        materialized = candidate.materialized_keys()
        for document_id, positions in verdict.request_specific_chunks.items():
            for position in positions:
                if (document_id, position) not in materialized:
                    return None
        dropped = (
            f"{CALL_RETRIEVERS_KEY} {dict(verdict.call_retrievers)} dropped: {reason}"
        )
        return (
            replace(
                verdict,
                call_retrievers={},
                dropped_operations=(*verdict.dropped_operations, dropped),
            ),
            candidate,
        )

    def _report_verdict_progress(self, verdict: RetrievalVerdict) -> None:
        """Report a verdict's optional narrative on the retrieving channel.

        The event deliberately omits ``queries``: the pipeline's own
        ``retrieving`` payload already carries the full resolved query list,
        and a retriever only knows the single query it is working on. The
        frontend renders the narrative (or a justification-only detail) without
        needing the query list.

        Parameters
        ----------
        verdict : RetrievalVerdict
            The validated verdict, possibly carrying ``message`` and/or
            ``justification``.

        Returns
        -------
        None
            Nothing is emitted when the verdict has no narrative, so the
            pipeline's own retrieving payload is left untouched.
        """
        if not verdict.message and not verdict.justification:
            return
        report_progress(
            RAG_PROGRESS_STAGE_RETRIEVING,
            message=verdict.message,
            justification=verdict.justification,
        )

    @staticmethod
    def _record_round_narrative(
        entry: Dict[str, Any],
        verdict: RetrievalVerdict,
        *,
        key_prefix: str = "",
    ) -> None:
        """Attach a verdict's optional narrative to a trace round entry.

        Parameters
        ----------
        entry : Dict[str, Any]
            The JSON-serializable round summary.
        verdict : RetrievalVerdict
            The validated verdict whose narrative is recorded.
        key_prefix : str, optional
            Prefix applied to the recorded keys. The ensemble uses
            ``"planning_"`` for its pre-round planning verdict so a later
            post-round verdict cannot overwrite it.

        Returns
        -------
        None
            ``message``/``justification`` are added only when non-empty.
        """
        if verdict.message:
            entry[f"{key_prefix}{RAG_PROGRESS_MESSAGE_KEY}"] = verdict.message
        if verdict.justification:
            entry[f"{key_prefix}{RAG_PROGRESS_JUSTIFICATION_KEY}"] = (
                verdict.justification
            )

    def _evaluate(
        self,
        query: str,
        pool: RetrievalPool,
        context: RetrievalContext,
        *,
        round_number: int,
        max_rounds: int,
        require_retriever_call: bool = False,
        apply_verdict: Callable[[RetrievalVerdict], None] | None = None,
    ) -> RetrievalVerdict:
        """Delegate the prompt rendering, model call and application to the evaluator.

        Parameters
        ----------
        query : str
            The user query under evaluation.
        pool : RetrievalPool
            The currently accumulated chunk pool.
        context : RetrievalContext
            Document and corpus knowledge for the prompt.
        round_number : int
            The 1-based evaluation round number.
        max_rounds : int
            The maximum number of evaluation rounds.
        require_retriever_call : bool, optional
            Require an insufficient verdict with at least one valid retriever
            call (ensemble planning).
        apply_verdict : Callable[[RetrievalVerdict], None] | None, optional
            Transactional application callback run inside the retry loop. It must
            raise :class:`RAGRetrieverEvaluationError` for any decision that
            cannot be applied.

        Returns
        -------
        RetrievalVerdict
            The validated, finalized and successfully applied verdict.
        """
        chunks = pool.materialize()
        return self._evaluator.evaluate(
            query=query,
            chunks=chunks,
            pool_size=len(chunks),
            top_k=self.max_chunks,
            children=self.get_children(),
            context=context,
            round_number=round_number,
            max_rounds=max_rounds,
            require_retriever_call=require_retriever_call,
            apply_verdict=apply_verdict,
        )

    def _evaluate_with_pool(
        self,
        query: str,
        pool: RetrievalPool,
        context: RetrievalContext,
        *,
        round_number: int,
        max_rounds: int,
        require_retriever_call: bool = False,
    ) -> Tuple[RetrievalVerdict, RetrievalPool | None]:
        """Evaluate a round and transactionally prepare the insufficient pool.

        Parameters
        ----------
        query : str
            The user query under evaluation.
        pool : RetrievalPool
            The current real pool; it is never mutated by a failed attempt.
        context : RetrievalContext
            Document and corpus knowledge for the prompt.
        round_number : int
            The 1-based evaluation round number.
        max_rounds : int
            The maximum number of evaluation rounds.
        require_retriever_call : bool, optional
            Require an insufficient verdict with at least one valid retriever
            call (ensemble planning).

        Returns
        -------
        Tuple[RetrievalVerdict, RetrievalPool | None]
            The successful verdict and the prepared clone for an insufficient
            verdict, or ``None`` for a sufficient verdict.

        Raises
        ------
        RAGRetrieverEvaluationError
            If the decision stays unusable after the retry budget, or an
            insufficient verdict produced no applied pool.

        Notes
        -----
        When the last attempt still asks for retrievers with the pool full and
        the rest of its decision is valid, that decision is adopted without its
        retriever call (recorded in ``dropped_operations``) instead of failing
        the retrieval: neither subclass consults a child once the pool is full,
        so the round continues with the pool it has. Ensemble planning, which
        requires a retriever call, keeps failing in that case.
        """
        prepared: List[RetrievalPool] = []

        def apply(verdict: RetrievalVerdict) -> None:
            """Apply an insufficient verdict to an isolated clone."""
            if verdict.sufficient:
                return
            prepared.append(self._prepare_insufficient_verdict(pool, verdict))

        try:
            verdict = self._evaluate(
                query,
                pool,
                context,
                round_number=round_number,
                max_rounds=max_rounds,
                require_retriever_call=require_retriever_call,
                apply_verdict=apply,
            )
        except _NoCapacityForRetrieverCallError as err:
            if err.fallback is None or require_retriever_call:
                raise
            log.warning(
                "%s: every evaluation attempt asked for retrievers with a full "
                "pool; continuing without the retriever call. %s",
                type(self).__name__,
                err,
            )
            return err.fallback
        if verdict.sufficient:
            return verdict, None
        if not prepared:
            raise RAGRetrieverEvaluationError(
                "An insufficient verdict did not produce an applied pool."
            )
        return verdict, prepared[0]

    @staticmethod
    def _record_verdict(entry: Dict[str, Any], verdict: RetrievalVerdict) -> None:
        """Record a finalized verdict's proposal and application state.

        Parameters
        ----------
        entry : Dict[str, Any]
            The JSON-serializable round summary.
        verdict : RetrievalVerdict
            The successfully finalized verdict.

        Returns
        -------
        None
            The action maps stay visible even for a sufficient verdict, while
            ``applied`` records that they were not applied.
        """
        entry[_ENTRY_VERDICT_KEY] = verdict.sufficient
        entry[CALL_RETRIEVERS_KEY] = dict(verdict.call_retrievers)
        entry[REQUEST_CHUNKS_KEY] = dict(verdict.request_specific_chunks)
        entry[DISCARD_KEY] = dict(verdict.discard_specific_chunks)
        entry[DROPPED_OPERATIONS_KEY] = list(verdict.dropped_operations)
        entry[_ENTRY_APPLIED_KEY] = not verdict.sufficient

    def _emit_verdict(
        self,
        entry: Dict[str, Any],
        verdict: RetrievalVerdict,
    ) -> None:
        """Report and record a finalized verdict's narrative.

        Parameters
        ----------
        entry : Dict[str, Any]
            The JSON-serializable round summary.
        verdict : RetrievalVerdict
            The successfully finalized verdict.

        Returns
        -------
        None
            Nothing is emitted when the verdict has no narrative.
        """
        self._report_verdict_progress(verdict)
        self._record_round_narrative(entry, verdict)

    def _build_trace(
        self,
        pool: List[Chunk],
        child_nodes: List[Dict[str, Any]],
        rounds: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Build the retriever trace node with ``children`` and ``rounds``.

        Parameters
        ----------
        pool : List[Chunk]
            The final chunk pool.
        child_nodes : List[Dict[str, Any]]
            The child trace nodes captured across all rounds.
        rounds : List[Dict[str, Any]]
            The JSON-serializable per-round summaries.

        Returns
        -------
        Dict[str, Any]
            The trace node for this retriever.
        """
        return retriever_trace(self, pool, children=child_nodes, rounds=rounds)
