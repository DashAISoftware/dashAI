"""Typed results of :meth:`BaseRetriever.retrieve` and the trace node they carry.

Every retriever's ``retrieve()`` returns a :class:`RetrievalResult`: the chunks
it returns, ordered by relevance, and a :class:`TraceNode` describing the run.

The trace node is serialized to JSON by the pipeline (it is the ``Trace`` output
row), so the TypedDicts here describe the dict shape the builders already write.
They do not change it: the keys, their order and their values are the ones the
builders produce, which keeps the stored and streamed JSON byte-identical.
"""

from dataclasses import dataclass
from typing import Any, Dict, List, NotRequired, TypedDict

from DashAI.back.models.RAG.documents import Chunk
from DashAI.back.models.RAG.RAG_constants import CHILDREN_KEY

#: Schema summary field names.
SCHEMA_CLASS = "class"
SCHEMA_PARAMS = "params"
SCHEMA_CHILDREN = "children"

#: Trace node keys populated from the retriever itself.
TRACE_NAME = "name"
TRACE_CHUNKS = "chunks"
TRACE_DESCRIPTION = "description"
TRACE_REPRESENTATION = "representation"
TRACE_SCHEMA_SUMMARY = "schema_summary"

#: Trace node keys a technique adds through :class:`TraceExtension`.
TRACE_CHILDREN = CHILDREN_KEY
TRACE_APPLIED_TOP_K = "applied_top_k"
TRACE_ROUNDS = "rounds"
TRACE_SCORES = "scores"
TRACE_SELECTION = "selection"
TRACE_POOL = "pool"

#: Recursive, JSON-serializable summary of a configured retriever.
SchemaSummary = TypedDict(
    "SchemaSummary",
    {
        SCHEMA_CLASS: str,
        SCHEMA_PARAMS: Dict[str, Any],
        SCHEMA_CHILDREN: NotRequired[List["SchemaSummary"]],
    },
)


class ScoreEntry(TypedDict):
    """One cross-encoder score in a reranker's trace.

    Attributes
    ----------
    ref : str
        The chunk reference, ``"<document_id>_<position>"``.
    score : float
        The relevance score the cross-encoder gave the chunk.
    """

    ref: str
    score: float


class ConsultationEntry(TypedDict):
    """One child consultation of an ensemble round.

    Attributes
    ----------
    index : int
        The 1-based position of the consulted child.
    name : str
        The class name of the consulted child.
    requested_top_k : int
        The cumulative size requested from the child.
    applied_top_k : int | None
        The size the child applied, or ``None`` when it sized its own output.
    returned : int
        The number of chunks the child returned.
    added : int
        The number of chunks the pool gained from this call.
    """

    index: int
    name: str
    requested_top_k: int
    applied_top_k: int | None
    returned: int
    added: int


class RerankSelection(TypedDict):
    """The selection summary an agentic reranker records in its trace.

    Attributes
    ----------
    candidates : int
        The number of candidates the reranker received after de-duplication.
    top_k : int
        The reranker's final budget.
    selected : List[int]
        The 1-based indices of the selected candidates, in selection order.
    llm_used : bool
        Whether the model made the selection (``False`` when it was skipped).
    message : str
        The model's optional narrative, empty when there is none.
    justification : str
        The model's optional justification, empty when there is none.
    dropped_operations : List[str]
        The model's operations that were rejected, in order.
    """

    candidates: int
    top_k: int
    selected: List[int]
    llm_used: bool
    message: str
    justification: str
    dropped_operations: List[str]


class AgenticRound(TypedDict, total=False):
    """One retrieval round of an agentic loop.

    The verdict and action maps are present on every round. The narrative and
    the applied state are present only when the round was evaluated. The
    single-child loop adds the delegation fields (``name`` to ``added``); the
    ensemble adds ``calls`` and, on its first round, the ``planning_*`` keys.

    Attributes
    ----------
    round : int
        One-based round number.
    verdict : bool | None
        Whether the evaluator judged the pool sufficient, or ``None`` when the
        round was not evaluated.
    call_retrievers : Dict[int, int]
        The child consultations requested, by 1-based child index.
    request_specific_chunks : Dict[int, List[int]]
        The chunk identities requested per child index.
    discard_specific_chunks : Dict[int, List[int]]
        The chunk identities discarded per child index.
    applied : bool
        Whether the round's action maps were applied to the pool.
    dropped_operations : List[str]
        The operations the evaluator proposed and the loop rejected.
    message : str
        The evaluator's narrative for this round.
    justification : str
        The evaluator's justification for this round.
    planning_message : str
        The ensemble's planning narrative, recorded on its first round.
    planning_justification : str
        The ensemble's planning justification, recorded on its first round.
    planning_call_retrievers : Dict[int, int]
        The ensemble's planned consultations, recorded on its first round.
    planning_dropped_operations : List[str]
        The operations the ensemble's planning rejected.
    calls : List[ConsultationEntry]
        The ensemble's consultations in this round.
    name : str
        The class name of the delegated child (single-child loop).
    requested_top_k : int | None
        The cumulative size requested from the child (single-child loop).
    applied_top_k : int | None
        The size the child applied (single-child loop).
    returned : int
        The number of chunks the child returned (single-child loop).
    added : int
        The number of chunks the pool gained (single-child loop).
    """

    round: int
    verdict: bool | None
    call_retrievers: Dict[int, int]
    request_specific_chunks: Dict[int, List[int]]
    discard_specific_chunks: Dict[int, List[int]]
    applied: bool
    dropped_operations: List[str]
    message: str
    justification: str
    planning_message: str
    planning_justification: str
    planning_call_retrievers: Dict[int, int]
    planning_dropped_operations: List[str]
    calls: List[ConsultationEntry]
    name: str
    requested_top_k: int | None
    applied_top_k: int | None
    returned: int
    added: int


class TraceExtension(TypedDict, total=False):
    """The technique-specific keys a retriever adds to its trace node.

    Each key is present only for the retrievers that set it:

    * ``children``: composites, the child trace nodes in execution order.
    * ``applied_top_k``: the agentic reranker, the size its child applied.
    * ``rounds``: the agentic loops, one :class:`AgenticRound` per round.
    * ``scores``: the cross-encoder, its scored candidates.
    * ``selection``: the agentic reranker, its selection summary.
    * ``pool``: the pipeline's pool reranker, every candidate it received.
    """

    children: List["TraceNode"]
    applied_top_k: int | None
    rounds: List[AgenticRound]
    scores: List[ScoreEntry]
    selection: RerankSelection
    pool: List[str]


class TraceNode(TraceExtension):
    """The trace node describing one run of a retriever.

    Attributes
    ----------
    name : str
        The class name of the retriever.
    chunks : List[str]
        The chunk references, ``"<document_id>_<position>"``, in retrieval order.
    schema_summary : SchemaSummary
        The configured retriever's schema summary. Always present.
    description : Dict[str, str]
        The localized description, when the class has one.
    representation : Dict[str, str]
        The localized representation, when it renders from the configuration.
    """

    name: str
    chunks: List[str]
    schema_summary: SchemaSummary
    description: NotRequired[Dict[str, str]]
    representation: NotRequired[Dict[str, str]]


@dataclass(frozen=True)
class RetrievalResult:
    """The output of one :meth:`BaseRetriever.retrieve` call.

    Attributes
    ----------
    chunks : List[Chunk]
        The retrieved chunks, ordered by relevance.
    trace : TraceNode
        The trace node describing this retriever's run.
    """

    chunks: List[Chunk]
    trace: TraceNode
