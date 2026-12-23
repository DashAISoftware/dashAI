import os
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, ClassVar, Dict, Final, List, Tuple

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
from DashAI.back.core.schema_fields.component_field import is_component_ref
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.documents import Chunk
from DashAI.back.models.RAG.exceptions import (
    RAGEmbeddingLoadError,
    RAGRetrieverError,
    RAGRetrieverMissingParameterError,
)
from DashAI.back.models.RAG.retrievers.base_retriever import Closeable
from DashAI.back.models.RAG.retrievers.capabilities import ChunkVectorScorer
from DashAI.back.models.RAG.retrievers.persistence import DensePersistence
from DashAI.back.models.RAG.retrievers.persistence_signature import reference_signature
from DashAI.back.models.RAG.retrievers.ref_utils import (
    COMPONENT_KEY,
    PARAMS_KEY,
    resolve_component_class,
)
from DashAI.back.models.RAG.retrievers.retrieval_expansion import (
    TOP_K_FIELD,
    RetrievalExpansionSchema,
)
from DashAI.back.models.RAG.retrievers.retrieval_result import RetrievalResult
from DashAI.back.models.RAG.retrievers.similarity import CosineSimilarity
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
from DashAI.back.models.RAG.utils import identity_token
from DashAI.back.services.RAG.storage_layout import (
    EMBEDDINGS_DIRNAME,
    VECTOR_INDEXES_DIRNAME,
)
from DashAI.back.services.RAG.utils import build_corpus_content_hash

if TYPE_CHECKING:
    from DashAI.back.dependencies.database.models import RAGDenseRetriever
    from DashAI.back.services.RAG.retriever_db_service import RetrieverDBService
    from DashAI.back.services.RAG.retriever_setup_service import (
        RetrieverSetupResult,
        RetrieverSetupService,
    )

#: Schema param name of the vector database the chunk embeddings are searched in.
VECTOR_DATABASE_FIELD: Final[str] = "vector_database"

#: Schema param name of the embedding model that encodes chunks and queries.
EMBEDDING_MODEL_FIELD: Final[str] = "embedding_model"

#: Name of the file holding one document's embedding matrix.
EMBEDDINGS_FILENAME: Final[str] = "embeddings.npy"

#: Prefix of the folder that holds one dense retriever's saved vector index.
VECTOR_INDEX_DIR_PREFIX: Final[str] = "vector_index-"

#: Format of the folder a matrix had before folders were addressed by content.
LEGACY_MATRIX_DIR_FORMAT: Final[str] = (
    "doc_id-{doc_id}__chunk_set_id-{chunk_set_id}__embedding_model_id-{model_id}"
)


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
            es="Modelo de embedding a usar para codificar segmentos.",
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
            es="Base de datos vectorial que guarda los vectores de los segmentos "
            "y busca en ellos, con la métrica de distancia que usa para ordenar.",
            pt="Banco de dados vetorial que guarda os vetores dos fragmentos e "
            "pesquisa neles, com a métrica de distância usada para ordenar.",
            de="Vektordatenbank, die die Chunk-Vektoren speichert und durchsucht, "
            "mit der Distanzmetrik, nach der sie sortiert.",
            zh="存储并搜索文本块向量的向量数据库，以及其排序所用的距离度量。",
        ),
        alias=MultilingualString(
            en="Vector database",
            es="Base de datos vectorial",
            pt="Banco de dados vetorial",
            de="Vektordatenbank",
            zh="向量数据库",
        ),
    )  # type: ignore

    top_k: schema_field(
        int_field(gt=0),
        placeholder=5,
        description=MultilingualString(
            en="Number of chunks to select.",
            es="Número de segmentos a seleccionar.",
            pt="Número de fragmentos a selecionar.",
            de="Anzahl der auszuwählenden Chunks.",
            zh="要选择的块数量。",
        ),
        alias=MultilingualString(
            en="Selected chunks (top-k)",
            es="Segmentos seleccionados (top-k)",
            pt="Trechos selecionados (top-k)",
            de="Ausgewählte Fragmente (Top-k)",
            zh="已选片段（top-k）",
        ),
    )  # type: ignore


