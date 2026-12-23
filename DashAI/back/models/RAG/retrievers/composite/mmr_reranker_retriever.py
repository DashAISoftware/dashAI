import logging
from typing import ClassVar, Dict, Final, List, Tuple, cast

import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

from DashAI.back.core.schema_fields import (
    component_field,
    float_field,
    int_field,
    list_field,
    schema_field,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.documents import Chunk
from DashAI.back.models.RAG.exceptions import RAGRetrieverError
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.capabilities import ChunkScorer
from DashAI.back.models.RAG.retrievers.composite.composite_retriever import (
    CompositeRetriever,
)
from DashAI.back.models.RAG.retrievers.dense.dense_embedding_retriever import (
    DenseEmbeddingRetriever,
)
from DashAI.back.models.RAG.retrievers.retrieval_expansion import (
    TOP_K_FIELD,
    RetrievalExpansionSchema,
)
from DashAI.back.models.RAG.retrievers.retrieval_result import (
    RetrievalResult,
    TraceNode,
)

log = logging.getLogger(__name__)


#: Schema param name of the trade-off between relevance and diversity.
MMR_LAMBDA_FIELD: Final[str] = "mmr_lambda"


class MMRRerankerRetrieverSchema(RetrievalExpansionSchema):
    """Schema for :class:`MMRRerankerRetriever`.

    Attributes:
        mmr_lambda: Trade-off between relevance and diversity.
        top_k: Final number of chunks to select. The candidate set size is
            determined by the child retriever's own ``top_k``; the reranker
            only selects ``top_k`` of them.
        children: Exactly one dense embedding retriever whose results are
            reranked. MMR needs the child's chunk vectors, so only a dense
            embedding retriever can be the child.
    """

    mmr_lambda: schema_field(
        float_field(ge=0.0, le=1.0),
        placeholder=0.5,
        description=MultilingualString(
            en="Trade-off between relevance (1.0) and diversity (0.0).",
            es="Compromiso entre relevancia (1.0) y diversidad (0.0).",
            pt="Compromisso entre relevância (1.0) e diversidade (0.0).",
            de="Abwägung zwischen Relevanz (1.0) und Diversität (0.0).",
            zh="相关性与多样性之间的权衡（1.0 相关性，0.0 多样性）。",
        ),
        alias=MultilingualString(
            en="Relevance weight (lambda)",
            es="Peso de la relevancia (lambda)",
            pt="Peso da relevância (lambda)",
            de="Relevanzgewicht (Lambda)",
            zh="相关性权重（lambda）",
        ),
    )  # type: ignore

    top_k: schema_field(
        int_field(gt=0),
        placeholder=5,
        description=MultilingualString(
            en="Final number of chunks to select. The candidate set size "
            "is determined by the child retriever's own selected chunks (top-k).",
            es="Número final de segmentos a seleccionar. El tamaño del "
            "conjunto candidato lo definen los segmentos seleccionados (top-k) "
            "del propio recuperador hijo.",
            pt="Número final de fragmentos a selecionar. O tamanho do "
            "conjunto candidato é definido pelos trechos selecionados (top-k) do "
            "próprio recuperador filho.",
            de="Endgültige Anzahl der auszuwählenden Chunks. Die Größe des "
            "Kandidatensatzes wird durch die eigenen ausgewählten Fragmente (Top-k) "
            "des Kind-Retrievers bestimmt.",
            zh="最终要选择的块数量。候选集大小由子检索器自身的已选片段（top-k）决定。",
        ),
        alias=MultilingualString(
            en="Selected chunks (top-k)",
            es="Segmentos seleccionados (top-k)",
            pt="Trechos selecionados (top-k)",
            de="Ausgewählte Fragmente (Top-k)",
            zh="已选片段（top-k）",
        ),
    )  # type: ignore

    children: schema_field(
        list_field(
            component_field(parent=DenseEmbeddingRetriever.__name__),
            min_items=1,
            max_items=1,
        ),
        placeholder=[],
        description=MultilingualString(
            en="The child retriever whose results will be reranked.",
            es="El recuperador hijo cuyos resultados serán reordenados.",
            pt="O recuperador filho cujos resultados serão reordenados.",
            de="Der Kind-Retriever, dessen Ergebnisse neu bewertet werden.",
            zh="其结果将被重新排序的子检索器。",
        ),
        alias=MultilingualString(
            en="Child retriever",
            es="Recuperador hijo",
            pt="Recuperador filho",
            de="Untergeordneter Retriever",
            zh="子检索器",
        ),
    )  # type: ignore


class MMRRerankerRetriever(CompositeRetriever, ChunkScorer):
    """Re-ranks retrieval results using Maximum Marginal Relevance for diversity.

    The child retriever (the ranker) determines the candidate set via its
    own configuration; this reranker selects ``top_k`` chunks for
    diversity by balancing relevance and similarity among them.
    """

    SCHEMA = MMRRerankerRetrieverSchema
    CHILD_PARENT: ClassVar[type[BaseRetriever]] = DenseEmbeddingRetriever
    HONORS_TOP_K: ClassVar[bool] = False
    DISPLAY_NAME: str = MultilingualString(
        en="MMR Reranker",
        es="Reordenador MMR",
        pt="Reordenador MMR",
        de="MMR-Reranker",
        zh="MMR 重排序器",
    )
    DESCRIPTION: str = MultilingualString(
        en="Reranks retrieval results using Maximum Marginal Relevance for diversity.",
        es="Reordena resultados de recuperación usando Maximum Marginal Relevance "
        "para diversidad.",
        pt="Reordena resultados de recuperação usando Maximum Marginal Relevance "
        "para diversidade.",
        de="Bewertet Abrufergebnisse mithilfe von Maximum Marginal Relevance "
        "für Diversität neu.",
        zh="使用最大边际相关性（MMR）对检索结果重新排序以提升多样性。",
    )

    REPRESENTATION = MultilingualString(
        en="MMR λ {mmr_lambda}, top-k {top_k}",
        es="MMR λ {mmr_lambda}, top-k {top_k}",
        pt="MMR λ {mmr_lambda}, top-k {top_k}",
        de="MMR λ {mmr_lambda}, top-k {top_k}",
        zh="MMR λ {mmr_lambda}，top-k {top_k}",
    )

    #: The final selection size and the MMR trade-off act on the candidates the
    #: child returns at query time; only the child is persisted.
    NON_PERSISTENT_PARAMS = CompositeRetriever.NON_PERSISTENT_PARAMS + (
        MMR_LAMBDA_FIELD,
        TOP_K_FIELD,
    )

    @classmethod
    def _get_main_parameters(cls) -> Dict[str, str]:
        """Return the MMR trade-off and final top-k paths."""
        return {"mmr_lambda": "mmr_lambda", "top_k": "top_k"}

    def __init__(self, **kwargs):
        """Initialize the MMR reranker.

        Args:
            **kwargs: Must contain ``mmr_lambda``, ``top_k``, and
                ``children`` (exactly one child).
        """
        super().__init__(**kwargs)
        self.mmr_lambda = self.params.pop("mmr_lambda")
        self._top_k = self.params.pop("top_k")

    @property
    def _dense_child(self) -> DenseEmbeddingRetriever:
        """Return the single child as the dense embedding retriever it must be.

        The class-level :attr:`CHILD_PARENT` check runs in
        :meth:`BaseRetriever.validate_tree` before the factory or the setup
        service builds this composite, so the child is not re-checked here.

        Returns:
            The configured dense embedding child.
        """
        return cast(DenseEmbeddingRetriever, self._single_child())

    @property
    def retrieval_top_k(self) -> int:
        """Return the final number of chunks selected.

        Returns:
            The value of ``top_k``.
        """
        return self._top_k

    def retrieve(self, query: str, top_k: int | None = None) -> RetrievalResult:
        """Retrieve and re-rank chunks using MMR diversity.

        Fetches the candidate set from the child retriever (whose own
        configuration determines the candidate count), computes pairwise
        cosine similarity among the candidates, then selects a diverse
        subset via the MMR algorithm.

        Args:
            query: The search query string.
            top_k: Accepted as a hint and not applied: the final size is the
                configured ``top_k``.

        Returns:
            A :class:`RetrievalResult` of the chunks selected for relevance
            and diversity and this reranker's trace node. The node's
            ``children`` list holds the single child retriever's trace node.

        Raises:
            RAGRetrieverError: If the child retriever raises while scoring
                the candidate chunks.
        """
        self._check_top_k_honored(top_k)
        child = self._dense_child
        child_result = self.retrieve_child(child, query, None)
        candidates = child_result.chunks
        child_node = child_result.trace
        if len(candidates) <= self._top_k:
            return self._top_k_fallback(candidates, child_node)

        chunk_ids: List[int] = [c.id for c in candidates]
        scored: List[Tuple[int, float]] = child.score_chunks(chunk_ids, query)
        id_to_dist = dict(scored)

        ordered = []
        for c in candidates:
            if c.id in id_to_dist:
                ordered.append(c)
        if len(ordered) <= self._top_k:
            return self._top_k_fallback(ordered, child_node)

        relevance = np.array([1.0 - id_to_dist[c.id] for c in ordered])
        ordered_ids: List[int] = [c.id for c in ordered]
        try:
            vectors = child.get_chunk_vectors(ordered_ids)
        except (ValueError, RAGRetrieverError):
            # The fallback is a documented degraded mode, so the query still
            # answers; the cause is logged in full instead of being dropped.
            log.warning(
                "MMRRerankerRetriever: the child's chunk vectors are unavailable. "
                "Falling back to top-k without MMR.",
                exc_info=True,
            )
            return self._top_k_fallback(ordered, child_node)

        if len(vectors) != len(ordered):
            log.warning(
                "MMRRerankerRetriever: vector count (%d) != ordered chunk count (%d). "
                "Falling back to top-k without MMR.",
                len(vectors),
                len(ordered),
            )
            return self._top_k_fallback(ordered, child_node)

        pairwise = cosine_similarity(vectors)
        selected_indices = self._mmr_select(relevance, pairwise)
        results = [ordered[i] for i in selected_indices]
        return self._result(results, [child_node])

    def _top_k_fallback(
        self, candidates: List[Chunk], child_node: TraceNode
    ) -> RetrievalResult:
        """Return the first ``top_k`` candidates in child order, without MMR.

        Used whenever MMR cannot run: the candidates already fit the budget, the
        vectors are unavailable, or their count does not match the candidates.

        Parameters
        ----------
        candidates : List[Chunk]
            The candidates in the child's order.
        child_node : TraceNode
            The child's trace node.

        Returns
        -------
        RetrievalResult
            The finalized leading candidates and this reranker's trace node.
        """
        return self._result(candidates[: self._top_k], [child_node])

    def score_chunks(self, chunk_ids: List[int], query: str) -> List[Tuple[int, float]]:
        """Score chunks by delegating to the child retriever.

        Args:
            chunk_ids: List of chunk IDs to score.
            query: The search query string.

        Returns:
            A list of ``(chunk_id, distance)`` tuples from the child.
        """
        return self._dense_child.score_chunks(chunk_ids, query)

    def _mmr_select(
        self,
        relevance: np.ndarray,
        pairwise: np.ndarray,
    ) -> List[int]:
        """Select indices using Maximum Marginal Relevance.

        Greedily picks the next candidate that maximises:
        ``lambda * relevance(c) - (1 - lambda) * max_similarity(c, selected)``

        Args:
            relevance: Relevance scores for all candidates (shape ``(n,)``).
            pairwise: Pairwise cosine similarity matrix (shape ``(n, n)``).

        Returns:
            List of selected indices (up to ``self._top_k``).
        """
        n = len(relevance)
        best = int(np.argmax(relevance))
        selected = [best]
        remaining = [i for i in range(n) if i != best]

        while len(selected) < self._top_k and remaining:
            scores = np.empty(len(remaining))
            for j, cand in enumerate(remaining):
                max_pair = max(pairwise[cand][s] for s in selected)
                scores[j] = (
                    self.mmr_lambda * relevance[cand]
                    - (1.0 - self.mmr_lambda) * max_pair
                )
            best_idx = int(np.argmax(scores))
            selected.append(remaining[best_idx])
            remaining.pop(best_idx)

        return selected
