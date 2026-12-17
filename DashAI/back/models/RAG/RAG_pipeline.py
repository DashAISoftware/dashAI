"""RAG pipeline orchestration.

RAGPipeline receives its dependencies injected (config, factories,
repository, loader) rather than constructing them from raw kwargs.
Orchestrates: document loading → chunk-set creation → chunking →
retrieval → prompt formatting → LLM generation.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    Dict,
    Final,
    List,
    Optional,
    Set,
    Tuple,
    TypedDict,
)

from sqlalchemy.orm import Session

from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.models.base_generative_model import BaseGenerativeModel
from DashAI.back.models.RAG.citations import (
    CITATION_MARKER_TEMPLATE,
    FIRST_CITATION_NUMBER,
    describe_invalid_citations,
    extract_citation_numbers,
    find_invalid_citations,
)
from DashAI.back.models.RAG.documents import Chunk, SourceDocument
from DashAI.back.models.RAG.exceptions import (
    RAGPipelineConfigError,
    RAGPipelineInputError,
    RAGPipelineRuntimeError,
    RAGQueryTransformationError,
    RAGTransformationError,
)
from DashAI.back.models.RAG.progress_utils import (
    normalize_progress_text,
    progress_scope,
    report_progress,
)
from DashAI.back.models.RAG.RAG_constants import (
    RAG_INFRA_KEYS,
    RAG_MODEL_KEYS,
    RAG_PARAM_KEYS,
    RAG_PARAM_KEYS_ALL,
    RAG_PARAM_QUERY_TRANSFORMATION,
    RAG_PROGRESS_QUERIES_KEY,
    RAG_PROGRESS_STAGE_GENERATING,
    RAG_PROGRESS_STAGE_RETRIEVING,
    RAG_PROGRESS_STAGE_TRANSFORMING,
    TRACE_STAGE_RERANK,
)
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever, Closeable
from DashAI.back.models.RAG.retrievers.retrieval_result import (
    TRACE_POOL,
    RetrievalResult,
    TraceNode,
)
from DashAI.back.models.RAG.retrievers.trace_utils import chunk_ref
from DashAI.back.models.text_to_text_generation_model import (
    TextToTextGenerationTaskModel,
)

log = logging.getLogger(__name__)

#: Separator between the first and last position of a covered range.
_POSITION_RANGE_SEPARATOR: Final[str] = " to "

if TYPE_CHECKING:
    from DashAI.back.models.RAG.chunking_models.base_chunking_model import (
        BaseChunkingModel,
    )
    from DashAI.back.models.RAG.prompts import BasePrompt
    from DashAI.back.models.RAG.retrievers.capabilities import ChunkScorer
    from DashAI.back.models.RAG.transformation.base_query_transformation import (
        BaseQueryTransformation,
    )


@dataclass(frozen=True)
class ModelRef:
    """Parsed reference to a component model.

    Represents a ``{component: str, params: dict}`` entry from the
    pipeline parameter payload.
    """

    component: str
    params: Dict[str, Any]


@dataclass(frozen=True)
class ChunkReference:
    """A single retrieved chunk with its document metadata.

    Attributes
    ----------
    document_id : int
        The ``data_document`` id.
    document_name : str
        The document name at answer time.
    document_position : int
        Position of the chunk in the document.
    text : str
        The chunk text.
    page : int or None
        Page the chunk starts in, None when the format has no pages.
    source_positions : tuple of int or None
        Document positions covered by a retrieve-then-expand unit. ``None``
        for a stored chunk; the frontend uses it to render the covered range.
    citation_number : int or None
        1-based number shown to the LLM as ``[n]`` in retrieval order, None
        for references stored before citations existed.
    """

    document_id: int
    document_name: str
    document_position: int
    text: str
    page: Optional[int] = None
    source_positions: Optional[Tuple[int, ...]] = None
    citation_number: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON serializable dict representation.

        Returns
        -------
        dict
            Every attribute, keyed by name. ``source_positions`` is the covered
            range of a retrieve-then-expand unit, or ``None`` for a stored
            chunk.
        """
        return {
            "document_id": self.document_id,
            "document_name": self.document_name,
            "document_position": self.document_position,
            "text": self.text,
            "page": self.page,
            "source_positions": (
                list(self.source_positions)
                if self.source_positions is not None
                else None
            ),
            "citation_number": self.citation_number,
        }


