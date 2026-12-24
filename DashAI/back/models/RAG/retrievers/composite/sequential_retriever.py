from typing import ClassVar, List, Tuple

from DashAI.back.core.schema_fields import (
    component_field,
    list_field,
    schema_field,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.exceptions import (
    RAGRetrieverEmptyChildrenError,
    RAGRetrieverError,
)
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.capabilities import ChunkScorer
from DashAI.back.models.RAG.retrievers.composite.composite_retriever import (
    CompositeRetriever,
)
from DashAI.back.models.RAG.retrievers.exceptions import CompositeValidationError
from DashAI.back.models.RAG.retrievers.retrieval_expansion import (
    RetrievalExpansionSchema,
)
from DashAI.back.models.RAG.retrievers.retrieval_result import RetrievalResult


class SequentialRetrieverSchema(RetrievalExpansionSchema):
    """Schema for :class:`SequentialRetriever`.

    Attributes:
        children: Ordered list of at least 2 child retrievers.
    """

    children: schema_field(
        list_field(component_field(parent="BaseRetriever"), min_items=2),
        placeholder=[],
        description=MultilingualString(
            en="Ordered list of child retrievers. The first child retrieves"
            " broadly; each subsequent child reranks and tightens the"
            " results.",
            es="Lista ordenada de recuperadores hijos. El primero recupera"
            " ampliamente; cada hijo subsiguiente reordena y ajusta los"
            " resultados.",
            pt="Lista ordenada de recuperadores filhos. O primeiro recupera"
            " amplamente; cada filho subsequente reordena e ajusta os"
            " resultados.",
            de="Geordnete Liste der Kind-Retriever. Der erste ruft breit ab;"
            " jedes nachfolgende Kind bewertet neu und verengt die"
            " Ergebnisse.",
            zh="子检索器的有序列表。第一个检索器广泛检索；"
            "每个后续子检索器重新排序并收窄结果。",
        ),
        alias=MultilingualString(
            en="Child retrievers",
            es="Recuperadores hijos",
            pt="Recuperadores filhos",
            de="Untergeordnete Retriever",
            zh="子检索器",
        ),
    )  # type: ignore


class SequentialRetriever(CompositeRetriever, ChunkScorer):
    """Queries multiple retrievers in sequence, re-ranking at each step.

    Each stage narrows the result set by requiring strictly decreasing
    ``top_k`` values.  The last child is the authoritative scorer.
    """

    SCHEMA = SequentialRetrieverSchema
    HONORS_TOP_K: ClassVar[bool] = False

    #: Parent of the first child, which retrieves broadly.
    FIRST_CHILD_PARENT: ClassVar[type[BaseRetriever]] = BaseRetriever
    #: Parent of every later child, which re-ranks what the first one returned.
    LATER_CHILDREN_PARENT: ClassVar[type[BaseRetriever]] = ChunkScorer

    DISPLAY_NAME: str = MultilingualString(
        en="Sequential Retriever",
        es="Recuperador Secuencial",
        pt="Recuperador Sequencial",
        de="Sequentieller Retriever",
        zh="顺序检索器",
    )
    DESCRIPTION: str = MultilingualString(
        en="Queries multiple retrievers in sequence, reranking at each step.",
        es="Consulta múltiples recuperadores en secuencia, reordenando en cada paso.",
        pt="Consulta vários recuperadores em sequência, reordenando em cada etapa.",
        de="Fragt mehrere Retriever nacheinander ab und bewertet bei jedem"
        " Schritt neu.",
        zh="按顺序查询多个检索器，并在每一步重新排序。",
    )

    def __init__(self, **kwargs):
        """Initialize and validate the sequential cascade.

        Args:
            **kwargs: Must contain a ``children`` key with at least 2
                :class:`BaseRetriever` instances.

        Raises:
            CompositeValidationError: If ``top_k`` values are not strictly
                decreasing.
        """
        super().__init__(**kwargs)
        self._validate()

    def _validate(self) -> None:
        """Validate cascade constraints on children.

        Checks that ``top_k`` values are strictly decreasing so each
        stage narrows the result set.  No type restrictions — any
        ``BaseRetriever`` subclass is allowed as a child (Composite
        pattern).

        Raises:
            CompositeValidationError: If child ``top_k`` values are not
                strictly decreasing.
        """
        if len(self._children) < 2:
            return

        children_k = [c.retrieval_top_k for c in self._children]
        for i in range(1, len(children_k)):
            if children_k[i] >= children_k[i - 1]:
                raise CompositeValidationError(
                    f"Cascade requires strictly decreasing top_k. "
                    f"Child {i} top_k={children_k[i]} >= "
                    f"child {i - 1} top_k={children_k[i - 1]}"
                )

    @classmethod
    def child_parent(cls, index: int) -> type[BaseRetriever]:
        """Return the parent class the child at *index* must derive from.

        The first child retrieves broadly and may be any retriever. Every later
        child re-ranks the results it receives, so it must be a chunk scorer.
        The schema shows ``BaseRetriever`` for every position because a
        positional rule cannot be expressed there; the rule is enforced when the
        configuration is validated.

        Args:
            index: Zero-based position of the child in ``children``.

        Returns:
            The class the child must derive from.
        """
        if index == 0:
            return cls.FIRST_CHILD_PARENT
        return cls.LATER_CHILDREN_PARENT

    def retrieve(self, query: str, top_k: int | None = None) -> RetrievalResult:
        """Retrieve chunks through the sequential cascade.

        The first child performs a broad retrieval; each subsequent child
        re-ranks the results and narrows to its ``top_k``. Only the first child
        actually retrieves, so the trace node's ``children`` list holds that
        single child's trace node (re-rank stages use ``score_chunks`` and
        produce no retrieval trace).

        Args:
            query: The search query string.
            top_k: Must be ``None``; the output size is the last child's
                configured size, so an override raises RAGRetrieverError.

        Returns:
            A :class:`RetrievalResult` of the chunks after all stages and the
            cascade's trace node.

        Raises:
            RAGRetrieverError: If any chunk has a ``None`` ID.
        """
        self._check_top_k_honored(top_k)
        first_result = self.retrieve_child(self._first_child(), query, top_k)
        results = first_result.chunks

        for c in results:
            if c.id is None:
                raise RAGRetrieverError(
                    "Chunk with None id encountered in SequentialRetriever. "
                    "Chunks must be persisted before sequential retrieval."
                )

        for child in self._children[1:]:
            chunk_ids = [c.id for c in results]
            scored = child.score_chunks(chunk_ids, query)
            scored = scored[: child.retrieval_top_k]
            id_to_chunk = {c.id: c for c in results}
            results = [id_to_chunk[cid] for cid, _ in scored]

        return self._result(results, [first_result.trace])

    def score_chunks(self, chunk_ids: List[int], query: str) -> List[Tuple[int, float]]:
        """Score chunks by delegating to the last child in the cascade.

        The last child produces the final ranking, so it is the
        authoritative scorer.

        Args:
            chunk_ids: List of chunk IDs to score.
            query: The search query string.

        Returns:
            A list of ``(chunk_id, distance)`` tuples sorted by distance.

        Raises:
            RAGRetrieverEmptyChildrenError: If the cascade has no children.
        """
        return self._last_child().score_chunks(chunk_ids, query)

    @property
    def retrieval_top_k(self) -> int:
        """Return the ``top_k`` of the last (most restrictive) child.

        Returns:
            The ``top_k`` of the last child.

        Raises:
            RAGRetrieverEmptyChildrenError: If the cascade has no children.
        """
        return self._last_child().retrieval_top_k

    def _first_child(self) -> BaseRetriever:
        """Return the first child, the stage that performs the broad retrieval.

        Raises:
            RAGRetrieverEmptyChildrenError: If the cascade has no children. The
                schema requires at least two, so an empty cascade is a broken
                configuration and is never answered with a default.
        """
        if not self._children:
            raise RAGRetrieverEmptyChildrenError(
                f"{type(self).__name__} has no children; it needs at least one."
            )
        return self._children[0]

    def _last_child(self) -> BaseRetriever:
        """Return the last child, the cascade's authoritative stage.

        Raises:
            RAGRetrieverEmptyChildrenError: If the cascade has no children. The
                schema requires at least two, so an empty cascade is a broken
                configuration and is never answered with a default.
        """
        if not self._children:
            raise RAGRetrieverEmptyChildrenError(
                f"{type(self).__name__} has no children; it needs at least one."
            )
        return self._children[-1]
