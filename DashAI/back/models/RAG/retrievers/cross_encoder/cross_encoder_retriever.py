from abc import ABC, abstractmethod
from typing import ClassVar, Dict, List, Tuple

import numpy as np
from scipy.special import expit

from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.documents import Chunk
from DashAI.back.models.RAG.exceptions import (
    RAGRetrieverEmptyChildrenError,
    RAGRetrieverError,
)
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.capabilities import ChunkVectorScorer
from DashAI.back.models.RAG.retrievers.composite.composite_retriever import (
    CompositeRetriever,
)
from DashAI.back.models.RAG.retrievers.retrieval_expansion import TOP_K_FIELD
from DashAI.back.models.RAG.retrievers.retrieval_result import (
    TRACE_SCORES,
    RetrievalResult,
    ScoreEntry,
)
from DashAI.back.models.RAG.retrievers.trace_utils import chunk_ref


class CrossEncoderRetriever(CompositeRetriever, ChunkVectorScorer, ABC):
    """Abstract base for cross-encoder re-rankers.

    A cross-encoder processes (query, document) pairs jointly through a
    single transformer forward pass, producing a relevance score per pair.
    Because scoring every chunk in the corpus is expensive, cross-encoders
    are used as *re-rankers*: a fast child retriever (BM25, bi-encoder)
    fetches a candidate set, and the cross-encoder re-scores and re-orders it.

    Responsibility split between the ranker and the reranker:

    - **Ranker (child retriever):** decides how many candidates are fetched.
      This is configured on the child itself (its own ``top_k``).
    - **Reranker (this class):** re-scores the retrieved candidates and
      returns the top ``top_k`` of them. It has no ``retrieval_factor`` or
      any other knob that expands the candidate set.

    Subclasses must implement :meth:`_cross_score` to return relevance
    scores for a list of candidate chunks.  Higher scores indicate higher
    relevance.
    """

    DISPLAY_NAME: MultilingualString = MultilingualString(
        en="Cross-Encoder Retriever",
        es="Recuperador Cross-Encoder",
        pt="Recuperador Cross-Encoder",
        de="Cross-Encoder-Retriever",
        zh="交叉编码器检索器",
    )
    DESCRIPTION: MultilingualString = MultilingualString(
        en="Abstract re-ranker that uses a cross-encoder model to re-score "
        "candidates retrieved by a child retriever.",
        es="Reordenador abstracto que usa un modelo cross-encoder para reevaluar "
        "los candidatos recuperados por un recuperador hijo.",
        pt="Reordenador abstrato que usa um modelo cross-encoder para reavaliar "
        "os candidatos recuperados por um recuperador filho.",
        de="Abstrakter Reranker, der ein Cross-Encoder-Modell verwendet, um die "
        "von einem Kind-Retriever abgerufenen Kandidaten neu zu bewerten.",
        zh="抽象重排序器，使用交叉编码器模型重新评分子检索器检索到的候选结果。",
    )

    #: Re-ranking selects the final ``top_k`` at query time; the cross-encoder
    #: model has no persisted state, so only the child is persisted.
    NON_PERSISTENT_PARAMS = CompositeRetriever.NON_PERSISTENT_PARAMS + (TOP_K_FIELD,)

    @classmethod
    def _get_main_parameters(cls) -> Dict[str, str]:
        """Return the final top-k path."""
        return {"top_k": "top_k"}

    #: The child only supplies candidates through ``retrieve``; the scoring is
    #: done by the cross-encoder model itself, so any retriever may be the child.
    CHILD_PARENT: ClassVar[type[BaseRetriever]] = BaseRetriever
    HONORS_TOP_K: ClassVar[bool] = True

    def __init__(self, **kwargs):
        """Initialize the cross-encoder retriever.

        Pops ``top_k`` from *kwargs* so that concrete subclasses can rely
        on ``self._top_k``.

        Args:
            **kwargs: Must contain ``children`` (exactly one child) and
                ``top_k``.
        """
        super().__init__(**kwargs)
        self._top_k: int = self.params.pop("top_k")

    @property
    def retrieval_top_k(self) -> int:
        """Return the final number of chunks after re-ranking.

        Returns:
            The configured ``top_k`` value.
        """
        return self._top_k

    def save(self, filename: str = "") -> None:
        """Persist the cross-encoder retriever's state.

        Cross-encoder models are downloaded on demand and have no
        persisted state, so saving is not supported by the base class.

        Args:
            filename: Optional filename override. Ignored.

        Raises:
            NotImplementedError: Always. Subclasses that need to persist
                additional state must override this method.
        """
        raise NotImplementedError(
            f"{type(self).__name__} has no persisted state to save: "
            "cross-encoder models are downloaded on demand. Subclasses "
            "must override save() if they need to persist state."
        )

    def load(self, filename: str = "") -> None:
        """Initialize the cross-encoder model.

        Cross-encoder models are downloaded on demand and have no
        persisted state, so the base class cannot load anything from
        disk.

        Args:
            filename: Optional filename override. Ignored.

        Raises:
            NotImplementedError: Always. Subclasses must override this
                method to initialize the model.
        """
        raise NotImplementedError(
            f"{type(self).__name__} cannot be loaded from disk: "
            "cross-encoder models are downloaded on demand. Subclasses "
            "must override load() to initialize the model."
        )

    @abstractmethod
    def _cross_score(self, query: str, chunks: List[Chunk]) -> List[float]:
        """Score candidate chunks with the cross-encoder model.

        Args:
            query: The search query string.
            chunks: Candidate chunks to score (already ordered by the
                child retriever).

        Returns:
            A list of relevance scores in the same order as *chunks*.
            Higher values indicate higher relevance.
        """
        raise NotImplementedError

    def retrieve(self, query: str, top_k: int | None = None) -> RetrievalResult:
        """Retrieve and re-rank chunks using the cross-encoder.

        Fetches a candidate set from the single child retriever (whose own
        configuration determines the number of candidates), then re-ranks
        them with the cross-encoder model.

        Args:
            query: The search query string.
            top_k: Optional override for the final number of chunks to
                return. When ``None``, the configured ``top_k`` of this
                :class:`CrossEncoderRetriever` is used (the default final
                K selected by the reranker).

        Returns:
            A :class:`RetrievalResult` of the chunks re-ranked by
            cross-encoder relevance (up to ``top_k`` items) and this
            reranker's trace node. When the candidate count does not exceed
            the effective top-k, the chunks are returned in child order
            without re-scoring (and the node carries no ``scores``). When
            re-scoring runs, the node adds ``scores`` — a list of
            ``{"ref", "score"}`` entries. The node's ``children`` list holds
            the child retriever's trace node.

        Raises:
            RAGRetrieverEmptyChildrenError: If no child retriever is
                configured.
            RAGRetrieverError: If ``top_k`` is not an integer >= 1.
        """
        if not self._children:
            raise RAGRetrieverEmptyChildrenError(
                f"{type(self).__name__} requires exactly one child retriever."
            )
        child = self._children[0]
        effective_k = top_k if top_k is not None else self._top_k
        if not isinstance(effective_k, int) or effective_k < 1:
            raise RAGRetrieverError(
                f"top_k must be an integer >= 1, got {effective_k!r}."
            )
        child_result = self.retrieve_child(child, query, None)
        candidates = child_result.chunks
        child_node = child_result.trace

        if len(candidates) <= effective_k:
            return self._result(candidates, [child_node])

        scores = self._cross_score(query, candidates)
        scored = list(zip(candidates, scores, strict=True))
        scored.sort(key=lambda x: x[1], reverse=True)
        results = [chunk for chunk, _ in scored[:effective_k]]
        return self._result(
            results, [child_node], {TRACE_SCORES: self._score_trace(scored)}
        )

    def _score_trace(self, scored: List[Tuple[Chunk, float]]) -> List[ScoreEntry]:
        """Build the trace score entries for the returned chunks.

        Every scored candidate is kept under its own reference. A returned
        unit that expansion built around a scored candidate shares that
        candidate's reference (its first covered chunk), so it is labelled
        with that score.

        Parameters
        ----------
        scored : List[Tuple[Chunk, float]]
            The re-scored candidates, best first.

        Returns
        -------
        List[ScoreEntry]
            ``{"ref", "score"}`` entries in score order.
        """
        return [{"ref": chunk_ref(chunk), "score": score} for chunk, score in scored]

    def score_chunks(self, chunk_ids: List[int], query: str) -> List[Tuple[int, float]]:
        """Score a set of chunk IDs against the query with the cross-encoder.

        Resolves the requested chunk IDs through the injected ``chunks``
        mapping, scores the corresponding chunks jointly with the query,
        and converts each raw logit to a distance in ``[0, 1]``
        (``1 - sigmoid(logit)``) where lower means more relevant.

        Args:
            chunk_ids: List of chunk IDs to score.
            query: The search query string.

        Returns:
            A list of ``(chunk_id, distance)`` tuples sorted ascending
            by distance (lower is more relevant).

        Raises:
            RAGRetrieverError: If the infrastructure has not been
                injected.
        """
        store = self._require_chunks()
        if not store:
            raise RAGRetrieverError(
                "Cross-encoder corpus holds no chunks. Call inject_infra() with "
                "the chunk store before score_chunks()."
            )
        chunk_map = {}
        for doc_chunks in store.values():
            for chunk in doc_chunks.values():
                chunk_map[chunk.id] = chunk

        valid = []
        for cid in chunk_ids:
            if cid in chunk_map:
                valid.append((cid, chunk_map[cid]))
        if not valid:
            return []

        scores = self._cross_score(query, [chunk for _, chunk in valid])
        distances = [1.0 - float(expit(score)) for score in scores]
        scored = list(zip([cid for cid, _ in valid], distances, strict=True))
        scored.sort(key=lambda x: x[1])
        return scored

    def get_chunk_vectors(self, chunk_ids: List[int]) -> np.ndarray:
        """Return the chunk vectors of the child retriever.

        A cross-encoder scores (query, chunk) pairs and has no vector of its
        own, so it lends its child's vectors. This lets it be the child of an
        :class:`MMRRerankerRetriever`, as it could be before.

        Args:
            chunk_ids: List of chunk IDs whose vectors are needed.

        Returns:
            A 2D numpy array of chunk vectors from the child retriever.

        Raises:
            RAGRetrieverEmptyChildrenError: If no child retriever is
                configured.
            RAGRetrieverError: If the child retriever returns no chunk vectors.
        """
        if not self._children:
            raise RAGRetrieverEmptyChildrenError(
                f"{type(self).__name__} requires exactly one child retriever."
            )
        child = self._children[0]
        if not isinstance(child, ChunkVectorScorer):
            raise RAGRetrieverError(
                f"Child retriever {type(child).__name__} returns no chunk vectors."
            )
        return child.get_chunk_vectors(chunk_ids)

    def init_model(self) -> None:
        """Initialize the model by loading it.

        Delegates to :meth:`load` so the ``init_model() -> retrieve()``
        lifecycle pattern used elsewhere works.

        Raises:
            NotImplementedError: If the concrete subclass has not
                overridden :meth:`load`.
        """
        self.load()
