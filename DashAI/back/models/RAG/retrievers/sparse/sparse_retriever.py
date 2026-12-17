import os
from typing import TYPE_CHECKING, Any, Dict, Final, List

from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.documents import Chunk
from DashAI.back.models.RAG.retrievers.persistence import SparsePersistence
from DashAI.back.models.RAG.retrievers.persistence_signature import (
    persistence_signature,
)
from DashAI.back.models.RAG.retrievers.unit_retriever import UnitRetriever
from DashAI.back.models.RAG.utils import identity_token
from DashAI.back.services.RAG.storage_layout import SPARSE_RETRIEVERS_DIRNAME
from DashAI.back.services.RAG.utils import build_corpus_content_hash

if TYPE_CHECKING:
    from DashAI.back.dependencies.database.models import RAGSparseRetriever
    from DashAI.back.services.RAG.retriever_db_service import RetrieverDBService
    from DashAI.back.services.RAG.retriever_setup_service import (
        RetrieverSetupResult,
        RetrieverSetupService,
    )

#: Schema param name of the distance function applied to the fitted matrix.
SIMILARITY_FUNCTION_FIELD: Final[str] = "similarity_function"

#: Prefix of the content-addressed folder that holds one fitted sparse retriever.
SPARSE_FOLDER_PREFIX: Final[str] = "sparse_retriever_id-"


