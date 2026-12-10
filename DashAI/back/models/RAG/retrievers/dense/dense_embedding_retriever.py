import os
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
from DashAI.back.models.RAG.retrievers.capabilities import ChunkScorer
from DashAI.back.models.RAG.retrievers.retrieval_expansion import (
    TOP_K_FIELD,
    RetrievalExpansionSchema,
)
from DashAI.back.models.RAG.retrievers.similarity import (
    BaseSimilarityMetric,
    CosineSimilarity,
    require_similarity_metric,
)
from DashAI.back.models.RAG.retrievers.trace_utils import retriever_trace
from DashAI.back.models.RAG.retrievers.unit_retriever import UnitRetriever

#: Schema param name of the distance metric compared against stored embeddings.
SIMILARITY_METRIC_FIELD: Final[str] = "similarity_metric"


class DenseEmbeddingRetrieverSchema(RetrievalExpansionSchema):
    """Schema for :class:`DenseEmbeddingRetriever`.

    Attributes:
        embedding_model: The embedding model component to use.
        similarity_metric: Distance metric component for vector comparison.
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

    similarity_metric: schema_field(
        component_field(parent=BaseSimilarityMetric.__name__),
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
    role. The whole chunk index is loaded into memory, which suits tens to
    low hundreds of documents.
    """

    SCHEMA = DenseEmbeddingRetrieverSchema

    #: The distance metric and ``top_k`` are applied to the stored embeddings at
    #: query time; only the embedding model shapes what is persisted.
    NON_PERSISTENT_PARAMS = UnitRetriever.NON_PERSISTENT_PARAMS + (
        SIMILARITY_METRIC_FIELD,
        TOP_K_FIELD,
    )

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
        en="{embedding_model}, similarity {similarity_metric}, top-k {top_k}",
        es="{embedding_model}, similitud {similarity_metric}, top-k {top_k}",
        pt="{embedding_model}, similaridade {similarity_metric}, top-k {top_k}",
        de="{embedding_model}, Ähnlichkeit {similarity_metric}, top-k {top_k}",
        zh="{embedding_model}，相似度 {similarity_metric}，top-k {top_k}",
    )

    @classmethod
    def _get_main_parameters(cls) -> Dict[str, str]:
        """Return the embedding model, similarity metric and top-k paths.

        The embedding model path is bare on purpose: an embedding converter is
        the model, so a direct component reference renders its class name (see
        :meth:`BaseRetriever.get_representation` for the placeholder contract).
        """
        return {
            "embedding_model": "embedding_model",
            "similarity_metric": "similarity_metric",
            "top_k": "top_k",
        }

    def __init__(self, **kwargs):
        """Initialize the dense embedding retriever.

        Parameters
        ----------
        **kwargs
            Must contain ``embedding_model`` (a ``TextEmbeddingConverter``
            instance), ``similarity_metric`` (a ``BaseSimilarityMetric``
            instance) and ``top_k``.

        Raises
        ------
        TypeError
            If ``embedding_model`` is not a ``TextEmbeddingConverter`` or
            ``similarity_metric`` is not a ``BaseSimilarityMetric``.
        """
        from DashAI.back.converters.hugging_face.text_embedding.base import (
            TextEmbeddingConverter,
        )

        embedding_model = kwargs.pop("embedding_model")
        if not isinstance(embedding_model, TextEmbeddingConverter):
            raise TypeError(
                f"Expected TextEmbeddingConverter instance, "
                f"got {type(embedding_model).__name__}"
            )
        self._similarity_metric = require_similarity_metric(
            kwargs.pop("similarity_metric")
        )
        super().__init__(**kwargs)
        self._top_k = self.params.pop("top_k")
        self.params["embedding_model"] = {
            "component": embedding_model.__class__.__name__,
            "params": dict(sorted(embedding_model.params.items())),
        }
        self.embedding_model = embedding_model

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

    def init_model(self) -> None:
        """Embed missing chunks and build the similarity matrix.

        The converter loads its model on the first ``encode`` call.
        """
        self.compute_missing_embeddings()
        self.init_similarity_matrix()

    def close(self) -> None:
        """Release the embedding model at the end of the retrieval stage.

        The retriever owns the converter for the whole session, so without this
        hook the checkpoint stays resident and the generator cannot be offloaded
        next to it. The persisted per-document matrices mean the next
        ``retrieve`` only has to load the model again, not re-index.

        The call is idempotent and safe when the converter has no ``close``
        hook of its own.
        """
        close_embedding = getattr(self.embedding_model, "close", None)
        if callable(close_embedding):
            close_embedding()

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
            matrix_path = os.path.join(matrix_dir, "embeddings.npy")
            if os.path.exists(matrix_path):
                continue
            chunk_texts = [chunk.text for _, chunk in sorted(doc_chunks.items())]
            embeddings = self.embedding_model.encode(chunk_texts, role=PASSAGE)
            os.makedirs(matrix_dir, exist_ok=True)
            with atomic_open(matrix_path, "wb") as f:
                np.save(f, embeddings)

    def init_similarity_matrix(self):
        """Load all persisted embedding matrices into a single similarity matrix.

        Builds ``similarity_matrix`` (a vertical stack of all per-document
        embedding arrays), ``matrix_row_to_chunk_id`` (row -> chunk id),
        ``chunk_id_to_doc_id`` (chunk id -> document id), and
        ``_chunk_key_by_id`` (chunk id -> ``(document id, dict key)``)
        lookup mappings.

        Chunks are keyed by their ordinal in the chunk set (``Chunk.id``),
        which is what composite retrievers (MMR reranker, sequential,
        parallel, cross-encoder) pass to ``score_chunks`` /
        ``get_chunk_vectors``.

        Rows follow ``(document id ascending, document position ascending)``
        rather than dict insertion order, so a matrix written by another
        session over the same corpus lines up with this one row for row.
        """
        self.similarity_matrix = None
        self.matrix_row_to_chunk_id = {}
        self.chunk_id_to_doc_id = {}
        self._chunk_key_by_id: Dict[int, Tuple[int, int]] = {}

        all_embeddings = []
        row_index = 0
        for doc_id in sorted(self.chunks):
            chunks = self.chunks[doc_id]
            matrix_dir = self._persistence.matrix_dirs.get(doc_id)
            if matrix_dir is None or not chunks:
                continue
            matrix_path = os.path.join(matrix_dir, "embeddings.npy")
            if not os.path.exists(matrix_path):
                continue
            for chunk_key, chunk in sorted(chunks.items()):
                chunk_id = chunk.id
                self.matrix_row_to_chunk_id[row_index] = chunk_id
                self.chunk_id_to_doc_id[chunk_id] = doc_id
                self._chunk_key_by_id[chunk_id] = (doc_id, chunk_key)
                row_index += 1
            all_embeddings.append(np.load(matrix_path))

        if all_embeddings:
            self.similarity_matrix = np.vstack(all_embeddings)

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
            ValueError: If the similarity matrix has not been
                initialised.
        """
        self._check_infra()
        if self.similarity_matrix is None:
            raise ValueError("Similarity matrix not initialized.")
        k = top_k if top_k is not None else self._top_k
        query_embedding = self.embedding_model.encode([query], role=QUERY)[0]
        distances = self._similarity_metric.distances(
            query_embedding.reshape(1, -1), self.similarity_matrix
        )[0]
        top_indices = np.argsort(distances)[:k]
        results = []
        for idx in top_indices:
            chunk_id = self.matrix_row_to_chunk_id[idx]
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
            ValueError: If the similarity matrix has not been
                initialised.
        """
        self._check_infra()
        if self.similarity_matrix is None:
            raise ValueError("Similarity matrix not initialized.")
        query_embedding = self.embedding_model.encode([query], role=QUERY)[0]
        chunk_id_to_row = {
            self.matrix_row_to_chunk_id[r]: r for r in self.matrix_row_to_chunk_id
        }
        valid_ids = [cid for cid in chunk_ids if cid in chunk_id_to_row]
        if not valid_ids:
            return []
        rows = [chunk_id_to_row[cid] for cid in valid_ids]
        distances = self._similarity_metric.distances(
            query_embedding.reshape(1, -1), self.similarity_matrix[rows]
        )[0]
        scored = list(zip(valid_ids, distances.tolist(), strict=True))
        scored.sort(key=lambda x: x[1])
        return scored

    def get_chunk_vectors(self, chunk_ids: List[int]) -> np.ndarray:
        """Return embedding vectors for the given chunk IDs.

        Args:
            chunk_ids: List of chunk IDs whose vectors are needed.

        Returns:
            A 2D numpy array of embedding vectors.

        Raises:
            ValueError: If the similarity matrix has not been
                initialised, or none of the chunk IDs are found.
        """
        if self.similarity_matrix is None:
            raise ValueError("Similarity matrix not initialized.")
        chunk_id_to_row: Dict[int, int] = {
            self.matrix_row_to_chunk_id[r]: r for r in self.matrix_row_to_chunk_id
        }
        rows = []
        for cid in chunk_ids:
            row = chunk_id_to_row.get(cid)
            if row is not None:
                rows.append(row)
        if not rows:
            raise ValueError(
                f"None of the provided chunk_ids {chunk_ids} were found "
                "in the similarity matrix."
            )
        return self.similarity_matrix[rows]