def merge_round_robin(retrieved_lists: List[List[Chunk]]) -> List[Chunk]:
    """Merge per-query retrieval results by round-robin interleave.

    Queries are retrieved independently and their ranked lists are merged
    fairly: the first result of every list, then the second of every list, and
    so on. A chunk already seen is keyed by
    ``(document_id, document_position)`` — the same identity the rest of the
    pipeline uses — and a repeated key is skipped, so the order of first
    appearance wins. Empty (or shorter) lists are tolerated.

    Parameters
    ----------
    retrieved_lists : List[List[Chunk]]
        One ranked chunk list per query, in query order.

    Returns
    -------
    List[Chunk]
        The merged, de-duplicated chunks in round-robin order.
    """
    seen: Set[Tuple[int, int]] = set()
    merged: List[Chunk] = []
    max_length = max((len(chunks) for chunks in retrieved_lists), default=0)
    for index in range(max_length):
        for chunks in retrieved_lists:
            if index >= len(chunks):
                continue
            chunk = chunks[index]
            key = (chunk.document_id, chunk.document_position)
            if key in seen:
                continue
            seen.add(key)
            merged.append(chunk)
    return merged


def _chunk_label(chunk: Chunk) -> str:
    """Build the prompt label describing which chunk positions *chunk* covers.

    A stored chunk is labelled by its own position. A chunk widened by
    retrieve-then-expand covers several positions, so the whole covered range is
    rendered instead of only the first position, which would hide the rest of
    the window from the model.

    Parameters
    ----------
    chunk : Chunk
        Retrieved chunk, possibly expanded.

    Returns
    -------
    str
        ``"chunk nº <position>"`` for a stored chunk, or
        ``"chunks nº <first> to <last>"`` for an expanded unit.
    """
    covered = chunk.source_positions
    if not covered:
        return f"chunk nº {chunk.document_position}"
    positions = sorted(set(covered))
    if len(positions) == 1:
        return f"chunk nº {positions[0]}"
    contiguous = positions == list(range(positions[0], positions[-1] + 1))
    if contiguous:
        return f"chunks nº {positions[0]}{_POSITION_RANGE_SEPARATOR}{positions[-1]}"
    listed = ", ".join(str(position) for position in positions)
    return f"chunks nº {listed}"


@dataclass(frozen=True)
class PipelineStageTimings:
    """Per-stage wall-clock durations of a single pipeline run.

    Every value is a non-negative number of milliseconds measured with
    ``time.perf_counter()`` inside ``RAGPipeline.generate()``. Progress events
    emitted by nested LLM components (the transformer and agentic
    retrievers) run inside their stage timer, so the transformation/retrieval
    durations include any reporter overhead they incur.

    Stage timings include the first-use construction of that stage's lazy
    model, because the load happens inside the timed call. Each stage's own
    teardown is excluded: the timer is taken before ``_release`` runs.
    ``total_ms`` is taken after the generation stage's teardown, so it covers
    every teardown in addition to all stage work.

    Attributes
    ----------
    transformation_ms : float
        Duration of the ``_resolve_queries`` call, including any first-use
        model construction, excluding that stage's teardown. Exactly ``0.0``
        when the query transformation stage is disabled.
    retrieval_ms : float
        Duration of the ``_retrieve`` call, including the per-query retrieves,
        the round-robin merge and any retriever model construction, excluding
        that stage's teardown.
    generation_ms : float
        Duration of prompt building (``_build_prompt``) plus the LLM call
        (``_generate_answer``), including the LLM's first-use construction and
        excluding its teardown.
    total_ms : float
        Duration of the whole ``generate()`` call, from entry through the
        generation stage's teardown to return.
    """

    transformation_ms: float
    retrieval_ms: float
    generation_ms: float
    total_ms: float

    def to_dict(self) -> Dict[str, float]:
        """Return a JSON serializable dict representation.

        Returns
        -------
        Dict[str, float]
            The four timing fields, keyed by name in pipeline order.
        """
        return {
            "transformation_ms": self.transformation_ms,
            "retrieval_ms": self.retrieval_ms,
            "generation_ms": self.generation_ms,
            "total_ms": self.total_ms,
        }


@dataclass(frozen=True)
class ResolvedQueries:
    """Queries resolved by the optional transformation stage.

    Attributes
    ----------
    queries : List[str]
        The queries actually retrieved. Always non-empty: the transformed
        queries when the stage ran, or ``[input_message]`` when it is disabled.
    transformed_queries : List[str] or None
        The transformed queries, or ``None`` when no transformation ran.
    message : str
        Optional user-facing sentence the transformer produced. Empty when the
        transformer (or a legacy/plugin one) supplied none.
    justification : str
        Optional short rationale the transformer produced. Empty when absent.
    """

    queries: List[str]
    transformed_queries: Optional[List[str]]
    message: str = ""
    justification: str = ""


class QueryTraceEntry(TypedDict):
    """The trace entry of one retrieval query.

    Attributes
    ----------
    query : str
        The query that was retrieved.
    retriever : TraceNode
        The retriever's trace node for that query.
    """

    query: str
    retriever: TraceNode