class SparseRetriever(UnitRetriever):
    """Abstract base for sparse (keyword-based) retrievers.

    Uses term-frequency based representations (e.g. TF-IDF, BM25) for
    document retrieval.
    """

    DISPLAY_NAME: str = MultilingualString(
        en="Keyword Retriever",
        es="Recuperador por Palabras Clave",
        pt="Recuperador por Palavras-chave",
        de="Stichwort-Retriever",
        zh="关键词检索器",
    )
    DESCRIPTION: str = MultilingualString(
        en="Sparse retriever using term-frequency based representations.",
        es="Recuperador disperso que usa representaciones basadas en"
        " frecuencia de términos.",
        pt="Recuperador disperso que usa representações baseadas em"
        " frequência de termos.",
        de="Sparser Retriever, der auf Termhäufigkeit basierende"
        " Darstellungen verwendet.",
        zh="使用基于词频表示的稀疏检索器。",
    )
    CATEGORY: MultilingualString = MultilingualString(
        en="Keyword retrievers",
        es="Recuperadores por palabras clave",
        pt="Recuperadores por palavras-chave",
        de="Stichwort-Retriever",
        zh="关键词检索器",
    )

    PERSISTENCE_TYPE = SparsePersistence

    def __init__(self, **kwargs):
        """Initialize the sparse retriever and its load-state flag."""
        super().__init__(**kwargs)
        self._state_loaded = False

    # ── Persistence family (sparse rows and content-addressed folders) ─

    @classmethod
    def find_cached(
        cls,
        db: "RetrieverDBService",
        identity_params: Dict[str, Any],
        chunk_set_id: int,
    ) -> "RAGSparseRetriever | None":
        """Return the stored sparse row of this class for a configuration.

        Args:
            db: The retriever database service.
            identity_params: The persistence signature of the configuration.
            chunk_set_id: The chunk set the retriever was fitted on.

        Returns:
            The matching sparse row, or ``None`` when it is not fitted.
        """
        return db.find_sparse(cls.__name__, identity_params, chunk_set_id)

    @classmethod
    def load_cached(
        cls,
        service: "RetrieverSetupService",
        identity_params: Dict[str, Any],
        model_params: Dict[str, Any],
    ) -> "RetrieverSetupResult | None":
        """Restore this class's fitted state from its stored folder.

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
        persistence = SparsePersistence(model_dir=record.storage_folder)
        return service.restore_unit(cls, record, persistence, model_params)

    @classmethod
    def build_persistence(
        cls,
        service: "RetrieverSetupService",
        params: Dict[str, Any],
    ) -> SparsePersistence:
        """Return a persistence whose folder is addressed by the fitted content.

        The folder is derived from the retriever class, the parameters that
        actually shape the fitted matrix, and a hash of the corpus content. No
        session id, chunk-set id or chunk-set signature participates: two
        sessions over the same corpus with the same configuration share one
        fitted state, while a different corpus produces a different folder.

        The identity is the retriever's persistence signature: the query-time
        parameters the class declares in ``NON_PERSISTENT_PARAMS`` (the
        retrieve-then-expand options, ``top_k``, the distance metric) are
        left out, while everything that changes the fitted matrix stays,
        including the parameters of nested components such as the vectorizer.

        Args:
            service: The setup service that owns the infrastructure.
            params: Raw configuration parameters.

        Returns:
            A SparsePersistence instance pointing to the computed folder.
        """
        artifact_params = persistence_signature(cls, params, service.registry)
        identity = identity_token(
            {
                "class_name": cls.__name__,
                "params": dict(sorted(artifact_params.items())),
                "corpus": build_corpus_content_hash(service.chunks),
                "chunking": service.chunking_key,
            }
        )
        return SparsePersistence(
            model_dir=service.artifact_folder(
                SPARSE_RETRIEVERS_DIRNAME, f"{SPARSE_FOLDER_PREFIX}{identity}"
            )
        )

    @classmethod
    def prepare_save(
        cls,
        service: "RetrieverSetupService",
        model: "SparseRetriever",
    ) -> None:
        """Write the fitted state to its folder unless it was just loaded from it.

        Args:
            service: The setup service that owns the infrastructure.
            model: The initialized sparse retriever being saved.
        """
        model_dir = model.persistence.model_dir
        if model.needs_save() or not model_dir or not os.path.isdir(model_dir):
            model.save()

    @classmethod
    def save_rows(
        cls,
        service: "RetrieverSetupService",
        model: "SparseRetriever",
        sorted_params: Dict[str, Any],
        bridge_id: int,
    ) -> None:
        """Write this class's sparse row, pointing at the fitted folder.

        Args:
            service: The setup service that owns the infrastructure.
            model: The initialized sparse retriever being saved.
            sorted_params: Deterministically sorted parameters, the cache key.
            bridge_id: Primary key of the bridge record of *model*.
        """
        service.db_service.save_sparse(
            cls.__name__,
            sorted_params,
            model.persistence.model_dir,
            bridge_id,
            service.chunk_set_id,
            commit=False,
        )

    @classmethod
    def discard_unsaved(
        cls,
        service: "RetrieverSetupService",
        model: "SparseRetriever",
    ) -> None:
        """Keep the fitted folder after a failed save.

        The folder is content-addressed and may be shared with another session
        over the same corpus, so a failed row does not justify deleting it.

        Args:
            service: The setup service that owns the infrastructure.
            model: The retriever whose persistence failed.
        """

    # ── Fitted state ──────────────────────────────────────────────────

    def _chunks_by_id(self) -> Dict[int, Chunk]:
        """Return the chunks the retriever was given, keyed by chunk id.

        The saved row maps hold only chunk ids, so the chunk text is read
        from the chunk set rather than kept in the retriever files.

        Returns
        -------
        Dict[int, Chunk]
            Every chunk of every document, keyed by ``Chunk.id``.
        """
        return {
            chunk.id: chunk
            for document_chunks in self._require_chunks().values()
            for chunk in document_chunks.values()
        }

    def _ordered_chunks(self) -> List[Chunk]:
        """Return the chunks in matrix-row order.

        Documents are taken by ascending id and chunks by ascending position, so
        the row order is a property of the corpus rather than of the dict
        insertion order. A matrix written by another session over the same
        corpus therefore lines up row for row.

        Returns
        -------
        List[Chunk]
            Every chunk of every document, in row order.
        """
        return [
            chunk
            for document_id in sorted(self._require_chunks())
            for _, chunk in sorted(self._require_chunks()[document_id].items())
        ]

    def row_map_for_corpus(self) -> Dict[int, int]:
        """Return the ``row -> chunk id`` map this corpus produces.

        Returns
        -------
        Dict[int, int]
            The map the fitted matrices must be indexed with.
        """
        return {row: chunk.id for row, chunk in enumerate(self._ordered_chunks())}

    def needs_save(self) -> bool:
        """Return whether the fitted state still has to be written to disk.

        ``RetrieverSetupService`` persists a sparse retriever only when this is
        true, so a folder that was just loaded is not rewritten.

        Returns
        -------
        bool
            ``True`` when the state was fitted rather than loaded.
        """
        return not self._state_loaded

    def _row_map_matches_corpus(self, row_map: Dict[int, int]) -> bool:
        """Return whether a persisted ``row -> chunk id`` map fits the corpus.

        The storage folder is content-addressed, so a map written by another
        session over the same corpus is valid here. A folder wired by hand to a
        different corpus, or fitted with a different row order, would otherwise
        resolve rows to the wrong chunk (or fail with a bare ``KeyError`` at
        query time), so the whole mapping is compared, not just the id set.

        Parameters
        ----------
        row_map : Dict[int, int]
            The persisted ``row -> chunk id`` mapping.

        Returns
        -------
        bool
            ``True`` when the map is exactly the one this corpus produces.
        """
        return row_map == self.row_map_for_corpus()
