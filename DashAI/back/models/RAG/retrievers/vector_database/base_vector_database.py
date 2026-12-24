"""Base class for the vector databases a dense retriever searches its chunks in."""

from abc import ABC, abstractmethod
from typing import Any, ClassVar, Dict, Final, List, Tuple

import numpy as np
from kink import di

from DashAI.back.config_object import ConfigObject
from DashAI.back.core.schema_fields.component_field import is_component_ref
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.component_references import (
    COMPONENT_KEY,
    PARAMS_KEY,
    CoreErrorTypes,
    build_rag_component,
)
from DashAI.back.models.RAG.exceptions import RAGComponentNotFoundError
from DashAI.back.models.RAG.retrievers.similarity import BaseSimilarityMetric

#: Schema param name of the distance metric a vector database ranks vectors with.
SIMILARITY_METRIC_FIELD: Final[str] = "similarity_metric"

#: Error types of a metric reference the database resolves itself. A metric of
#: the wrong family is a ``TypeError``, as :func:`require_compatible_metric`
#: has always reported it to the constructor's callers.
_METRIC_ERRORS: Final[CoreErrorTypes] = CoreErrorTypes(
    not_registered=RAGComponentNotFoundError,
    family=TypeError,
    field=None,
)


class BaseVectorDatabase(ConfigObject, ABC):
    """Base class for the stores a dense retriever searches its chunk vectors in.

    A vector database holds one vector per chunk and answers nearest-neighbour
    queries. Vectors are addressed by the chunk id the retriever hands in, which
    is an ordinal of the current chunk set: it is never written to disk, so a
    persisted index stores only its structure and receives the ids again when it
    is loaded (see :meth:`load`).

    Distances follow the retrieval convention: lower is more relevant, and
    results are returned in ascending order.

    Each subclass declares its schema, the metric capability it needs in
    ``METRIC_CAPABILITY``, and whether its index is worth persisting in
    ``PERSISTS_INDEX``.

    Attributes
    ----------
    METRIC_CAPABILITY : type
        Capability class every metric of this database must inherit. The same
        class is the parent of the schema's ``similarity_metric`` field, so the
        form offers only compatible metrics and the constructor rejects any other.
    PERSISTS_INDEX : bool
        Whether the built index is saved to disk and loaded back instead of being
        rebuilt from the embeddings. An in-memory database has nothing worth
        saving, so it leaves this ``False``.
    NON_PERSISTENT_PARAMS : tuple of str
        Parameters that act only at query time. They are left out of the
        retriever's persistence signature (see
        :mod:`DashAI.back.models.RAG.retrievers.persistence_signature`), so
        changing them reuses the saved index.
    """

    TYPE: Final[str] = "VectorDatabase"
    METRIC_CAPABILITY: ClassVar[type]
    PERSISTS_INDEX: ClassVar[bool] = False
    NON_PERSISTENT_PARAMS: ClassVar[Tuple[str, ...]] = ()

    DISPLAY_NAME: MultilingualString = MultilingualString(
        en="Vector Database",
        es="Base de Datos Vectorial",
        pt="Banco de Dados Vetorial",
        de="Vektordatenbank",
        zh="向量数据库",
    )
    DESCRIPTION: MultilingualString = MultilingualString(
        en="Store that holds the chunk vectors and finds the nearest ones to a query.",
        es="Almacén que guarda los vectores de los segmentos y encuentra los más "
        "cercanos a una consulta.",
        pt="Armazenamento que guarda os vetores dos fragmentos e encontra os mais "
        "próximos de uma consulta.",
        de="Speicher, der die Chunk-Vektoren hält und die nächsten zu einer Anfrage "
        "findet.",
        zh="保存文本块向量并查找与查询最接近向量的存储。",
    )

    def __init__(self, **kwargs: Any) -> None:
        """Initialise the database with its metric and index parameters.

        Parameters
        ----------
        **kwargs : Any
            Must contain ``similarity_metric``, either a metric instance or a
            ``{component, params}`` reference to one (the registry resolves only
            the first level of nested components, so the database resolves its
            own metric). The rest are the subclass's schema parameters.

        Raises
        ------
        TypeError
            If the metric is missing or does not inherit
            :attr:`METRIC_CAPABILITY`.
        """
        metric = kwargs.pop(SIMILARITY_METRIC_FIELD, None)
        if is_component_ref(metric):
            # Built through the core, as a factory builds a nested component: the
            # family is checked, the params validated, then the metric constructed.
            metric = build_rag_component(
                di["component_registry"],
                metric[COMPONENT_KEY],
                metric[PARAMS_KEY],
                family=self.METRIC_CAPABILITY.__name__,
                where=f"'{SIMILARITY_METRIC_FIELD}' of {type(self).__name__}",
                errors=_METRIC_ERRORS,
            )
        self._similarity_metric: BaseSimilarityMetric = require_compatible_metric(
            metric, self.METRIC_CAPABILITY
        )
        self.params: Dict[str, Any] = kwargs

    @property
    def similarity_metric(self) -> str:
        """Return the name of the configured similarity metric component.

        The live instance is kept as ``_similarity_metric``. Exposing its name
        under the configuration key lets the schema-summary resolver find it on
        directly constructed instances.

        Returns
        -------
        str
            Class name of the configured metric, such as ``"CosineSimilarity"``.
        """
        return type(self._similarity_metric).__name__

    def get_reference(self) -> Dict[str, Any]:
        """Return the ``{component, params}`` reference that rebuilds this database.

        Returns
        -------
        Dict[str, Any]
            The component name and its parameters, with the metric as a nested
            reference and the keys sorted.
        """
        params = dict(self.params)
        params[SIMILARITY_METRIC_FIELD] = {
            COMPONENT_KEY: type(self._similarity_metric).__name__,
            PARAMS_KEY: dict(sorted(self._similarity_metric.params.items())),
        }
        return {
            COMPONENT_KEY: type(self).__name__,
            PARAMS_KEY: dict(sorted(params.items())),
        }

    @property
    @abstractmethod
    def size(self) -> int:
        """Return the number of vectors the database currently holds."""
        raise NotImplementedError

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Return the dimension of the stored vectors."""
        raise NotImplementedError

    @abstractmethod
    def build(self, ids: np.ndarray, vectors: np.ndarray) -> None:
        """Replace the stored vectors and build the index over them.

        Parameters
        ----------
        ids : np.ndarray
            ``(n,)`` chunk ids, one per row of ``vectors``, all distinct.
        vectors : np.ndarray
            ``(n, dim)`` matrix with one vector per chunk.

        Raises
        ------
        ValueError
            If the shapes disagree, there are no vectors, or the ids repeat.
        """
        raise NotImplementedError

    @abstractmethod
    def search(self, query: np.ndarray, k: int) -> List[Tuple[int, float]]:
        """Return the ``k`` chunks nearest to the query.

        Parameters
        ----------
        query : np.ndarray
            ``(dim,)`` query vector.
        k : int
            Number of chunks to return, at most.

        Returns
        -------
        List[Tuple[int, float]]
            ``(chunk_id, distance)`` pairs in ascending distance. An approximate
            index may return fewer than ``k`` when it holds fewer.
        """
        raise NotImplementedError

    @abstractmethod
    def score(self, chunk_ids: List[int], query: np.ndarray) -> List[Tuple[int, float]]:
        """Return the exact distance from the query to each of the given chunks.

        Scoring a pool of candidates is exact even on an approximate index: the
        candidates are given, so there is nothing to search for.

        Parameters
        ----------
        chunk_ids : List[int]
            Chunk ids to score. Ids the database does not hold are omitted.
        query : np.ndarray
            ``(dim,)`` query vector.

        Returns
        -------
        List[Tuple[int, float]]
            ``(chunk_id, distance)`` pairs in ascending distance.
        """
        raise NotImplementedError

    @abstractmethod
    def get_vectors(self, chunk_ids: List[int]) -> np.ndarray:
        """Return the stored vectors of the given chunks.

        Parameters
        ----------
        chunk_ids : List[int]
            Chunk ids whose vectors are needed. Ids the database does not hold
            are skipped.

        Returns
        -------
        np.ndarray
            ``(m, dim)`` matrix, one row per held id, in the order given. The
            vectors are returned as stored, which may be the metric's prepared
            form (unit length for cosine on FAISS).

        Raises
        ------
        ValueError
            If none of the ids is held.
        """
        raise NotImplementedError

    def save(self, directory: str) -> None:
        """Write the built index into ``directory``.

        Parameters
        ----------
        directory : str
            Folder that holds this database's index files.

        Raises
        ------
        NotImplementedError
            If the database does not persist its index.
        """
        raise NotImplementedError(f"{type(self).__name__} does not persist its index.")

    def load(self, directory: str, ids: np.ndarray) -> None:
        """Restore the index saved in ``directory``.

        Parameters
        ----------
        directory : str
            Folder :meth:`save` wrote.
        ids : np.ndarray
            ``(n,)`` chunk ids of the stored rows, in the order they were built.

        Raises
        ------
        NotImplementedError
            If the database does not persist its index.
        RAGVectorIndexLoadError
            If the files are unreadable or hold a different number of vectors
            than ``ids``.
        """
        raise NotImplementedError(f"{type(self).__name__} does not persist its index.")

    @abstractmethod
    def close(self) -> None:
        """Release the vectors and the index the database holds.

        The database is empty afterwards and must be built or loaded again
        before it is queried. The call is idempotent.
        """
        raise NotImplementedError


def require_compatible_metric(metric: Any, capability: type) -> BaseSimilarityMetric:
    """Return ``metric`` when it is a similarity metric with the given capability.

    Parameters
    ----------
    metric : Any
        The value a vector database received for its metric parameter.
    capability : type
        Capability class the metric must inherit.

    Returns
    -------
    BaseSimilarityMetric
        The same instance, unchanged.

    Raises
    ------
    TypeError
        If ``metric`` is not a :class:`BaseSimilarityMetric` instance, or does
        not inherit ``capability``.
    """
    if not isinstance(metric, BaseSimilarityMetric):
        raise TypeError(
            f"Expected BaseSimilarityMetric instance, got {type(metric).__name__}"
        )
    if not isinstance(metric, capability):
        raise TypeError(
            f"{type(metric).__name__} is not a {capability.__name__}, so this "
            "vector database cannot rank vectors with it."
        )
    return metric


def require_vector_database(database: Any) -> BaseVectorDatabase:
    """Return ``database`` when it is a vector database component instance.

    Parameters
    ----------
    database : Any
        The value a retriever received for its vector database parameter.

    Returns
    -------
    BaseVectorDatabase
        The same instance, unchanged.

    Raises
    ------
    TypeError
        If ``database`` is not a :class:`BaseVectorDatabase` instance.
    """
    if not isinstance(database, BaseVectorDatabase):
        raise TypeError(
            f"Expected BaseVectorDatabase instance, got {type(database).__name__}"
        )
    return database