class RerankStageTraceEntry(TypedDict):
    """The trace entry of the pool-reranking stage.

    Attributes
    ----------
    stage : str
        The stage name, ``TRACE_STAGE_RERANK``.
    reranker : TraceNode
        The reranker's trace node. Its ``pool`` lists every candidate it received.
    """

    stage: str
    reranker: TraceNode


#: One entry of the pipeline's trace: a query, or the reranking stage.
PipelineTraceEntry = QueryTraceEntry | RerankStageTraceEntry


@dataclass(frozen=True)
class RAGGenerationOutput:
    """Typed output from RAGPipeline.generate().

    Attributes
    ----------
    message : str
        The generated answer.
    chunks : Dict[str, ChunkReference]
        The retrieved chunks keyed by ``"<document_id>_<position>"``.
    queries : List[str]
        The queries used for retrieval (always a list; one element when the
        query transformation stage is disabled or when rewriting produces a
        single query).
    trace : List[PipelineTraceEntry]
        One trace node per query, in query order, each
        ``{"query": <query>, "retriever": <retriever trace node>}``, followed by
        an optional ``{"stage": "rerank", "reranker": <node>}`` entry when the
        transformation stage reranked the merged pool. The
        retriever nodes reference chunks by ``"<document_id>_<position>"`` —
        the same keys as ``chunks`` — so the frontend joins them without
        duplicating chunk payloads. Always a list.
    timings : PipelineStageTimings
        The per-stage wall-clock durations measured during the run.
    """

    message: str
    chunks: Dict[str, "ChunkReference"]
    queries: List[str]
    trace: List[PipelineTraceEntry]
    timings: PipelineStageTimings


@dataclass(frozen=True)
class RAGPipelineConfig:
    """Structured, validated representation of pipeline initialisation kwargs.

    Parses the raw kwargs dict once and provides typed field access,
    eliminating magic strings in the pipeline's __init__.
    """

    session_id: int
    db: Session
    component_registry: ComponentRegistry
    env_RAG_path: str  # noqa: N815
    documents: List[int]
    prompt: ModelRef
    chunking_model: ModelRef
    retriever_model: ModelRef
    generation_model: ModelRef
    query_transformation: Optional[ModelRef] = None

    @classmethod
    def from_kwargs(cls, **kwargs: Any) -> "RAGPipelineConfig":
        """Parse and validate raw kwargs into a RAGPipelineConfig.

        Args:
            **kwargs: Raw pipeline parameter dict containing infrastructure
                keys (session_id, db, component_registry, env_RAG_path),
                model keys (prompt, chunking_model, retriever_model,
                generation_model), the optional query_transformation model key,
                and the documents list.

        Returns:
            A validated RAGPipelineConfig instance.

        Raises:
            RAGPipelineConfigError: If required keys are missing, model
                refs are not dicts, model refs lack component/params, or
                unknown keys are present.
        """
        missing: List[str] = []
        for key in RAG_INFRA_KEYS:
            if key not in kwargs:
                missing.append(key)
        for key in RAG_PARAM_KEYS:
            if key not in kwargs:
                missing.append(key)
        if missing:
            raise RAGPipelineConfigError(
                f"Missing required parameters: {sorted(missing)}"
            )

        model_refs: Dict[str, ModelRef] = {}
        for key in RAG_MODEL_KEYS:
            raw = kwargs[key]
            if not isinstance(raw, dict):
                raise RAGPipelineConfigError(
                    f"'{key}' must be a dict, got {type(raw).__name__}"
                )
            if "component" not in raw:
                raise RAGPipelineConfigError(f"Missing 'component' in '{key}'")
            if "params" not in raw:
                raise RAGPipelineConfigError(f"Missing 'params' in '{key}'")
            model_refs[key] = ModelRef(
                component=raw["component"],
                params=raw["params"],
            )

        query_transformation_ref: Optional[ModelRef] = None
        raw_transformation = kwargs.get(RAG_PARAM_QUERY_TRANSFORMATION)
        if raw_transformation is not None:
            if not isinstance(raw_transformation, dict):
                raise RAGPipelineConfigError(
                    f"'{RAG_PARAM_QUERY_TRANSFORMATION}' must be a dict, got "
                    f"{type(raw_transformation).__name__}"
                )
            if "component" not in raw_transformation:
                raise RAGPipelineConfigError(
                    f"Missing 'component' in '{RAG_PARAM_QUERY_TRANSFORMATION}'"
                )
            if "params" not in raw_transformation:
                raise RAGPipelineConfigError(
                    f"Missing 'params' in '{RAG_PARAM_QUERY_TRANSFORMATION}'"
                )
            query_transformation_ref = ModelRef(
                component=raw_transformation["component"],
                params=raw_transformation["params"],
            )

        extra: set[str] = set(kwargs) - RAG_PARAM_KEYS_ALL
        if extra:
            log.warning(
                "Unknown parameters passed to RAGPipelineConfig.from_kwargs(): %s. "
                "These keys are not recognized and will cause the pipeline to fail. "
                "Check if session parameters contain extra metadata keys.",
                sorted(extra),
            )
            raise RAGPipelineConfigError(
                f"Unknown parameters: {sorted(extra)}. "
                "These keys are not recognized pipeline configuration parameters."
            )

        raw_documents = kwargs["documents"]
        if not isinstance(raw_documents, list):
            raise RAGPipelineConfigError(
                f"'documents' must be a list of integers, got "
                f"{type(raw_documents).__name__}."
            )
        try:
            documents = [int(document_id) for document_id in raw_documents]
        except (TypeError, ValueError) as exc:
            raise RAGPipelineConfigError(
                f"'documents' must be a list of integers, got {raw_documents!r}."
            ) from exc

        return cls(
            session_id=kwargs["session_id"],
            db=kwargs["db"],
            component_registry=kwargs["component_registry"],
            env_RAG_path=kwargs["env_RAG_path"],
            documents=documents,
            prompt=model_refs["prompt"],
            chunking_model=model_refs["chunking_model"],
            retriever_model=model_refs["retriever_model"],
            generation_model=model_refs["generation_model"],
            query_transformation=query_transformation_ref,
        )


