"""Vector database that keeps every vector in memory and searches by brute force."""

from typing import ClassVar, Dict, List, Tuple

import numpy as np

from DashAI.back.core.schema_fields import (
    BaseSchema,
    component_field,
    schema_field,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.retrievers.similarity import (
    CosineSimilarity,
    InMemoryVectorDBCompatibleMetric,
)
from DashAI.back.models.RAG.retrievers.vector_database.base_vector_database import (
    SIMILARITY_METRIC_FIELD,
    BaseVectorDatabase,
)
from DashAI.back.models.RAG.retrievers.vector_database.validation import (
    held_rows,
    require_distinct_ids,
    require_matching_rows,
    require_query_dimension,
)


class InMemoryVectorDatabaseSchema(BaseSchema):
    """Schema for :class:`InMemoryVectorDatabase`.

    Attributes:
        similarity_metric: Distance metric component for vector comparison.
    """

    similarity_metric: schema_field(
        component_field(parent=InMemoryVectorDBCompatibleMetric.__name__),
        placeholder={"component": CosineSimilarity.__name__, "params": {}},
        description=MultilingualString(
            en="Distance metric for comparing dense vectors.",
            es="Métrica de distancia para comparar vectores densos.",
            pt="Métrica de distância para comparar vetores densos.",
            de="Distanzmetrik zum Vergleichen dichter Vektoren.",
            zh="用于比较稠密向量的距离度量。",
        ),
        alias=MultilingualString(
            en="Similarity metric",
            es="Métrica de similitud",
            pt="Métrica de similaridade",
            de="Ähnlichkeitsmetrik",
            zh="相似度度量",
        ),
    )  # type: ignore


class InMemoryVectorDatabase(BaseVectorDatabase):
    """Exact search over a matrix held in memory.

    Every query computes the distance to every stored vector, so results are
    exact and the cost grows linearly with the corpus. It suits tens to low
    hundreds of documents and needs no index, so nothing is persisted: the
    matrix is the per-document embeddings stacked on load.
    """

    SCHEMA = InMemoryVectorDatabaseSchema
    METRIC_CAPABILITY: ClassVar[type] = InMemoryVectorDBCompatibleMetric
    PERSISTS_INDEX: ClassVar[bool] = False
    #: The metric is applied to the stored matrix at query time and shapes nothing
    #: that is saved.
    NON_PERSISTENT_PARAMS: ClassVar[Tuple[str, ...]] = (SIMILARITY_METRIC_FIELD,)

    DISPLAY_NAME: MultilingualString = MultilingualString(
        en="In-memory vector database",
        es="Base de datos vectorial en memoria",
        pt="Banco de dados vetorial em memória",
        de="Vektordatenbank im Arbeitsspeicher",
        zh="内存向量数据库",
    )
    DESCRIPTION: MultilingualString = MultilingualString(
        en="Exact search over all vectors held in memory. Simple and precise, "
        "best for small and medium corpora.",
        es="Búsqueda exacta sobre todos los vectores en memoria. Simple y precisa, "
        "ideal para corpus pequeños y medianos.",
        pt="Busca exata sobre todos os vetores em memória. Simples e precisa, "
        "ideal para corpora pequenos e médios.",
        de="Exakte Suche über alle im Arbeitsspeicher gehaltenen Vektoren. Einfach "
        "und präzise, ideal für kleine und mittlere Korpora.",
        zh="对内存中所有向量进行精确搜索。简单且精确，适合中小型语料库。",
    )

    def __init__(self, **kwargs) -> None:
        """Initialise an empty database; see :class:`BaseVectorDatabase`."""
        super().__init__(**kwargs)
        self._ids = np.empty(0, dtype=np.int64)
        self._vectors: np.ndarray | None = None
        self._row_by_id: Dict[int, int] = {}

    @property
    def size(self) -> int:
        """Return the number of stored vectors."""
        return len(self._ids)

    @property
    def dimension(self) -> int:
        """Return the dimension of the stored vectors."""
        return self._vectors.shape[1]

    def build(self, ids: np.ndarray, vectors: np.ndarray) -> None:
        """Store the vectors; there is no index to build.

        Parameters
        ----------
        ids : np.ndarray
            ``(n,)`` distinct chunk ids, one per row.
        vectors : np.ndarray
            ``(n, dim)`` matrix.

        Raises
        ------
        ValueError
            If the shapes disagree, there are no vectors, or the ids repeat.
        """
        require_matching_rows(ids, vectors)
        require_distinct_ids(ids)
        self._ids = np.asarray(ids, dtype=np.int64)
        self._vectors = np.array(vectors, copy=True)
        self._row_by_id = {int(chunk_id): row for row, chunk_id in enumerate(ids)}

    def search(self, query: np.ndarray, k: int) -> List[Tuple[int, float]]:
        """Return the ``k`` stored chunks nearest to the query.

        Parameters
        ----------
        query : np.ndarray
            ``(dim,)`` query vector.
        k : int
            Number of chunks to return, at most.

        Returns
        -------
        List[Tuple[int, float]]
            ``(chunk_id, distance)`` pairs in ascending distance.
        """
        require_query_dimension(query, self.dimension)
        distances = self._similarity_metric.distances(
            query.reshape(1, -1), self._vectors
        )[0]
        nearest = np.argsort(distances)[:k]
        return [(int(self._ids[row]), float(distances[row])) for row in nearest]

    def score(self, chunk_ids: List[int], query: np.ndarray) -> List[Tuple[int, float]]:
        """Return the distance from the query to each held chunk of ``chunk_ids``.

        Parameters
        ----------
        chunk_ids : List[int]
            Chunk ids to score; unknown ids are omitted.
        query : np.ndarray
            ``(dim,)`` query vector.

        Returns
        -------
        List[Tuple[int, float]]
            ``(chunk_id, distance)`` pairs in ascending distance.
        """
        held, rows = held_rows(self._row_by_id, chunk_ids)
        if not held:
            return []
        require_query_dimension(query, self.dimension)
        distances = self._similarity_metric.distances(
            query.reshape(1, -1), self._vectors[rows]
        )[0]
        scored = list(zip(held, distances.tolist(), strict=True))
        scored.sort(key=lambda pair: pair[1])
        return scored

    def close(self) -> None:
        """Drop the stored matrix so its memory can be reclaimed."""
        self._ids = np.empty(0, dtype=np.int64)
        self._vectors = None
        self._row_by_id = {}

    def get_vectors(self, chunk_ids: List[int]) -> np.ndarray:
        """Return the stored vectors of the given chunks.

        Parameters
        ----------
        chunk_ids : List[int]
            Chunk ids whose vectors are needed; unknown ids are skipped.

        Returns
        -------
        np.ndarray
            ``(m, dim)`` matrix in the order given.

        Raises
        ------
        ValueError
            If none of the ids is stored.
        """
        _, rows = held_rows(self._row_by_id, chunk_ids)
        if not rows:
            raise ValueError(
                f"None of the provided chunk_ids {chunk_ids} were found "
                "in the vector database."
            )
        return self._vectors[rows]
