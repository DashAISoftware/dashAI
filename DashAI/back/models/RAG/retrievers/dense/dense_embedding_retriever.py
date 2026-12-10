import os
from dataclasses import dataclass, field
from typing import Any, Dict, Final, List, Tuple

import numpy as np

from DashAI.back.converters.hugging_face.text_embedding_roles import (
    PASSAGE,
    QUERY,
)
from DashAI.back.core.atomic import atomic_open
from DashAI.back.core.schema_fields import (
    component_field,
    int_field,
    schema_field,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.documents import Chunk
from DashAI.back.models.RAG.exceptions import RAGEmbeddingLoadError
from DashAI.back.models.RAG.retrievers.capabilities import ChunkScorer
from DashAI.back.models.RAG.retrievers.ref_utils import COMPONENT_KEY, PARAMS_KEY
from DashAI.back.models.RAG.retrievers.retrieval_expansion import (
    TOP_K_FIELD,
    RetrievalExpansionSchema,
)
from DashAI.back.models.RAG.retrievers.similarity import CosineSimilarity
from DashAI.back.models.RAG.retrievers.trace_utils import retriever_trace
from DashAI.back.models.RAG.retrievers.unit_retriever import UnitRetriever
from DashAI.back.models.RAG.retrievers.vector_database import (
    BaseVectorDatabase,
    InMemoryVectorDatabase,
    require_vector_database,
)
from DashAI.back.models.RAG.retrievers.vector_database.index_storage import (
    load_vector_index,
    save_vector_index,
)

#: Schema param name of the vector database the chunk embeddings are searched in.
VECTOR_DATABASE_FIELD: Final[str] = "vector_database"

#: Schema param name of the embedding model that encodes chunks and queries.
EMBEDDING_MODEL_FIELD: Final[str] = "embedding_model"

#: Name of the file holding one document's embedding matrix.
EMBEDDINGS_FILENAME: Final[str] = "embeddings.npy"


@dataclass
class _IndexRows:
    """The rows of a dense retriever's vector index, in row order.

    Attributes
    ----------
    ids : List[int]
        Chunk id of every row.
    keys : List[Tuple[int, int]]
        ``(document id, document position)`` of every row.
    matrix_paths : List[str]
        Embedding matrix file of each indexed document.
    chunk_counts : List[int]
        Number of chunks of each indexed document, aligned with
        ``matrix_paths``.
    """

    ids: List[int] = field(default_factory=list)
    keys: List[Tuple[int, int]] = field(default_factory=list)
    matrix_paths: List[str] = field(default_factory=list)
    chunk_counts: List[int] = field(default_factory=list)


class DenseEmbeddingRetrieverSchema(RetrievalExpansionSchema):
    """Schema for :class:`DenseEmbeddingRetriever`.

    Attributes:
        embedding_model: The embedding model component to use.
        vector_database: Vector database component that stores and searches
            the chunk vectors, together with the distance metric it ranks by.
        top_k: Number of chunks to select.
    """

    embedding_model: schema_field(
        component_field(parent="TextEmbeddingConverter"),
        placeholder={
            "component": "ParaphraseMultilingualMiniLML12V2Embedding",
            "params": {},
        },
        description=MultilingualString(
            en="Embedding model to use for encoding chunks.",
            es="Modelo de embedding a usar para codificar fragmentos.",
            pt="Modelo de embedding a usar para codificar fragmentos.",
            de="Embedding-Modell zum Kodieren von Chunks.",
            zh="用于对块进行编码的嵌入模型。",
        ),
        alias=MultilingualString(
            en="Embedding model",
            es="Modelo de embedding",
            pt="Modelo de embedding",
            de="Einbettungsmodell",
            zh="嵌入模型",
        ),
    )  # type: ignore

    vector_database: schema_field(
        component_field(parent=BaseVectorDatabase.__name__),
        placeholder={
            "component": InMemoryVectorDatabase.__name__,
            "params": {
                "similarity_metric": {
                    "component": CosineSimilarity.__name__,
                    "params": {},
                }
            },
        },
        description=MultilingualString(
            en="Vector database that stores the chunk vectors and searches them, "
            "with the distance metric it ranks by.",
            es="Base de datos vectorial que guarda los vectores de los fragmentos "
            "y busca en ellos, con la métrica de distancia que usa para ordenar.",
            pt="Banco de dados vetorial que guarda os vetores dos fragmentos e "
            "pesquisa neles, com a métrica de distância usada para ordenar.",
            de="Vektordatenbank, die die Chunk-Vektoren speichert und durchsucht, "
            "mit der Distanzmetrik, nach der sie sortiert.",
            zh="存储并搜索文本块向量的向量数据库，以及其排序所用的距离度量。",
        ),
        alias=MultilingualString(
            en="Similarity metric",
            es="Métrica de similitud",
            pt="Métrica de similaridade",
            de="Ähnlichkeitsmetrik",
            zh="相似度度量",
        ),
    )  # type: ignore

    top_k: schema_field(
        int_field(gt=0),
        placeholder=5,
        description=MultilingualString(
            en="Number of chunks to select.",
            es="Número de fragmentos a seleccionar.",
            pt="Número de fragmentos a selecionar.",
            de="Anzahl der auszuwählenden Chunks.",
            zh="要选择的块数量。",
        ),
        alias=MultilingualString(
            en="Selected chunks (top-k)",
            es="Fragmentos seleccionados (top-k)",
            pt="Trechos selecionados (top-k)",
            de="Ausgewählte Fragmente (Top-k)",
            zh="已选片段（top-k）",
        ),
    )  # type: ignore


class DenseEmbeddingRetriever(UnitRetriever, ChunkScorer):
    """Dense retriever that accepts any text embedding converter.

    The embedding component is specified in the schema and instantiated by
    the factory via ``fill_objects``. Chunks are encoded with the passage
    role into one ``embeddings.npy`` per document, and queries with the query
    role. The vectors live in a vector database component, which also owns the
    distance metric: the in-memory database loads every vector and suits tens to
    low hundreds of documents, while the FAISS databases index them and save
    the index for reuse.
    """

    SCHEMA = DenseEmbeddingRetrieverSchema

    #: ``top_k`` is applied to the search results at query time. The vector
    #: database stays in the signature, resolved through its own declaration: its
    #: query-time knobs (and, in memory, its metric) are left out there.
    NON_PERSISTENT_PARAMS = UnitRetriever.NON_PERSISTENT_PARAMS + (TOP_K_FIELD,)

    DISPLAY_NAME: str = MultilingualString(
        en="Dense Embedding Retriever",
        es="Recuperador por Embeddings Densos",
        pt="Recuperador por Embeddings Densos",
        de="Dense-Embedding-Retriever",
        zh="稠密嵌入检索器",
    )
    DESCRIPTION: str = MultilingualString(
        en="Dense retriever using any registered text embedding for similarity search.",
        es="Recuperador denso que usa cualquier embedding de texto registrado"
        " para búsqueda por similitud.",
        pt="Recuperador denso que usa qualquer embedding de texto registrado"
        " para busca por similaridade.",
        de="Dichter Retriever, der jedes registrierte Text-Embedding für"
        " die Ähnlichkeitssuche verwendet.",
        zh="使用任何已注册的文本嵌入进行相似性搜索的稠密检索器。",
    )
    CATEGORY: MultilingualString = MultilingualString(
        en="Dense retrievers",
        es="Recuperadores densos",
        pt="Recuperadores densos",
        de="Dense-Retriever",
        zh="稠密检索器",
    )

    REPRESENTATION = MultilingualString(
        en="{embedding_model}, {vector_database}, similarity "
        "{vector_database.similarity_metric}, top-k {top_k}",
        es="{embedding_model}, {vector_database}, similitud "
        "{vector_database.similarity_metric}, top-k {top_k}",
        pt="{embedding_model}, {vector_database}, similaridade "
        "{vector_database.similarity_metric}, top-k {top_k}",
        de="{embedding_model}, {vector_database}, Ähnlichkeit "
        "{vector_database.similarity_metric}, top-k {top_k}",
        zh="{embedding_model}，{vector_database}，相似度 "
        "{vector_database.similarity_metric}，top-k {top_k}",
    )

    @classmethod
    def _get_main_parameters(cls) -> Dict[str, str]:
        """Return the embedding model, vector database, metric and top-k paths.

        The embedding model path is bare on purpose: an embedding converter is
        the model, so a direct component reference renders its class name (see
        :meth:`BaseRetriever.get_representation` for the placeholder contract).
        The vector database is bare for the same reason, and its metric is
        reached through the database's parameters.
        """
        return {
            "embedding_model": "embedding_model",
            "vector_database": VECTOR_DATABASE_FIELD,
            "similarity_metric": f"{VECTOR_DATABASE_FIELD}.similarity_metric",
            "top_k": "top_k",
        }

    def __init__(self, **kwargs):
        """Initialize the dense embedding retriever.

        Parameters
        ----------
        **kwargs
            Must contain ``embedding_model`` (a ``TextEmbeddingConverter``
            instance), ``vector_database`` (a ``BaseVectorDatabase`` instance)
            and ``top_k``.

        Raises
        ------
        TypeError
            If ``embedding_model`` is not a ``TextEmbeddingConverter`` or
            ``vector_database`` is not a ``BaseVectorDatabase``.
        """
        from DashAI.back.converters.hugging_face.text_embedding.base import (
            TextEmbeddingConverter,
        )

        embedding_model = kwargs.pop(EMBEDDING_MODEL_FIELD)
        if not isinstance(embedding_model, TextEmbeddingConverter):
            raise TypeError(
                f"Expected TextEmbeddingConverter instance, "
                f"got {type(embedding_model).__name__}"
            )
        vector_database = require_vector_database(kwargs.pop(VECTOR_DATABASE_FIELD))
        super().__init__(**kwargs)
        self._top_k = self.params.pop(TOP_K_FIELD)
        self.params[EMBEDDING_MODEL_FIELD] = {
            COMPONENT_KEY: embedding_model.__class__.__name__,
            PARAMS_KEY: dict(sorted(embedding_model.params.items())),
        }
        self.params[VECTOR_DATABASE_FIELD] = vector_database.get_reference()
        self.embedding_model = embedding_model
        self.vector_database = vector_database
        self._indexed = False
        self._released = False

    def init_model(self) -> None:
        """Embed missing chunks and build, or load, the vector index.

        The converter loads its model on the first ``encode`` call.
        """
        self.compute_missing_embeddings()
        self.init_vector_index()

    def close(self) -> None:
        """Release the embedding model and the vector index at the end of retrieval.

        The retriever owns the converter and the index for the whole session, so
        without this hook both stay resident and the generator cannot be
        offloaded next to them. The persisted matrices and saved index mean the
        next query only has to load them again, not re-embed (see
        :meth:`_require_index`).

        The call is idempotent and safe when the converter has no ``close``
        hook of its own.
        """
        close_embedding = getattr(self.embedding_model, "close", None)
        if callable(close_embedding):
            close_embedding()
        self.vector_database.close()
        self._released = self._released or self._indexed
        self._indexed = False

    def compute_missing_embeddings(self):
        """Compute and persist embeddings for chunks that lack them.

        Iterates over all documents; if an ``embeddings.npy`` file does
        not yet exist at the expected path, the embedding model is used
        to encode the chunk texts and the result is saved.

        Documents without chunks (for example scanned PDFs with no text) are
        skipped.

        The write is atomic because the presence of the file is what marks a
        document as embedded: a half-written matrix left behind by a killed
        indexing job would be skipped forever and break every later load.
        ``np.save`` writes to the open temporary file, so it does not append
        a second ``.npy`` suffix to the final name.
        """
        for doc_id in sorted(self.chunks):
            doc_chunks = self.chunks[doc_id]
            matrix_dir = self._persistence.matrix_dirs.get(doc_id)
            if matrix_dir is None or not doc_chunks:
                continue
            matrix_path = os.path.join(matrix_dir, EMBEDDINGS_FILENAME)
            if os.path.exists(matrix_path):
                continue
            chunk_texts = [chunk.text for _, chunk in sorted(doc_chunks.items())]
            embeddings = self.embedding_model.encode(chunk_texts, role=PASSAGE)
            os.makedirs(matrix_dir, exist_ok=True)
            with atomic_open(matrix_path, "wb") as f:
                np.save(f, embeddings)

    def init_vector_index(self):
        """Fill the vector database with the persisted embeddings of every chunk.

        Builds the ``chunk_id_to_doc_id`` (chunk id -> document id) and
        ``_chunk_key_by_id`` (chunk id -> ``(document id, dict key)``) lookup
        mappings, then either loads the database's saved index or builds it from
        the per-document ``embeddings.npy`` matrices stacked in row order.

        Chunks are keyed by their ordinal in the chunk set (``Chunk.id``),
        which is what composite retrievers (MMR reranker, sequential,
        parallel, cross-encoder) pass to ``score_chunks`` /
        ``get_chunk_vectors``.

        Rows follow ``(document id ascending, document position ascending)``
        rather than dict insertion order, so a matrix written by another
        session over the same corpus lines up with this one row for row.

        A database that persists its index keeps it in the persistence's
        ``vector_index_dir``, together with the ``(document id, position)`` of
        every row. The ordinal ids change with the chunk set, so only those
        pairs identify a row on disk. A saved index is loaded when it exists,
        which skips reading the matrices, and an index built here is saved.

        Raises
        ------
        RAGVectorIndexLoadError
            If a saved index does not match the chunk set or cannot be read.
        RAGEmbeddingLoadError
            If a document with chunks has no matrix, or a matrix does not fit
            its chunks or the other documents' dimension.
        """
        self._indexed = False
        rows = self._collect_index_rows()
        if not rows.ids:
            return
        ids = np.asarray(rows.ids, dtype=np.int64)
        keys = np.asarray(rows.keys, dtype=np.int64)
        index_dir = self._saved_index_dir()
        loaded = index_dir is not None and load_vector_index(
            self.vector_database, index_dir, keys, ids
        )
        if not loaded:
            self._build_index(rows, ids, keys, index_dir)
        self._indexed = True

    def _collect_index_rows(self) -> "_IndexRows":
        """List the rows of the index and fill the chunk lookup mappings.

        Documents without chunks (for example scanned PDFs with no text) are
        left out, since they have nothing to index.

        Returns
        -------
        _IndexRows
            The chunk ids, ``(document id, position)`` keys and matrix files of
            the index, in row order.

        Raises
        ------
        RAGEmbeddingLoadError
            If a document with chunks has no matrix folder or no matrix file.
            Embedding runs before indexing, so a missing matrix means the
            document's chunks would silently never be retrieved.
        """
        self.chunk_id_to_doc_id: Dict[int, int] = {}
        self._chunk_key_by_id: Dict[int, Tuple[int, int]] = {}
        rows = _IndexRows()
        for doc_id in sorted(self.chunks):
            chunks = self.chunks[doc_id]
            if not chunks:
                continue
            matrix_dir = self._persistence.matrix_dirs.get(doc_id)
            if matrix_dir is None:
                raise RAGEmbeddingLoadError(
                    f"Document {doc_id} has {len(chunks)} chunks but no embeddings "
                    "folder."
                )
            matrix_path = os.path.join(matrix_dir, EMBEDDINGS_FILENAME)
            if not os.path.exists(matrix_path):
                raise RAGEmbeddingLoadError(
                    f"Document {doc_id} has {len(chunks)} chunks but {matrix_path} "
                    "does not exist."
                )
            rows.matrix_paths.append(matrix_path)
            rows.chunk_counts.append(len(chunks))
            for chunk_key, chunk in sorted(chunks.items()):
                rows.ids.append(chunk.id)
                rows.keys.append((doc_id, chunk.document_position))
                self.chunk_id_to_doc_id[chunk.id] = doc_id
                self._chunk_key_by_id[chunk.id] = (doc_id, chunk_key)
        return rows

    def _saved_index_dir(self) -> str | None:
        """Return the folder the vector index is saved in, if it is saved at all.

        Returns
        -------
        str or None
            The persistence's ``vector_index_dir`` when the vector database
            persists its index, otherwise ``None``.
        """
        if not self.vector_database.PERSISTS_INDEX:
            return None
        return self._persistence.vector_index_dir

    def _build_index(
        self,
        rows: "_IndexRows",
        ids: np.ndarray,
        keys: np.ndarray,
        index_dir: str | None,
    ) -> None:
        """Build the vector database from the matrices, and save the index.

        Parameters
        ----------
        rows : _IndexRows
            The rows to index.
        ids : np.ndarray
            ``(n,)`` chunk ids of the rows.
        keys : np.ndarray
            ``(n, 2)`` ``(document id, position)`` keys of the rows.
        index_dir : str or None
            Folder to save the index in, or ``None`` to keep it in memory only.

        Raises
        ------
        RAGEmbeddingLoadError
            If a matrix is not two-dimensional, has a different number of rows
            than its document has chunks, or has a different dimension than the
            first one. Only the total is compared by the database, so a surplus
            in one document and a shortfall in another would otherwise shift
            every later row onto the wrong chunk.
        """
        matrices = []
        for path, chunk_count in zip(rows.matrix_paths, rows.chunk_counts, strict=True):
            matrix = np.load(path)
            if matrix.ndim != 2:
                raise RAGEmbeddingLoadError(
                    f"The embeddings in {path} must be a 2-D matrix, got shape "
                    f"{matrix.shape}."
                )
            if matrix.shape[0] != chunk_count:
                raise RAGEmbeddingLoadError(
                    f"The embeddings in {path} have {matrix.shape[0]} rows for "
                    f"{chunk_count} chunks."
                )
            if matrices and matrix.shape[1] != matrices[0].shape[1]:
                raise RAGEmbeddingLoadError(
                    f"The embeddings in {path} have dimension {matrix.shape[1]} but "
                    f"the other documents have {matrices[0].shape[1]}."
                )
            matrices.append(matrix)
        self.vector_database.build(ids, np.vstack(matrices))
        if index_dir is not None:
            save_vector_index(self.vector_database, index_dir, keys)

    def _require_index(self) -> None:
        """Make sure the vector index is available before a query.

        An index that :meth:`close` released is loaded again from the saved index
        or the persisted matrices, so a retriever can be queried after it was
        closed.

        Raises:
            ValueError: If :meth:`init_vector_index` has never produced an index.
        """
        if self._indexed:
            return
        if self._released:
            self.init_vector_index()
        if not self._indexed:
            raise ValueError("Vector index not initialized.")
        self._released = False

    @property
    def retrieval_top_k(self) -> int:
        """Return the configured top-k value.

        Returns:
            Number of chunks to retrieve.
        """
        return self._top_k

    def retrieve(
        self, query: str, top_k: int | None = None
    ) -> Tuple[List[Chunk], Dict[str, Any]]:
        """Retrieve the top-k chunks by embedding similarity.

        Args:
            query: The search query string.
            top_k: Override for the default ``top_k``. Uses the
                configured value if ``None``.

        Returns:
            A ``(chunks, trace)`` tuple. ``chunks`` is the list of retrieved
            :class:`Chunk` instances ordered by distance, widened when
            retrieve-then-expand is enabled; ``trace`` is the retriever's trace
            node.

        Raises:
            ValueError: If the vector index has not been initialised.
        """
        self._check_infra()
        self._require_index()
        k = top_k if top_k is not None else self._top_k
        query_embedding = self.embedding_model.encode([query], role=QUERY)[0]
        results = []
        for chunk_id, _ in self.vector_database.search(query_embedding, k):
            doc_id, chunk_key = self._chunk_key_by_id[chunk_id]
            results.append(self.chunks[doc_id][chunk_key])
        results = self._apply_retrieval_expansion(results)
        return results, retriever_trace(self, results)

    def score_chunks(self, chunk_ids: List[int], query: str) -> List[Tuple[int, float]]:
        """Score a set of chunk IDs against the query.

        Args:
            chunk_ids: List of chunk IDs to score.
            query: The search query string.

        Returns:
            A list of ``(chunk_id, distance)`` tuples sorted by distance.

        Raises:
            ValueError: If the vector index has not been initialised.
        """
        self._check_infra()
        self._require_index()
        query_embedding = self.embedding_model.encode([query], role=QUERY)[0]
        return self.vector_database.score(chunk_ids, query_embedding)

    def get_chunk_vectors(self, chunk_ids: List[int]) -> np.ndarray:
        """Return embedding vectors for the given chunk IDs.

        Args:
            chunk_ids: List of chunk IDs whose vectors are needed.

        Returns:
            A 2D numpy array of embedding vectors.

        Raises:
            ValueError: If the vector index has not been initialised, or none
                of the chunk IDs are found.
        """
        self._require_index()
        return self.vector_database.get_vectors(chunk_ids)