class RAGPipeline(BaseGenerativeModel):
    """Retrieval-Augmented Generation pipeline.

    Receives dependencies injected — does not construct factories,
    repositories, or loaders. The caller (RAGJob) builds them from
    the current DB session and passes them in.

    Orchestrates: document loading → chunk-set creation → chunking →
    retrieval → prompt formatting → LLM generation.

    The stage LLMs (query transformation, retrieval evaluation and generation)
    are lazy proxies. Each one is constructed on first use inside its own stage
    and released when that stage ends, so the peak memory is the largest single
    model rather than the sum of all three.
    """

    def __init__(
        self,
        config: RAGPipelineConfig,
        pipeline_id: int,
        chunking_model_id: int,
        documents: Dict[int, SourceDocument],
        chunks: Dict[int, Dict[int, Chunk]],
        prompt_model: BasePrompt,
        chunking_model: BaseChunkingModel,
        retriever: BaseRetriever,
        llm_model: TextToTextGenerationTaskModel,
        query_transformation: Optional[BaseQueryTransformation] = None,
    ) -> None:
        """Initialise the RAG pipeline with fully constructed dependencies.

        Args:
            config: Validated pipeline configuration.
            pipeline_id: Database ID for the pipeline run.
            chunking_model_id: Database ID for the chunking model.
            documents: Mapping of document IDs to SourceDocument instances.
            chunks: Mapping of document IDs to their chunk dicts.
            prompt_model: The prompt template model.
            chunking_model: The chunking model instance.
            retriever: The retriever model instance. An agentic retriever
                holds its own lazy proxy, which the retrieval stage releases.
            llm_model: The text generation model, normally a lazy proxy whose
                real backend is constructed on first generation.
            query_transformation: Optional query transformation stage. When
                None, the current message is used directly as the search query.
        """
        self.session_id = config.session_id
        self.pipeline_id = pipeline_id
        self.chunking_model_id = chunking_model_id
        self.documents_ids = config.documents
        self.documents = documents
        self.prompt_model = prompt_model
        self.chunking_model = chunking_model
        self.chunks = chunks
        self.retriever = retriever
        self.llm_model = llm_model
        self.query_transformation = query_transformation

    def _configured_reranker(self) -> Optional[ChunkScorer]:
        """Return the reranker retriever owned by the transformation stage.

        The reranker belongs to the transformer, not to the pipeline: it orders
        the merged chunks of every transformed query against the original user
        message, which only the stage knows.

        Returns
        -------
        Optional[ChunkScorer]
            The transformer's ``reranker``, or ``None`` when the transformation
            stage is disabled or carries no reranker.
        """
        if self.query_transformation is None:
            return None
        return self.query_transformation.reranker

    def multi_query_retrieval(
        self, queries: List[str], original_message: str
    ) -> Tuple[List[Chunk], List[PipelineTraceEntry]]:
        """Retrieve for every query, merge the results and optionally rerank.

        This is the pipeline's ONLY retrieval path: a plain one-element query
        list (the raw message when the transformation stage is disabled, or a
        single rewrite) goes through the same per-query retrieve plus merge as
        an n-element list. Merging a single list is effectively a no-op —
        ``merge_round_robin`` preserves its content and order — while an
        n-element list is interleaved round-robin and de-duplicated by
        ``(document_id, document_position)``.

        When the transformer carries a reranker and there is more than one
        query, the merged pool is then ordered against ``original_message`` and
        trimmed to the reranker's own ``top_k``. A single query merges nothing,
        so the retriever's own order is kept rather than being overridden by a
        bi-encoder. Without a reranker the merged pool is returned untouched.

        Each query is retrieved independently. A failure on any query aborts
        the whole retrieval with a wrapped error, so callers see one consistent
        failure mode.

        Parameters
        ----------
        queries : List[str]
            The search queries, in priority order. Always non-empty.
        original_message : str
            The current user message the pool is reranked against. Only used
            when the transformer carries a reranker.

        Returns
        -------
        Tuple[List[Chunk], List[PipelineTraceEntry]]
            The round-robin merged, de-duplicated (and, when a reranker is
            configured, reranked) chunks and one trace entry per query (plus a
            final rerank entry when a reranker ran) —
            ``{"query": <query>, "retriever": <trace node>}`` — in query order.

        Raises
        ------
        RAGPipelineRuntimeError
            If any underlying retrieval or the pool reranking fails.
        """
        retrieved_lists: List[List[Chunk]] = []
        trace: List[PipelineTraceEntry] = []
        for query in queries:
            try:
                result = self.retriever.retrieve(query)
                if not isinstance(result, RetrievalResult):
                    raise TypeError(
                        "retrieve() must return a RetrievalResult, got "
                        f"{type(result).__name__}."
                    )
            except Exception as e:
                raise RAGPipelineRuntimeError(
                    f"Document retrieval failed: {str(e)}"
                ) from e
            retrieved_lists.append(result.chunks)
            trace.append({"query": query, "retriever": result.trace})
        merged = self.retriever.collapse_overlapping_chunks(
            merge_round_robin(retrieved_lists)
        )
        if len(queries) < 2:
            return merged, trace
        return self._rerank_pool(merged, trace, original_message)

    def _rerank_pool(
        self,
        pool: List[Chunk],
        trace: List[PipelineTraceEntry],
        original_message: str,
    ) -> Tuple[List[Chunk], List[PipelineTraceEntry]]:
        """Order the merged pool with the stage's reranker, when configured.

        Parameters
        ----------
        pool : List[Chunk]
            The merged, de-duplicated chunks of every query.
        trace : List[PipelineTraceEntry]
            The per-query trace entries, kept in front of the reranking entry.
        original_message : str
            The current user message the reranker ranks against.

        Returns
        -------
        Tuple[List[Chunk], List[PipelineTraceEntry]]
            The pool and the trace unchanged when no reranker is configured;
            otherwise the reranked pool and the trace followed by one
            ``{"stage": "rerank", "reranker": <node>}`` entry. The node is a
            retriever trace node whose ``chunks`` are the kept chunks and
            whose ``pool`` lists every candidate the reranker received.

        Raises
        ------
        RAGPipelineRuntimeError
            If the reranker fails while ordering the pool, including when it
            could not score every chunk of it, or if its trace node cannot be
            built.
        """
        reranker = self._configured_reranker()
        if reranker is None:
            return pool, trace
        try:
            reranked = reranker.rerank_chunks(pool, original_message)
        except Exception as e:
            raise RAGPipelineRuntimeError(
                f"Failed during pool reranking: {str(e)}"
            ) from e
        pool_refs = [chunk_ref(chunk) for chunk in pool]
        try:
            node = reranker.build_trace_node(reranked, {TRACE_POOL: pool_refs})
        except Exception as e:
            raise RAGPipelineRuntimeError(
                f"Failed to describe the pool reranker in the trace: {str(e)}"
            ) from e
        stage: RerankStageTraceEntry = {"stage": TRACE_STAGE_RERANK, "reranker": node}
        return reranked, [*trace, stage]

    def _build_chunk_references(
        self,
        chunks: List[Chunk],
    ) -> Tuple[str, Dict[str, ChunkReference]]:
        """Build a text block and reference map from retrieved chunks.

        Args:
            chunks: Chunks returned by the retriever.

        Returns:
            Joined chunk texts and a mapping from chunk key to
            ChunkReference.
        """
        chunks_texts: List[str] = []
        chunk_dict: Dict[str, ChunkReference] = {}
        for retrieved_chunk in chunks:
            document_id: int = retrieved_chunk.document_id
            document: SourceDocument | None = self.documents.get(document_id)
            if document is None:
                raise RAGPipelineRuntimeError(
                    f"Document with ID {document_id} not found in pipeline documents."
                )
            chunk_position: int = retrieved_chunk.document_position
            chunk_text: str = retrieved_chunk.text
            page = retrieved_chunk.page
            ref: str = chunk_ref(retrieved_chunk)
            if ref in chunk_dict:
                # A chunk returned twice keeps its first number so every
                # number written in the prompt has exactly one reference.
                continue
            citation_number = FIRST_CITATION_NUMBER + len(chunk_dict)
            chunk_dict[ref] = ChunkReference(
                document_id=document_id,
                document_name=document.file_name,
                document_position=chunk_position,
                text=chunk_text,
                page=page,
                source_positions=retrieved_chunk.source_positions,
                citation_number=citation_number,
            )
            location = f", page {page}" if page is not None else ""
            marker = CITATION_MARKER_TEMPLATE.format(number=citation_number)
            chunks_texts.append(
                f"{marker} Document {document.file_name}{location}, "
                f"{_chunk_label(retrieved_chunk)}, text:\n {chunk_text}"
            )
        return "\n\n".join(chunks_texts), chunk_dict

    def _extract_input(
        self,
        input_data: Tuple[Dict[str, str], ...],
    ) -> Tuple[str, Tuple[Dict[str, str], ...]]:
        """Validate the chat input and split message from history.

        Parameters
        ----------
        input_data : Tuple[Dict[str, str], ...]
            Chat-format input with history as earlier entries and the current
            user message as the last entry.

        Returns
        -------
        Tuple[str, Tuple[Dict[str, str], ...]]
            The current user message and the preceding history entries.

        Raises
        ------
        RAGPipelineInputError
            If input_data is empty or malformed.
        """
        if not input_data:
            raise RAGPipelineInputError("input_data must not be empty.")
        try:
            input_dict: Dict[str, str] = input_data[-1]
            input_message: str = input_dict["content"]
        except (KeyError, IndexError, TypeError) as e:
            raise RAGPipelineInputError(
                f"Malformed input_data: expected Tuple[Dict[str, str], ...] "
                f"with a 'content' key in the last entry, got {type(input_data)}: {e}"
            ) from e
        return input_message, tuple(input_data[:-1])

    def _resolve_queries(
        self,
        input_message: str,
        history: Tuple[Dict[str, str], ...],
    ) -> ResolvedQueries:
        """Resolve the retrieval queries from the optional transformation stage.

        Parameters
        ----------
        input_message : str
            The current user message.
        history : Tuple[Dict[str, str], ...]
            Prior conversation entries, forwarded to the transformer.

        Returns
        -------
        ResolvedQueries
            The resolved queries plus the optional narrative the transformer
            produced. ``queries`` is always a non-empty list — the transformed
            queries when the stage ran, or the one-element ``[input_message]``
            when it is disabled. ``transformed_queries`` is ``None`` when no
            transformation ran.

        Raises
        ------
        RAGQueryTransformationError
            If the transformation fails or returns no queries. The stage's
            component-level error is kept as the ``__cause__`` of the wrapper,
            so a caller can tell a configuration failure from an unparseable
            output without losing the original traceback.
        """
        if self.query_transformation is None:
            return ResolvedQueries(queries=[input_message], transformed_queries=None)
        try:
            transformation_result = self.query_transformation.transform(
                message=input_message, history=list(history)
            )
        except RAGTransformationError as e:
            raise RAGQueryTransformationError(
                f"Query transformation failed: {str(e)}"
            ) from e
        except RAGQueryTransformationError:
            # Already the stage-level typed error; wrapping it again would
            # stack a second "Query transformation failed" prefix.
            raise
        except Exception as e:
            raise RAGQueryTransformationError(
                f"Query transformation failed: {str(e)}"
            ) from e
        raw_queries = transformation_result.queries
        if not isinstance(raw_queries, list) or not raw_queries:
            raise RAGQueryTransformationError(
                "Query transformation returned no queries."
            )
        transformed_queries = list(raw_queries)
        return ResolvedQueries(
            queries=transformed_queries,
            transformed_queries=transformed_queries,
            message=normalize_progress_text(transformation_result.message),
            justification=normalize_progress_text(transformation_result.justification),
        )

    def _retrieve(
        self, queries: List[str], original_message: str
    ) -> Tuple[List[Chunk], List[PipelineTraceEntry]]:
        """Retrieve chunks through the pipeline's single retrieval path.

        Parameters
        ----------
        queries : List[str]
            The non-empty query list to retrieve for.
        original_message : str
            The current user message the optional reranker ranks against.

        Returns
        -------
        Tuple[List[Chunk], List[PipelineTraceEntry]]
            Merged, de-duplicated (and possibly reranked) chunks and the
            per-query trace entries.

        Raises
        ------
        RAGPipelineRuntimeError
            If retrieval fails.
        """
        try:
            return self.multi_query_retrieval(queries, original_message)
        except RAGPipelineRuntimeError:
            # Already the retriever's wrapped failure; re-wrapping it would
            # stack two prefixes ("Failed during retrieval: Document
            # retrieval failed: ...") over the same root cause.
            raise
        except Exception as e:
            raise RAGPipelineRuntimeError(f"Failed during retrieval: {str(e)}") from e

    def _build_prompt(
        self,
        input_message: str,
        chunks: List[Chunk],
        transformed_queries: Optional[List[str]],
    ) -> Tuple[str, Dict[str, ChunkReference]]:
        """Build chunk references and render the prompt.

        Parameters
        ----------
        input_message : str
            The current user message.
        chunks : List[Chunk]
            The retrieved chunks.
        transformed_queries : List[str] or None
            The transformed queries, or None when no transformation ran. The
            prompt's optional ``{queries}`` placeholder receives their joined
            form, or None so an untransformed run sends no transformed queries.

        Returns
        -------
        Tuple[str, Dict[str, ChunkReference]]
            The rendered prompt and the chunk reference map.

        Raises
        ------
        RAGPipelineRuntimeError
            If chunk rendering or prompt formatting fails.
        """
        try:
            chunks_text: str
            chunk_dict: Dict[str, ChunkReference]
            chunks_text, chunk_dict = self._build_chunk_references(chunks)
            if transformed_queries is not None:
                queries_value: Optional[str] = "; ".join(transformed_queries)
            else:
                queries_value = None
            prompt: str = self.prompt_model.format(
                input=input_message,
                chunks=chunks_text,
                queries=queries_value,
            )
            return prompt, chunk_dict
        except Exception as e:
            raise RAGPipelineRuntimeError(
                f"Failed during prompt formatting: {str(e)}"
            ) from e

    def _generate_answer(
        self,
        history: Tuple[Dict[str, str], ...],
        prompt: str,
    ) -> str:
        """Call the LLM and return its first output message.

        Parameters
        ----------
        history : Tuple[Dict[str, str], ...]
            Prior conversation entries.
        prompt : str
            The rendered RAG prompt to send as the current user message.

        Returns
        -------
        str
            The generated answer.

        Raises
        ------
        RAGPipelineRuntimeError
            If the LLM fails or returns an unexpected payload.
        """
        try:
            model_input: List[Dict[str, str]] = list(history) + [
                {"role": "user", "content": prompt}
            ]
            # NOTE: Output is not streamed — the user waits for the full response.
            output: List[Any] = self.llm_model.generate(model_input)
            if not output:
                raise RAGPipelineRuntimeError("LLM model returned empty output list.")
            raw_message = output[0]
            if not isinstance(raw_message, str):
                raise RAGPipelineRuntimeError(
                    f"LLM output is not a string, got {type(raw_message).__name__}"
                )
            return raw_message
        except RAGPipelineRuntimeError:
            raise
        except Exception as e:
            raise RAGPipelineRuntimeError(
                f"Failed during LLM generation: {str(e)}"
            ) from e

    @staticmethod
    def _release(stage_model: Closeable | None) -> None:
        """Release a stage model without letting cleanup mask a failure.

        Parameters
        ----------
        stage_model : Any
            Model or component that may expose a ``close`` lifecycle hook.

        Returns
        -------
        None
            Nothing. An absent stage (no reranker configured) is skipped; a
            close error is logged as a warning, so teardown never replaces the
            stage's own failure.

        Raises
        ------
        AttributeError
            If the stage model has no ``close`` hook. Every stage model declares
            one, so a missing hook is a programming error and is not skipped.
        """
        if stage_model is None:
            return
        # Read outside the try: a stage model without a close() hook is a
        # programming error and raises AttributeError instead of being logged.
        close = stage_model.close
        try:
            close()
        except Exception:
            log.warning("Error closing RAG stage model.", exc_info=True)

    def _run_transformation_stage(
        self, input_message: str, history: Tuple[Dict[str, str], ...]
    ) -> Tuple[ResolvedQueries, float]:
        """Run the query transformation stage and time it.

        Teardown happens after the stage timing, so releasing weights is not
        charged to the returned duration; any first-use model construction
        inside the stage is included.

        Parameters
        ----------
        input_message : str
            The current user message.
        history : Tuple[Dict[str, str], ...]
            The prior conversation turns.

        Returns
        -------
        Tuple[ResolvedQueries, float]
            The resolved queries and the stage duration in milliseconds.
        """
        if self.query_transformation is not None:
            report_progress(RAG_PROGRESS_STAGE_TRANSFORMING)
        started_at = time.perf_counter()
        try:
            resolved = self._resolve_queries(input_message, history)
        finally:
            elapsed_ms = (time.perf_counter() - started_at) * 1000.0
            if self.query_transformation is not None:
                self._release(self.query_transformation)
        return resolved, elapsed_ms

    def _release_retrieval_stage(self) -> None:
        """Release the retriever and the reranker the transformer owns."""
        self._release(self.retriever)
        self._release(self._configured_reranker())

    def generate(
        self,
        input_data: Tuple[Dict[str, str], ...],
        progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> RAGGenerationOutput:
        """Run the full RAG pipeline: retrieve, format, and generate.

        The retrieval path is uniform: a one-element query list (the raw
        message when the transformation stage is disabled, or a single rewrite)
        goes through the same per-query retrieval and merge as an n-element
        list.

        Every stage's LLM is lazy: the stage loads it on first use and closes
        it as soon as the stage's timing has been taken. The transformation,
        retrieval and generation models are therefore never resident at the
        same time, and the proxies remain reusable for the next call. Each
        stage's timing includes its first-use model construction and excludes
        its teardown; ``total_ms`` includes every teardown.

        Args:
            input_data: Chat-format input with history as earlier entries
                and the current user message as the last entry.
            progress_callback: Optional reporter invoked with one small payload
                per pipeline stage (shapes documented in ``RAG_constants``).
                When None no progress is reported. The reporter MUST NOT raise:
                its exceptions are not swallowed, so a raising reporter aborts
                the run.

        Returns:
            The generated message, the chunks used for retrieval, the queries
            the retrieval ran over (always a list), the per-query trace
            entries, and the per-stage timings.

        Raises:
            RAGPipelineInputError: If input_data is empty or malformed.
            RAGPipelineRuntimeError: If any pipeline stage fails.
        """
        with progress_scope(progress_callback):
            started_at = time.perf_counter()
            try:
                input_message, history = self._extract_input(input_data)
                resolved, transformation_ms = self._run_transformation_stage(
                    input_message, history
                )
                report_progress(
                    RAG_PROGRESS_STAGE_RETRIEVING,
                    message=resolved.message,
                    justification=resolved.justification,
                    **{RAG_PROGRESS_QUERIES_KEY: list(resolved.queries)},
                )
                retrieval_started_at = time.perf_counter()
                try:
                    chunks, trace = self._retrieve(resolved.queries, input_message)
                finally:
                    retrieval_ms = (time.perf_counter() - retrieval_started_at) * 1000.0
                    # The transformer is released at the end of its own stage,
                    # but the reranker it owns is used by the retrieval stage,
                    # so its teardown belongs here.
                    self._release_retrieval_stage()
                # Report BEFORE taking the generation start timestamp: the
                # reporter may open a DB session and commit, and that overhead
                # must not be charged to generation_ms (which measures only
                # prompt build + LLM). Progress events emitted by nested LLM
                # components do run inside their own stage timer; see
                # PipelineStageTimings.
                report_progress(RAG_PROGRESS_STAGE_GENERATING)
                generation_started_at = time.perf_counter()
                try:
                    prompt, chunk_dict = self._build_prompt(
                        input_message, chunks, resolved.transformed_queries
                    )
                    raw_message = self._generate_answer(history, prompt)
                    valid_numbers = {
                        reference.citation_number for reference in chunk_dict.values()
                    }
                    invalid_numbers = find_invalid_citations(
                        extract_citation_numbers(raw_message), valid_numbers
                    )
                    if invalid_numbers:
                        # Not fatal: the answer may quote a document's own
                        # bracketed footnotes, and the frontend shows an
                        # unmatched marker as plain text.
                        log.warning(
                            "%s The markers are kept as plain text.",
                            describe_invalid_citations(invalid_numbers, valid_numbers),
                        )
                finally:
                    generation_ms = (
                        time.perf_counter() - generation_started_at
                    ) * 1000.0
                    # Take total_ms after the generation teardown so it covers
                    # every stage's release, not just their work.
                    self._release(self.llm_model)
                    total_ms = (time.perf_counter() - started_at) * 1000.0
                timings = PipelineStageTimings(
                    transformation_ms=(
                        0.0 if self.query_transformation is None else transformation_ms
                    ),
                    retrieval_ms=retrieval_ms,
                    generation_ms=generation_ms,
                    total_ms=total_ms,
                )
                return RAGGenerationOutput(
                    message=raw_message,
                    chunks=chunk_dict,
                    queries=resolved.queries,
                    trace=trace,
                    timings=timings,
                )
            finally:
                # Safety net: an early failure (input parsing, a reporter, a
                # stage) must not leave a loaded model behind. Releases are
                # idempotent, so already-closed stages are no-ops.
                self._release(self.query_transformation)
                self._release_retrieval_stage()
                self._release(self.llm_model)