class DenseEmbeddingRetriever(UnitRetriever, ChunkVectorScorer):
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
    HONORS_TOP_K: ClassVar[bool] = True

    PERSISTENCE_TYPE = DensePersistence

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
        self._written_matrix_dirs: list[str] = []

    # ── Persistence family (embedding matrices and the saved vector index) ─

    @staticmethod
    def matrix_dir_name(doc_id: int, content_key: str, embedding_model_id: int) -> str:
        """Return the content-addressed folder name of one document's matrix.

        Args:
            doc_id: Owning document id.
            content_key: Content hash of the document's chunks, independent of any
                database id, so the same content resolves to the same folder across
                sessions.
            embedding_model_id: Embedding model identifier.

        Returns:
            ``doc_id-{doc_id}__content-{content_key}__embedding_model_id-{id}``.
        """
        return (
            f"doc_id-{doc_id}__content-{content_key}__"
            f"embedding_model_id-{embedding_model_id}"
        )

    @staticmethod
    def matrix_path(matrix_dir: str) -> str:
        """Return the embedding matrix file inside a document's matrix folder.

        Args:
            matrix_dir: The matrix folder of one document.

        Returns:
            The path of its ``embeddings.npy`` file.
        """
        return os.path.join(matrix_dir, EMBEDDINGS_FILENAME)

    @classmethod
    def find_cached(
        cls,
        db: "RetrieverDBService",
        identity_params: Dict[str, Any],
        chunk_set_id: int,
    ) -> "RAGDenseRetriever | None":
        """Return the stored dense row of this class for a configuration.

        Args:
            db: The retriever database service.
            identity_params: The persistence signature of the configuration.
            chunk_set_id: The chunk set the retriever was fitted on.

        Returns:
            The matching dense row, or ``None`` when it is not fitted.
        """
        return db.find_dense(cls.__name__, identity_params, chunk_set_id)

    @classmethod
    def load_cached(
        cls,
        service: "RetrieverSetupService",
        identity_params: Dict[str, Any],
        model_params: Dict[str, Any],
    ) -> "RetrieverSetupResult | None":
        """Rebuild this class's retriever on the embeddings of its stored row.

        Args:
            service: The setup service that owns the infrastructure.
            identity_params: The persistence signature of the configuration.
            model_params: Full configuration, used to build the live model.

        Returns:
            The initialized retriever with its bridge id, or ``None`` if the
            configuration is not fitted yet.
        """
        record = cls.find_cached(
            service.db_service, identity_params, service.chunk_set_id
        )
        if record is None:
            return None
        persistence = cls.persistence_for(
            service, record.embedding_model_id, model_params
        )
        return service.restore_unit(cls, record, persistence, model_params)

    @classmethod
    def build_persistence(
        cls,
        service: "RetrieverSetupService",
        params: Dict[str, Any],
    ) -> DensePersistence:
        """Return the persistence of a dense retriever built from *params*.

        The embedding model is resolved through the database first, so its
        record id keys every matrix folder.

        Args:
            service: The setup service that owns the infrastructure.
            params: Raw configuration parameters, with ``embedding_model`` in
                component-reference format.

        Returns:
            A DensePersistence with per-document matrix folders and the folder of
            the vector index, when the vector database keeps one.

        Raises:
            RAGRetrieverMissingParameterError: If ``embedding_model`` is missing or
                is not a component reference with its params.
        """
        embedding_model_id = cls._embedding_model_id(service, params)
        return cls.persistence_for(service, embedding_model_id, params)

    @classmethod
    def _embedding_model_id(
        cls, service: "RetrieverSetupService", params: Dict[str, Any]
    ) -> int:
        """Return the record id of the embedding model that *params* references.

        Raises:
            RAGRetrieverMissingParameterError: If the reference is malformed.
        """
        reference = params.get(EMBEDDING_MODEL_FIELD)
        if not is_component_ref(reference) or not isinstance(
            reference[PARAMS_KEY], dict
        ):
            raise RAGRetrieverMissingParameterError(
                f"{cls.__name__} needs an '{EMBEDDING_MODEL_FIELD}' component "
                f"reference with its params, got {reference!r}."
            )
        # Query-time/speed knobs (e.g. batch_size) must not key the embedding
        # row, or changing them would re-embed every document.
        identity_parameters = reference_signature(reference, service.registry)[
            PARAMS_KEY
        ]
        record = service.db_service.find_or_create_embedding_model(
            reference[COMPONENT_KEY],
            identity_parameters,
            commit=False,
        )
        return record.id

    @classmethod
    def persistence_for(
        cls,
        service: "RetrieverSetupService",
        embedding_model_id: int,
        params: Dict[str, Any],
    ) -> DensePersistence:
        """Return the persistence of the given embedding model over every document.

        Each folder is addressed by the document's own content, so the same
        document and embedding model reuse one matrix across sessions and
        ``compute_missing_embeddings`` skips re-embedding it.

        Args:
            service: The setup service that owns the infrastructure.
            embedding_model_id: FK to the embedding model record.
            params: The retriever's configuration, whose ``vector_database``
                reference decides where the vector index is saved.

        Returns:
            A DensePersistence over every document of the service's corpus.
        """
        matrix_dirs = {
            doc_id: cls._matrix_dir_for(
                service, doc_id, document_chunks, embedding_model_id
            )
            for doc_id, document_chunks in service.chunks.items()
        }
        return DensePersistence(
            matrix_dirs=matrix_dirs,
            embedding_model_id=embedding_model_id,
            vector_index_dir=cls._vector_index_dir(service, embedding_model_id, params),
        )

    @classmethod
    def _matrix_dir_for(
        cls,
        service: "RetrieverSetupService",
        doc_id: int,
        document_chunks: Dict[int, Chunk],
        embedding_model_id: int,
    ) -> str:
        """Return the folder to read or write one document's matrix from.

        A session indexed before the folders were addressed by content keeps
        its matrices under the legacy name; while the content folder holds no
        matrix yet, that folder is used instead, so the first answer after an
        upgrade does not embed the documents again.
        """
        content_key = identity_token(
            {
                "corpus": build_corpus_content_hash({doc_id: document_chunks}),
                "chunking": service.chunking_key,
            }
        )
        content_dir = service.artifact_folder(
            EMBEDDINGS_DIRNAME,
            cls.matrix_dir_name(doc_id, content_key, embedding_model_id),
        )
        if os.path.isfile(cls.matrix_path(content_dir)):
            return content_dir
        legacy_dir = service.artifact_folder(
            EMBEDDINGS_DIRNAME,
            LEGACY_MATRIX_DIR_FORMAT.format(
                doc_id=doc_id,
                chunk_set_id=service.chunk_set_id,
                model_id=embedding_model_id,
            ),
        )
        if os.path.isfile(cls.matrix_path(legacy_dir)):
            return legacy_dir
        return content_dir

    @classmethod
    def _vector_index_dir(
        cls,
        service: "RetrieverSetupService",
        embedding_model_id: int,
        params: Dict[str, Any],
    ) -> str | None:
        """Return the folder that holds a dense retriever's saved vector index.

        The index belongs to one retriever over one chunk set, so the folder is
        named after the chunk set, the embedding model and the vector database's
        persistence signature (its query-time knobs are left out, so tuning them
        reuses the index). It is not shared between sessions: the rows of an
        index are addressed by the chunk set's ordinals, and the folder goes with
        the dense retriever row that records it.

        Returns:
            The absolute folder path, or ``None`` when the vector database does
            not persist its index.

        Raises:
            KeyError: If ``params`` has no ``vector_database`` reference.
            RAGComponentNotFoundError: If the vector database is not registered.
        """
        reference = params[VECTOR_DATABASE_FIELD]
        database_class = resolve_component_class(
            service.registry, reference[COMPONENT_KEY]
        )
        if not database_class.PERSISTS_INDEX:
            return None
        identity = identity_token(
            {
                "chunk_set_id": service.chunk_set_id,
                "corpus": build_corpus_content_hash(service.chunks),
                "chunking": service.chunking_key,
                "embedding_model_id": embedding_model_id,
                "vector_database": reference_signature(reference, service.registry),
            }
        )
        return service.artifact_folder(
            VECTOR_INDEXES_DIRNAME, f"{VECTOR_INDEX_DIR_PREFIX}{identity}"
        )

    @classmethod
    def prepare_save(
        cls,
        service: "RetrieverSetupService",
        model: UnitRetriever,
    ) -> None:
        """Record the embedding matrices that were computed but not yet stored.

        A matrix already recorded for this chunk set is skipped, and a folder
        without a matrix file is skipped too.

        Args:
            service: The setup service that owns the infrastructure.
            model: The initialized dense retriever being saved.
        """
        persistence = model.persistence
        for doc_id, matrix_dir in persistence.matrix_dirs.items():
            path = cls.matrix_path(matrix_dir)
            if not os.path.exists(path):
                continue
            if service.db_service.find_embedding_matrix(
                doc_id, service.chunk_set_id, persistence.embedding_model_id
            ):
                continue
            shape = list(np.load(path).shape)
            service.db_service.save_embedding_matrix(
                doc_id,
                service.chunk_set_id,
                persistence.embedding_model_id,
                matrix_dir,
                shape,
                commit=False,
            )

    @classmethod
    def save_rows(
        cls,
        service: "RetrieverSetupService",
        model: UnitRetriever,
        sorted_params: Dict[str, Any],
        bridge_id: int,
    ) -> None:
        """Write this class's dense row, pointing at its embedding model and index.

        Args:
            service: The setup service that owns the infrastructure.
            model: The initialized dense retriever being saved.
            sorted_params: Deterministically sorted parameters, the cache key.
            bridge_id: Primary key of the bridge record of *model*.
        """
        persistence = model.persistence
        service.db_service.save_dense(
            cls.__name__,
            sorted_params,
            bridge_id,
            service.chunk_set_id,
            persistence.embedding_model_id,
            vector_index_folder=persistence.vector_index_dir,
            commit=False,
        )

    @classmethod
    def discard_unsaved(
        cls,
        service: "RetrieverSetupService",
        model: "DenseEmbeddingRetriever",
    ) -> None:
        """Delete what a failed dense setup computed and no row records.

        The vector index folder and the matrix folders this attempt wrote are
        removed. No row records either of them, so nothing else would remove
        them. Matrices that were already on disk are kept, since other sessions
        may read them.

        Args:
            service: The setup service that owns the infrastructure.
            model: The retriever whose persistence failed.
        """
        if model.persistence.vector_index_dir is not None:
            service.delete_storage(model.persistence.vector_index_dir)
        for matrix_dir in model.written_matrix_dirs:
            service.delete_storage(matrix_dir)

    @property
    def written_matrix_dirs(self) -> tuple[str, ...]:
        """The matrix folders this instance computed, not the ones it found.

        A matrix folder that already held a matrix before this instance ran is
        shared with other sessions and is never listed here.
        """
        return tuple(self._written_matrix_dirs)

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
        if isinstance(self.embedding_model, Closeable):
            self.embedding_model.close()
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
        for doc_id in sorted(self._require_chunks()):
            doc_chunks = self._require_chunks()[doc_id]
            matrix_dir = self._persistence.matrix_dirs.get(doc_id)
            if matrix_dir is None or not doc_chunks:
                continue
            matrix_path = self.matrix_path(matrix_dir)
            if os.path.exists(matrix_path):
                continue
            chunk_texts = [chunk.text for _, chunk in sorted(doc_chunks.items())]
            embeddings = self.embedding_model.encode(chunk_texts, role=PASSAGE)
            os.makedirs(matrix_dir, exist_ok=True)
            with atomic_open(matrix_path, "wb") as f:
                np.save(f, embeddings)
            self._written_matrix_dirs.append(matrix_dir)

    def init_vector_index(self):
        """Fill the vector database with the persisted embeddings of every chunk.

        Builds the ``_chunk_key_by_id`` (chunk id -> ``(document id, dict key)``)
        lookup mapping, then either loads the database's saved index or builds it
        from the per-document ``embeddings.npy`` matrices stacked in row order.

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
        self._chunk_key_by_id: Dict[int, Tuple[int, int]] = {}
        rows = _IndexRows()
        for doc_id in sorted(self._require_chunks()):
            chunks = self._require_chunks()[doc_id]
            if not chunks:
                continue
            matrix_dir = self._persistence.matrix_dirs.get(doc_id)
            if matrix_dir is None:
                raise RAGEmbeddingLoadError(
                    f"Document {doc_id} has {len(chunks)} chunks but no embeddings "
                    "folder."
                )
            matrix_path = self.matrix_path(matrix_dir)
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
            RAGRetrieverError: If :meth:`init_vector_index` has never produced an
                index.
        """
        if self._indexed:
            return
        if self._released:
            self.init_vector_index()
        if not self._indexed:
            raise RAGRetrieverError("Vector index not initialized.")
        self._released = False

    @property
    def retrieval_top_k(self) -> int:
        """Return the configured top-k value.

        Returns:
            Number of chunks to retrieve.
        """
        return self._top_k

    def retrieve(self, query: str, top_k: int | None = None) -> RetrievalResult:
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
            RAGRetrieverError: If the vector index has not been initialised.
        """
        self._check_infra()
        self._require_index()
        k = top_k if top_k is not None else self._top_k
        query_embedding = self.embedding_model.encode([query], role=QUERY)[0]
        results = []
        for chunk_id, _ in self.vector_database.search(query_embedding, k):
            doc_id, chunk_key = self._chunk_key_by_id[chunk_id]
            results.append(self._require_chunks()[doc_id][chunk_key])
        results = self._finalize_retrieval(results)
        return RetrievalResult(results, self.build_trace_node(results))

    def score_chunks(self, chunk_ids: List[int], query: str) -> List[Tuple[int, float]]:
        """Score a set of chunk IDs against the query.

        Args:
            chunk_ids: List of chunk IDs to score.
            query: The search query string.

        Returns:
            A list of ``(chunk_id, distance)`` tuples sorted by distance.

        Raises:
            RAGRetrieverError: If the vector index has not been initialised.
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
            RAGRetrieverError: If the vector index has not been initialised, or none
                of the chunk IDs are found.
        """
        self._require_index()
        return self.vector_database.get_vectors(chunk_ids)
