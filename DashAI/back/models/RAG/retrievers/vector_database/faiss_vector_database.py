"""Vector databases backed by FAISS indexes."""

import os
from abc import abstractmethod
from typing import Any, ClassVar, Dict, Final, List, Tuple

import numpy as np

from DashAI.back.core.atomic import atomic_open
from DashAI.back.core.schema_fields import (
    BaseSchema,
    component_field,
    int_field,
    schema_field,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.faiss.faiss_base_model import FaissBaseModel
from DashAI.back.models.RAG.exceptions import (
    RAGVectorDatabaseError,
    RAGVectorIndexLoadError,
)
from DashAI.back.models.RAG.retrievers.similarity import (
    CosineSimilarity,
    FAISSCompatibleMetric,
    FAISSMetricKind,
)
from DashAI.back.models.RAG.retrievers.vector_database.base_vector_database import (
    BaseVectorDatabase,
)
from DashAI.back.models.RAG.retrievers.vector_database.validation import (
    held_rows,
    require_distinct_ids,
    require_matching_rows,
    require_query_dimension,
)

#: Name of the file that holds the serialized FAISS index inside its folder.
INDEX_FILENAME: Final[str] = "index.faiss"

#: Schema param names of the index structure and of the query-time knobs.
HNSW_M_FIELD: Final[str] = "m"
HNSW_EF_CONSTRUCTION_FIELD: Final[str] = "ef_construction"
HNSW_EF_SEARCH_FIELD: Final[str] = "ef_search"
IVF_NLIST_FIELD: Final[str] = "nlist"
IVF_NPROBE_FIELD: Final[str] = "nprobe"

#: Schema defaults of the index parameters.
DEFAULT_HNSW_M: Final[int] = 32
DEFAULT_HNSW_EF_CONSTRUCTION: Final[int] = 200
DEFAULT_HNSW_EF_SEARCH: Final[int] = 64
DEFAULT_IVF_NLIST: Final[int] = 100
DEFAULT_IVF_NPROBE: Final[int] = 10

#: Smallest number of neighbours per node an HNSW graph needs to be connected.
MIN_HNSW_M: Final[int] = 2


class FAISSVectorDatabaseSchema(BaseSchema):
    """Parameters shared by every FAISS vector database.

    Attributes:
        similarity_metric: Distance metric component FAISS computes.
    """

    similarity_metric: schema_field(
        component_field(parent=FAISSCompatibleMetric.__name__),
        placeholder={"component": CosineSimilarity.__name__, "params": {}},
        description=MultilingualString(
            en="Distance metric FAISS computes. Only metrics FAISS supports "
            "natively are offered.",
            es="Métrica de distancia que calcula FAISS. Solo se ofrecen métricas "
            "que FAISS soporta de forma nativa.",
            pt="Métrica de distância que o FAISS calcula. Apenas métricas "
            "suportadas nativamente pelo FAISS são oferecidas.",
            de="Von FAISS berechnete Distanzmetrik. Es werden nur Metriken "
            "angeboten, die FAISS nativ unterstützt.",
            zh="FAISS 计算的距离度量。仅提供 FAISS 原生支持的度量。",
        ),
        alias=MultilingualString(
            en="Similarity metric",
            es="Métrica de similitud",
            pt="Métrica de similaridade",
            de="Ähnlichkeitsmetrik",
            zh="相似度度量",
        ),
    )  # type: ignore


class FAISSFlatVectorDatabaseSchema(FAISSVectorDatabaseSchema):
    pass


class FAISSHNSWVectorDatabaseSchema(FAISSVectorDatabaseSchema):
    """Schema for :class:`FAISSHNSWVectorDatabase`.

    Attributes:
        m: Neighbours kept per node of the graph.
        ef_construction: Candidate list size while building the graph.
        ef_search: Candidate list size while searching.
    """

    m: schema_field(
        int_field(ge=MIN_HNSW_M),
        placeholder=DEFAULT_HNSW_M,
        description=MultilingualString(
            en="Neighbours kept per node of the graph. More neighbours improve "
            "recall and use more memory.",
            es="Vecinos que se guardan por nodo del grafo. Más vecinos mejoran "
            "la exhaustividad y usan más memoria.",
            pt="Vizinhos mantidos por nó do grafo. Mais vizinhos melhoram a "
            "revocação e usam mais memória.",
            de="Pro Knoten des Graphen gespeicherte Nachbarn. Mehr Nachbarn "
            "verbessern den Recall und benötigen mehr Speicher.",
            zh="图中每个节点保留的邻居数。邻居越多，召回率越高，占用内存也越多。",
        ),
        alias=MultilingualString(
            en="Neighbors per node (m)",
            es="Vecinos por nodo (m)",
            pt="Vizinhos por nó (m)",
            de="Nachbarn pro Knoten (m)",
            zh="每个节点的邻居数（m）",
        ),
    )  # type: ignore

    ef_construction: schema_field(
        int_field(gt=0),
        placeholder=DEFAULT_HNSW_EF_CONSTRUCTION,
        description=MultilingualString(
            en="Candidate list size while building the graph. Larger values "
            "build a better graph more slowly.",
            es="Tamaño de la lista de candidatos al construir el grafo. Valores "
            "mayores construyen un mejor grafo más lentamente.",
            pt="Tamanho da lista de candidatos ao construir o grafo. Valores "
            "maiores constroem um grafo melhor mais lentamente.",
            de="Größe der Kandidatenliste beim Aufbau des Graphen. Größere Werte "
            "bauen einen besseren Graphen langsamer auf.",
            zh="构建图时的候选列表大小。值越大，图质量越好，但构建越慢。",
        ),
        alias=MultilingualString(
            en="Build candidates",
            es="Candidatos al construir",
            pt="Candidatos ao construir",
            de="Kandidaten beim Aufbau",
            zh="构建候选数",
        ),
    )  # type: ignore

    ef_search: schema_field(
        int_field(gt=0),
        placeholder=DEFAULT_HNSW_EF_SEARCH,
        description=MultilingualString(
            en="Candidate list size while searching. Larger values find more of "
            "the true nearest chunks and answer more slowly. Changing it does "
            "not rebuild the index.",
            es="Tamaño de la lista de candidatos al buscar. Valores mayores "
            "encuentran más de los fragmentos realmente cercanos y responden más "
            "lento. Cambiarlo no reconstruye el índice.",
            pt="Tamanho da lista de candidatos ao buscar. Valores maiores "
            "encontram mais dos fragmentos realmente próximos e respondem mais "
            "devagar. Alterá-lo não reconstrói o índice.",
            de="Größe der Kandidatenliste bei der Suche. Größere Werte finden mehr "
            "der tatsächlich nächsten Chunks und antworten langsamer. Eine "
            "Änderung baut den Index nicht neu auf.",
            zh="搜索时的候选列表大小。值越大，找到的真实最近文本块越多，但响应越慢。"
            "更改它不会重建索引。",
        ),
        alias=MultilingualString(
            en="Search candidates",
            es="Candidatos al buscar",
            pt="Candidatos ao buscar",
            de="Kandidaten bei der Suche",
            zh="搜索候选数",
        ),
    )  # type: ignore


class FAISSIVFVectorDatabaseSchema(FAISSVectorDatabaseSchema):
    """Schema for :class:`FAISSIVFVectorDatabase`.

    Attributes:
        nlist: Number of clusters the vectors are partitioned into.
        nprobe: Clusters searched per query.
    """

    nlist: schema_field(
        int_field(gt=0),
        placeholder=DEFAULT_IVF_NLIST,
        description=MultilingualString(
            en="Number of clusters the vectors are partitioned into. The corpus "
            "must hold at least this many chunks.",
            es="Número de clústeres en que se dividen los vectores. El corpus "
            "debe tener al menos esta cantidad de fragmentos.",
            pt="Número de clusters em que os vetores são divididos. O corpus "
            "deve ter pelo menos essa quantidade de fragmentos.",
            de="Anzahl der Cluster, in die die Vektoren aufgeteilt werden. Der "
            "Korpus muss mindestens so viele Chunks enthalten.",
            zh="向量被划分成的簇数量。语料库中的文本块数量至少要达到该值。",
        ),
        alias=MultilingualString(
            en="Number of clusters",
            es="Número de clústeres",
            pt="Número de clusters",
            de="Anzahl der Cluster",
            zh="簇数量",
        ),
    )  # type: ignore

    nprobe: schema_field(
        int_field(gt=0),
        placeholder=DEFAULT_IVF_NPROBE,
        description=MultilingualString(
            en="Clusters searched per query, at most the number of clusters. "
            "Larger values find more of the true nearest chunks and answer more "
            "slowly. Changing it does not rebuild the index.",
            es="Clústeres que se buscan por consulta, como máximo el número de "
            "clústeres. Valores mayores encuentran más de los fragmentos "
            "realmente cercanos y responden más lento. Cambiarlo no reconstruye "
            "el índice.",
            pt="Clusters pesquisados por consulta, no máximo o número de "
            "clusters. Valores maiores encontram mais dos fragmentos realmente "
            "próximos e respondem mais devagar. Alterá-lo não reconstrói o "
            "índice.",
            de="Pro Anfrage durchsuchte Cluster, höchstens die Anzahl der "
            "Cluster. Größere Werte finden mehr der tatsächlich nächsten Chunks "
            "und antworten langsamer. Eine Änderung baut den Index nicht neu "
            "auf.",
            zh="每次查询搜索的簇数量，最多为簇总数。值越大，找到的真实最近文本块越多，"
            "但响应越慢。更改它不会重建索引。",
        ),
        alias=MultilingualString(
            en="Clusters searched per query",
            es="Clústeres buscados por consulta",
            pt="Clusters pesquisados por consulta",
            de="Durchsuchte Cluster pro Anfrage",
            zh="每次查询搜索的簇数",
        ),
    )  # type: ignore


class FAISSVectorDatabase(BaseVectorDatabase):
    """Shared behaviour of the FAISS databases; each subclass picks an index type.

    The vectors are stored in the index in the form the metric prepares for FAISS
    (see :class:`FAISSCompatibleMetric`). Row ``i`` of the index holds the vector
    of ``self._ids[i]``; the chunk ids are never stored in the index file because
    they are an ordinal of the current chunk set, so the retriever supplies them
    again when the index is loaded.

    This class is not a registered component: it only gathers what the concrete
    databases share.
    """

    METRIC_CAPABILITY: ClassVar[type] = FAISSCompatibleMetric
    PERSISTS_INDEX: ClassVar[bool] = True

    #: Schema param names that act at query time on top of a built index.
    QUERY_PARAMS: ClassVar[Tuple[str, ...]] = ()

    def __init__(self, **kwargs: Any) -> None:
        """Initialise an empty database; see :class:`BaseVectorDatabase`."""
        super().__init__(**kwargs)
        self._faiss = FaissBaseModel._import_faiss()
        self._index: Any = None
        self._ids = np.empty(0, dtype=np.int64)
        self._row_by_id: Dict[int, int] = {}

    @property
    def size(self) -> int:
        """Return the number of vectors in the index."""
        return len(self._ids)

    @abstractmethod
    def _create_index(self, dimension: int, vectors: np.ndarray) -> Any:
        """Return an empty (and, when the type needs it, trained) FAISS index.

        Parameters
        ----------
        dimension : int
            Length of the vectors.
        vectors : np.ndarray
            The prepared vectors that will be added, for index types that train
            on them.

        Returns
        -------
        Any
            A FAISS index that already accepts ``add``.
        """
        raise NotImplementedError

    def _configure_index(self, index: Any) -> None:
        """Apply the query-time parameters and finish an index that was just made.

        Parameters
        ----------
        index : Any
            A freshly built or freshly loaded FAISS index.
        """

    def _native_metric(self) -> int:
        """Return the FAISS constant of the configured metric's native distance."""
        constants = {
            FAISSMetricKind.INNER_PRODUCT: self._faiss.METRIC_INNER_PRODUCT,
            FAISSMetricKind.L2: self._faiss.METRIC_L2,
            FAISSMetricKind.L1: self._faiss.METRIC_L1,
        }
        return constants[self._similarity_metric.FAISS_METRIC]

    def _prepare(self, vectors: np.ndarray) -> np.ndarray:
        """Return ``vectors`` as float32 rows in the form the metric stores.

        Parameters
        ----------
        vectors : np.ndarray
            A ``(n, dim)`` matrix.

        Returns
        -------
        np.ndarray
            A C-contiguous float32 matrix, ready for the index.
        """
        prepared = self._similarity_metric.faiss_prepare(
            np.asarray(vectors, dtype=np.float32)
        )
        return np.ascontiguousarray(prepared, dtype=np.float32)

    def build(self, ids: np.ndarray, vectors: np.ndarray) -> None:
        """Build the index over the vectors.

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
        RAGVectorDatabaseError
            If the index type cannot be built over this many vectors.
        """
        require_matching_rows(ids, vectors)
        require_distinct_ids(ids)
        prepared = self._prepare(vectors)
        index = self._create_index(prepared.shape[1], prepared)
        index.add(prepared)
        self._configure_index(index)
        self._index = index
        self._set_ids(ids)

    @property
    def dimension(self) -> int:
        """Return the dimension of the stored vectors."""
        return self._index.d

    def _set_ids(self, ids: np.ndarray) -> None:
        """Remember which chunk id each index row holds."""
        self._ids = np.asarray(ids, dtype=np.int64)
        self._row_by_id = {int(chunk_id): row for row, chunk_id in enumerate(ids)}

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
            ``(chunk_id, distance)`` pairs in ascending distance. FAISS marks a
            missing neighbour with ``-1``, which is dropped.
        """
        require_query_dimension(query, self.dimension)
        raw, rows = self._index.search(
            self._prepare(query.reshape(1, -1)), min(k, self.size)
        )
        found = rows[0] >= 0
        distances = self._similarity_metric.faiss_to_distance(raw[0][found])
        return [
            (int(self._ids[row]), float(distance))
            for row, distance in zip(rows[0][found], distances, strict=True)
        ]

    def score(self, chunk_ids: List[int], query: np.ndarray) -> List[Tuple[int, float]]:
        """Return the exact distance from the query to each held chunk.

        The stored vectors are read back from the index and compared with the
        metric's own ``distances``, so the result is exact even when the index
        itself is approximate.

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
        vectors = self._reconstruct(rows)
        distances = self._similarity_metric.distances(
            self._prepare(query.reshape(1, -1)), vectors
        )[0]
        scored = list(zip(held, distances.tolist(), strict=True))
        scored.sort(key=lambda pair: pair[1])
        return scored

    def get_vectors(self, chunk_ids: List[int]) -> np.ndarray:
        """Return the stored vectors of the given chunks.

        Parameters
        ----------
        chunk_ids : List[int]
            Chunk ids whose vectors are needed; unknown ids are skipped.

        Returns
        -------
        np.ndarray
            ``(m, dim)`` matrix in the order given, in the metric's prepared form.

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
        return self._reconstruct(rows)

    def _reconstruct(self, rows: List[int]) -> np.ndarray:
        """Read the stored vectors of the given index rows."""
        return self._index.reconstruct_batch(np.asarray(rows, dtype=np.int64))

    def save(self, directory: str) -> None:
        """Write the serialized index into ``directory``.

        The write is atomic, so a killed job never leaves a truncated index.

        Parameters
        ----------
        directory : str
            Folder that will hold the index file.
        """
        os.makedirs(directory, exist_ok=True)
        serialized = self._faiss.serialize_index(self._index)
        with atomic_open(os.path.join(directory, INDEX_FILENAME), "wb") as handle:
            handle.write(serialized.tobytes())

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
        RAGVectorIndexLoadError
            If the file is unreadable or holds a different number of vectors
            than ``ids``.
        """
        path = os.path.join(directory, INDEX_FILENAME)
        try:
            with open(path, "rb") as handle:
                serialized = np.frombuffer(handle.read(), dtype=np.uint8)
            index = self._faiss.deserialize_index(serialized)
        except (OSError, RuntimeError) as exc:
            raise RAGVectorIndexLoadError(
                f"Failed to load the vector index from {path}: {exc}"
            ) from exc
        if index.ntotal != len(ids):
            raise RAGVectorIndexLoadError(
                f"The vector index in {path} holds {index.ntotal} vectors but "
                f"the chunk set has {len(ids)} chunks."
            )
        if index.metric_type != self._native_metric():
            raise RAGVectorIndexLoadError(
                f"The vector index in {path} was built with another distance "
                "than the configured metric."
            )
        self._configure_index(index)
        self._index = index
        self._set_ids(ids)

    def close(self) -> None:
        """Drop the FAISS index so its memory can be reclaimed."""
        self._index = None
        self._ids = np.empty(0, dtype=np.int64)
        self._row_by_id = {}


class FAISSFlatVectorDatabase(FAISSVectorDatabase):
    """Exact search through a FAISS flat index.

    The result equals the in-memory database's, computed by FAISS' optimized
    kernels, and the index is saved so it does not have to be rebuilt.
    """

    SCHEMA = FAISSFlatVectorDatabaseSchema
    DISPLAY_NAME: MultilingualString = MultilingualString(
        en="FAISS Flat Vector Database",
        es="Base de Datos Vectorial FAISS Plana",
        pt="Banco de Dados Vetorial FAISS Plano",
        de="FAISS-Vektordatenbank (Flach)",
        zh="FAISS 平面向量数据库",
    )
    DESCRIPTION: MultilingualString = MultilingualString(
        en="Exact FAISS search over all vectors. Same results as the in-memory "
        "database, with the index saved on disk.",
        es="Búsqueda exacta de FAISS sobre todos los vectores. Mismos resultados "
        "que la base en memoria, con el índice guardado en disco.",
        pt="Busca exata do FAISS sobre todos os vetores. Mesmos resultados que o "
        "banco em memória, com o índice salvo em disco.",
        de="Exakte FAISS-Suche über alle Vektoren. Gleiche Ergebnisse wie die "
        "Datenbank im Arbeitsspeicher, mit auf der Festplatte gespeichertem Index.",
        zh="对所有向量进行 FAISS 精确搜索。结果与内存数据库相同，索引保存在磁盘上。",
    )

    def _create_index(self, dimension: int, vectors: np.ndarray) -> Any:
        """Return an empty flat index."""
        return self._faiss.IndexFlat(dimension, self._native_metric())


class FAISSHNSWVectorDatabase(FAISSVectorDatabase):
    """Approximate search through a FAISS HNSW graph.

    Queries visit a small part of the graph instead of every vector, which pays
    off on large corpora at the cost of occasionally missing a true neighbour.
    ``ef_search`` trades speed for recall without rebuilding the graph.
    """

    SCHEMA = FAISSHNSWVectorDatabaseSchema
    QUERY_PARAMS: ClassVar[Tuple[str, ...]] = (HNSW_EF_SEARCH_FIELD,)
    NON_PERSISTENT_PARAMS: ClassVar[Tuple[str, ...]] = (HNSW_EF_SEARCH_FIELD,)
    DISPLAY_NAME: MultilingualString = MultilingualString(
        en="FAISS HNSW Vector Database",
        es="Base de Datos Vectorial FAISS HNSW",
        pt="Banco de Dados Vetorial FAISS HNSW",
        de="FAISS-HNSW-Vektordatenbank",
        zh="FAISS HNSW 向量数据库",
    )
    DESCRIPTION: MultilingualString = MultilingualString(
        en="Approximate FAISS search over a navigable graph. Fast on large "
        "corpora; may miss a true nearest chunk.",
        es="Búsqueda aproximada de FAISS sobre un grafo navegable. Rápida en "
        "corpus grandes; puede omitir un fragmento realmente cercano.",
        pt="Busca aproximada do FAISS sobre um grafo navegável. Rápida em "
        "corpora grandes; pode perder um fragmento realmente próximo.",
        de="Approximative FAISS-Suche über einen navigierbaren Graphen. Schnell "
        "bei großen Korpora; kann einen tatsächlich nächsten Chunk übersehen.",
        zh="在可导航图上进行 FAISS 近似搜索。适合大型语料库，"
        "可能漏掉真实最近的文本块。",
    )

    def _create_index(self, dimension: int, vectors: np.ndarray) -> Any:
        """Return an empty HNSW index with the configured graph parameters."""
        index = self._faiss.IndexHNSWFlat(
            dimension, self.params[HNSW_M_FIELD], self._native_metric()
        )
        index.hnsw.efConstruction = self.params[HNSW_EF_CONSTRUCTION_FIELD]
        return index

    def _configure_index(self, index: Any) -> None:
        """Set the search width, which the serialized index does not take from us."""
        index.hnsw.efSearch = self.params[HNSW_EF_SEARCH_FIELD]


class FAISSIVFVectorDatabase(FAISSVectorDatabase):
    """Approximate search through a FAISS inverted file index.

    The vectors are partitioned into ``nlist`` clusters and each query searches
    only the ``nprobe`` nearest ones. The partition is trained on the corpus, so
    the corpus must hold at least ``nlist`` chunks.
    """

    SCHEMA = FAISSIVFVectorDatabaseSchema
    QUERY_PARAMS: ClassVar[Tuple[str, ...]] = (IVF_NPROBE_FIELD,)
    NON_PERSISTENT_PARAMS: ClassVar[Tuple[str, ...]] = (IVF_NPROBE_FIELD,)
    DISPLAY_NAME: MultilingualString = MultilingualString(
        en="FAISS IVF Vector Database",
        es="Base de Datos Vectorial FAISS IVF",
        pt="Banco de Dados Vetorial FAISS IVF",
        de="FAISS-IVF-Vektordatenbank",
        zh="FAISS IVF 向量数据库",
    )
    DESCRIPTION: MultilingualString = MultilingualString(
        en="Approximate FAISS search over clustered vectors. Fast on large "
        "corpora; may miss a true nearest chunk.",
        es="Búsqueda aproximada de FAISS sobre vectores agrupados en clústeres. "
        "Rápida en corpus grandes; puede omitir un fragmento realmente cercano.",
        pt="Busca aproximada do FAISS sobre vetores agrupados em clusters. Rápida "
        "em corpora grandes; pode perder um fragmento realmente próximo.",
        de="Approximative FAISS-Suche über geclusterte Vektoren. Schnell bei "
        "großen Korpora; kann einen tatsächlich nächsten Chunk übersehen.",
        zh="对聚类后的向量进行 FAISS 近似搜索。适合大型语料库，"
        "可能漏掉真实最近的文本块。",
    )

    def __init__(self, **kwargs: Any) -> None:
        """Initialise the database; see :class:`BaseVectorDatabase`.

        Raises
        ------
        ValueError
            If ``nprobe`` exceeds ``nlist``.
        """
        super().__init__(**kwargs)
        if self.params[IVF_NPROBE_FIELD] > self.params[IVF_NLIST_FIELD]:
            raise ValueError(
                f"'{IVF_NPROBE_FIELD}' ({self.params[IVF_NPROBE_FIELD]}) cannot "
                f"exceed '{IVF_NLIST_FIELD}' ({self.params[IVF_NLIST_FIELD]})."
            )

    def _create_index(self, dimension: int, vectors: np.ndarray) -> Any:
        """Return an IVF index trained on the vectors.

        Raises
        ------
        RAGVectorDatabaseError
            If the corpus holds fewer vectors than ``nlist`` clusters.
        """
        nlist = self.params[IVF_NLIST_FIELD]
        if len(vectors) < nlist:
            raise RAGVectorDatabaseError(
                f"The IVF index needs at least {nlist} chunks to train its "
                f"clusters, but the corpus has {len(vectors)}. Lower "
                f"'{IVF_NLIST_FIELD}' or use another vector database."
            )
        metric = self._native_metric()
        index = self._faiss.IndexIVFFlat(
            self._faiss.IndexFlat(dimension, metric), dimension, nlist, metric
        )
        index.train(vectors)
        return index

    def _configure_index(self, index: Any) -> None:
        """Set the clusters probed and let the index return stored vectors."""
        index.nprobe = self.params[IVF_NPROBE_FIELD]
        index.make_direct_map()
