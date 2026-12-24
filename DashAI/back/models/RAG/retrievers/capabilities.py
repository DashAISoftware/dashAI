"""Chunk scoring as a retriever subtype.

:class:`ChunkScorer` is a :class:`BaseRetriever` subtype that a retriever
inherits when it can score a pool of chunks it did not necessarily retrieve.
The component registry still resolves the base type from ``Base*`` ancestors,
so a scorer keeps the retriever type, and a schema field declared with
``component_field(parent="ChunkScorer")`` selects every class whose MRO holds
it. The choice of which components a field offers is therefore made by the
class hierarchy and never by a list of names.

Schema fields that need a scorer declare it as their parent and are checked
against the same MRO when the configuration is validated.

:class:`ChunkVectorScorer` narrows a scorer to one that also returns a vector
per chunk, which the MMR reranker needs to compare candidates with each other.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, List, Tuple

from DashAI.back.models.RAG.documents import Chunk
from DashAI.back.models.RAG.exceptions import RAGRetrieverRerankError
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever

if TYPE_CHECKING:
    import numpy as np


class ChunkScorer(BaseRetriever, ABC):
    """Retriever that scores candidate chunks against a query.

    A scorer gives every candidate it holds a distance from the query,
    comparable across the candidates it scores, so it can reorder a pool it did
    not retrieve (see :meth:`rerank_chunks`).

    A retriever that fuses several children by averaging their scores is not a
    scorer: each child may score a different subset of the candidates, so the
    averages are not comparable and a chunk no child scored has no score at
    all. Such a retriever does not inherit this class.

    A composite scorer scores through the child it names in its own
    :meth:`score_chunks`, and its schema declares that child as a scorer, so the
    configuration is rejected before any scoring is attempted.
    """

    @abstractmethod
    def score_chunks(self, chunk_ids: List[int], query: str) -> List[Tuple[int, float]]:
        """Score chunks against a query.

        Args:
            chunk_ids: Chunk IDs to score.
            query: The query the chunks are scored against.

        Returns:
            ``(chunk_id, distance)`` tuples sorted ascending (lower is more
            relevant). Candidates the retriever does not hold are omitted.
        """
        raise NotImplementedError

    # Redeclared abstract: ``rerank_chunks`` needs the scorer's own top-k, so a
    # scorer must state it instead of inheriting BaseRetriever's raising default.
    @property
    @abstractmethod
    def retrieval_top_k(self) -> int:
        """Return the maximum number of chunks this scorer returns.

        Returns:
            The top-k value.
        """
        raise NotImplementedError

    def rerank_chunks(self, chunks: List[Chunk], query: str) -> List[Chunk]:
        """Order an already-retrieved candidate pool by this scorer's distance.

        Every chunk is scored through its own id. The best
        ``retrieval_top_k`` are kept.

        Args:
            chunks: The candidate pool, in its current order. May be empty.
            query: The query the pool is ranked against.

        Returns:
            At most ``retrieval_top_k`` chunks, best first.

        Raises:
            RAGRetrieverRerankError: If any pool chunk could not be scored (no
                id, or an id the scorer does not hold), which means the
                scorer's index does not hold the pool.
        """
        if not chunks:
            return []
        ids = list(dict.fromkeys(c.id for c in chunks if c.id is not None))
        distances = dict(self.score_chunks(ids, query)) if ids else {}
        scored: List[Tuple[float, int, Chunk]] = []
        unscorable = 0
        for order, chunk in enumerate(chunks):
            distance = distances.get(chunk.id)
            if distance is None:
                unscorable += 1
            else:
                scored.append((distance, order, chunk))
        if unscorable:
            raise RAGRetrieverRerankError(
                f"{type(self).__name__} could not score {unscorable} of the "
                f"{len(chunks)} pooled chunks; its index does not hold them."
            )
        scored.sort(key=_distance_then_order)
        ranked = [entry[2] for entry in scored]
        return ranked[: self.retrieval_top_k]


class ChunkVectorScorer(ChunkScorer, ABC):
    """Scorer that also returns a vector for each chunk it holds.

    The MMR reranker measures how alike two candidates are through these
    vectors, so its child must be one. Dense and keyword retrievers return the
    vectors of their own index. A cross-encoder returns its child's vectors and
    raises when its child has none, so MMR keeps the child's order instead.
    """

    @abstractmethod
    def get_chunk_vectors(self, chunk_ids: List[int]) -> np.ndarray:
        """Return the vectors of the given chunks, one row per chunk.

        Args:
            chunk_ids: Chunk IDs whose vectors are needed.

        Returns:
            A 2D array with one row per chunk the retriever holds.

        Raises:
            ValueError: If none of the chunk IDs are held by the retriever.
            RAGRetrieverError: If the vectors cannot be read.
        """
        raise NotImplementedError


def _distance_then_order(entry: Tuple[float, int, Chunk]) -> Tuple[float, int]:
    """Sort key: ascending distance, ties kept in pool order."""
    return entry[0], entry[1]
