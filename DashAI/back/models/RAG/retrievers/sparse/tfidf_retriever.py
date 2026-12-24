import logging
import os
import pickle
from typing import ClassVar, Dict, List, Tuple

import numpy as np

from DashAI.back.core.atomic import atomic_open
from DashAI.back.core.schema_fields import (
    component_field,
    int_field,
    schema_field,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.retrievers.capabilities import ChunkVectorScorer
from DashAI.back.models.RAG.retrievers.retrieval_expansion import (
    TOP_K_FIELD,
    RetrievalExpansionSchema,
)
from DashAI.back.models.RAG.retrievers.retrieval_result import RetrievalResult
from DashAI.back.models.RAG.retrievers.similarity import (
    BaseSimilarityMetric,
    CosineSimilarity,
    require_similarity_metric,
)
from DashAI.back.models.RAG.retrievers.sparse.sparse_retriever import (
    SIMILARITY_FUNCTION_FIELD,
    SparseRetriever,
)

log = logging.getLogger(__name__)


class TFIDFRetrieverSchema(RetrievalExpansionSchema):
    """Schema for :class:`TFIDFRetriever`.

    Attributes:
        vectorizer: The TF-IDF converter fitted on the chunks.
        similarity_function: Distance metric component for vector comparison.
        top_k: Number of chunks to select.
    """

    vectorizer: schema_field(
        component_field(parent="TFIDFConverter"),
        placeholder={"component": "TFIDFConverter", "params": {"max_features": None}},
        description=MultilingualString(
            en="TF-IDF vectorizer fitted on the chunks.",
            es="Vectorizador TF-IDF ajustado sobre los segmentos.",
            pt="Vetorizador TF-IDF ajustado sobre os fragmentos.",
            de="TF-IDF-Vektorisierer, der auf die Chunks angepasst wird.",
            zh="在文本块上拟合的 TF-IDF 向量化器。",
        ),
        alias=MultilingualString(
            en="Vectorizer",
            es="Vectorizador",
            pt="Vetorizador",
            de="Vektorisierer",
            zh="向量化器",
        ),
    )  # type: ignore

    similarity_function: schema_field(
        component_field(parent=BaseSimilarityMetric.__name__),
        placeholder={"component": CosineSimilarity.__name__, "params": {}},
        description=MultilingualString(
            en="Distance metric for comparing TF-IDF vectors.",
            es="Métrica de distancia para comparar vectores TF-IDF.",
            pt="Métrica de distância para comparar vetores TF-IDF.",
            de="Distanzmetrik zum Vergleichen von TF-IDF-Vektoren.",
            zh="用于比较 TF-IDF 向量的距离度量。",
        ),
        alias=MultilingualString(
            en="Similarity function",
            es="Función de similitud",
            pt="Função de similaridade",
            de="Ähnlichkeitsfunktion",
            zh="相似度函数",
        ),
    )  # type: ignore

    top_k: schema_field(
        int_field(ge=1),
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


class TFIDFRetriever(SparseRetriever, ChunkVectorScorer):
    """Sparse retriever using TF-IDF vectorization for document retrieval.

    Fits a :class:`sklearn.feature_extraction.text.TfidfVectorizer` on
    the injected chunks and retrieves via pairwise distance.
    """

    #: The distance metric and ``top_k`` are applied at query time; only the
    #: vectorizer shapes the fitted matrix.
    NON_PERSISTENT_PARAMS = SparseRetriever.NON_PERSISTENT_PARAMS + (
        SIMILARITY_FUNCTION_FIELD,
        TOP_K_FIELD,
    )

    DISPLAY_NAME: str = MultilingualString(
        en="TF-IDF Retriever",
        es="Recuperador TF-IDF",
        pt="Recuperador TF-IDF",
        de="TF-IDF-Retriever",
        zh="TF-IDF 检索器",
    )
    DESCRIPTION: str = MultilingualString(
        en="Sparse retriever using TF-IDF vectorization for document retrieval.",
        es="Recuperador disperso que usa vectorización TF-IDF para"
        " recuperar documentos.",
        pt="Recuperador disperso que usa vetorização TF-IDF para recuperar documentos.",
        de="Sparser Retriever, der die TF-IDF-Vektorisierung zur"
        " Dokumentabfrage verwendet.",
        zh="使用 TF-IDF 向量化进行文档检索的稀疏检索器。",
    )

    REPRESENTATION = MultilingualString(
        en="similarity {similarity_function}, top-k {top_k}",
        es="similitud {similarity_function}, top-k {top_k}",
        pt="similaridade {similarity_function}, top-k {top_k}",
        de="Ähnlichkeit {similarity_function}, top-k {top_k}",
        zh="相似度 {similarity_function}，top-k {top_k}",
    )

    SCHEMA = TFIDFRetrieverSchema
    HONORS_TOP_K: ClassVar[bool] = True

    @classmethod
    def _get_main_parameters(cls) -> Dict[str, str]:
        """Return the TF-IDF similarity function and top-k paths."""
        return {
            "similarity_function": "similarity_function",
            "top_k": "top_k",
        }

    def __init__(self, **kwargs):
        """Initialize the TF-IDF retriever.

        Args:
            **kwargs: Must contain ``vectorizer``, ``similarity_function``
                (a ``BaseSimilarityMetric`` instance), and ``top_k``.

        Raises:
            TypeError: If ``similarity_function`` is not a
                ``BaseSimilarityMetric``.
        """
        super().__init__(**kwargs)

        self._converter = self.params.pop("vectorizer")
        self._similarity_metric = require_similarity_metric(
            self.params.pop("similarity_function")
        )
        self._top_k = self.params.pop("top_k")

    def init_model(self) -> None:
        """Restore saved state or fit the vectorizer from scratch."""
        if not self.load():
            self._fit()
        self._chunk_lookup = self._chunks_by_id()

    def load(self) -> bool:
        """Load a previously saved TF-IDF state from disk.

        The storage folder is content-addressed, so the state may have been
        fitted by another session over the same corpus. The persisted map holds
        chunk ids, which this session resolves through its own chunks, so the
        state is reused as-is.

        Returns:
            ``True`` if state was loaded successfully, ``False`` if
            no saved state exists or loading failed.
        """
        if self._persistence.model_dir is None:
            return False
        model_dir = self._persistence.model_dir
        try:
            with open(os.path.join(model_dir, "tfidf_vectorizer.pkl"), "rb") as f:
                vectorizer = pickle.load(f)
            with open(os.path.join(model_dir, "tf_idf_matrix.pkl"), "rb") as f:
                tf_idf_matrix = pickle.load(f)
            with open(os.path.join(model_dir, "matrix_row_to_chunk_id.pkl"), "rb") as f:
                matrix_row_to_chunk_id = pickle.load(f)
            if not self._row_map_matches_corpus(matrix_row_to_chunk_id):
                log.warning(
                    "Persisted TF-IDF state does not describe the current corpus; "
                    "refitting from the injected chunks."
                )
                return False
            self._converter.vectorizer = vectorizer
            self._converter.fitted = True
            self._tf_idf_matrix = tf_idf_matrix
            self.matrix_row_to_chunk_id = matrix_row_to_chunk_id
            self._state_loaded = True
            return True
        except FileNotFoundError:
            # Nothing saved yet is the normal first run, not a failure: the
            # caller fits the retriever from the corpus instead.
            log.debug("No saved TF-IDF state in %s; it will be fitted.", model_dir)
            return False
        except Exception as e:
            log.error("Error loading TFIDF state: %s", e)
            return False

    def save(self) -> None:
        """Persist the vectorizer, TF-IDF matrix, and row to chunk id map to disk.

        Raises:
            ValueError: If ``persistence.model_dir`` is ``None``.
        """
        model_dir = self._persistence.model_dir
        if model_dir is None:
            raise ValueError(
                "Cannot save TFIDFRetriever: persistence.model_dir is None."
            )
        os.makedirs(model_dir, exist_ok=True)
        to_save = {
            "tfidf_vectorizer.pkl": self._converter.vectorizer,
            "tf_idf_matrix.pkl": self._tf_idf_matrix,
            "matrix_row_to_chunk_id.pkl": self.matrix_row_to_chunk_id,
        }
        for fname, obj in to_save.items():
            with atomic_open(os.path.join(model_dir, fname), "wb") as f:
                pickle.dump(obj, f)

    def _fit(self):
        """Fit the TF-IDF vectorizer on all chunk texts and build the matrix."""
        self._state_loaded = False
        self.matrix_row_to_chunk_id: Dict[int, int] = self.row_map_for_corpus()
        chunk_texts = [chunk.text for chunk in self._ordered_chunks()]
        self._tf_idf_matrix = self._converter.fit_matrix(chunk_texts)

    @property
    def similarity_function(self) -> str:
        """Return the configured similarity function.

        The raw configuration key is ``similarity_function``; the live value is
        stored as ``_similarity_metric`` during construction. Exposing the name
        of its component under the configuration name lets the schema-summary
        resolver find it on directly constructed instances.

        Returns:
            Class name of the configured distance metric component.
        """
        return type(self._similarity_metric).__name__

    @property
    def retrieval_top_k(self) -> int:
        """Return the configured top-k value.

        Returns:
            Number of chunks to retrieve.
        """
        return self._top_k

    def retrieve(self, query: str, top_k: int | None = None) -> RetrievalResult:
        """Retrieve the top-k chunks by TF-IDF similarity.

        Args:
            query: The search query string.
            top_k: Override for the default ``top_k``. Uses the
                configured value if ``None``.

        Returns:
            A ``(chunks, trace)`` tuple, where ``chunks`` is ordered by
            distance and ``trace`` is this retriever's trace node.
        """
        self._check_infra()
        k = top_k if top_k is not None else self._top_k
        query_vector = self._converter.transform_matrix([query])
        distances = self._similarity_metric.distances(
            query_vector, self._tf_idf_matrix
        ).flatten()
        top_indices = np.argsort(distances)[:k]
        results = [
            self._chunk_lookup[self.matrix_row_to_chunk_id[idx]] for idx in top_indices
        ]
        results = self._finalize_retrieval(results)
        return RetrievalResult(results, self.build_trace_node(results))

    def score_chunks(self, chunk_ids: List[int], query: str) -> List[Tuple[int, float]]:
        """Score a set of chunk IDs against the query.

        Args:
            chunk_ids: List of chunk IDs to score.
            query: The search query string.

        Returns:
            A list of ``(chunk_id, distance)`` tuples sorted by distance.
        """
        self._check_infra()
        query_vector = self._converter.transform_matrix([query])
        chunk_id_to_row = {
            chunk_id: row for row, chunk_id in self.matrix_row_to_chunk_id.items()
        }
        rows, valid_ids = [], []
        for cid in chunk_ids:
            row = chunk_id_to_row.get(cid)
            if row is not None:
                rows.append(row)
                valid_ids.append(cid)
        if not rows:
            return []
        distances = self._similarity_metric.distances(
            query_vector, self._tf_idf_matrix[rows]
        ).flatten()
        scored = list(zip(valid_ids, distances.tolist(), strict=True))
        scored.sort(key=lambda x: x[1])
        return scored

    def get_chunk_vectors(self, chunk_ids: List[int]) -> np.ndarray:
        """Return the TF-IDF vectors for the given chunk IDs.

        Lets this retriever be the child of an :class:`MMRRerankerRetriever`,
        which compares candidates through these vectors.

        Args:
            chunk_ids: List of chunk IDs whose vectors are needed.

        Returns:
            A 2D numpy array of TF-IDF vectors, one row per chunk found.

        Raises:
            RAGRetrieverError: If the infrastructure has not been injected.
            ValueError: If none of the provided chunk IDs are found in
                the matrix.
        """
        self._check_infra()
        chunk_id_to_row = {
            chunk_id: row for row, chunk_id in self.matrix_row_to_chunk_id.items()
        }
        rows = []
        for cid in chunk_ids:
            row = chunk_id_to_row.get(cid)
            if row is not None:
                rows.append(row)
        if not rows:
            raise ValueError(
                f"None of the provided chunk_ids {chunk_ids} were found "
                "in the TF-IDF matrix."
            )
        return self._tf_idf_matrix[rows].toarray()
