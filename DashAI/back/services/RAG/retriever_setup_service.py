"""Service that orchestrates the complete retriever lifecycle.

Handles lookup-or-create, factory invocation, DB persistence, and embedding
matrix storage for both unit retrievers (dense/sparse) and composite retrievers
(with recursive children).

The lifecycle is divided into three explicit phases:
    Phase 1 — Construction: build the model in memory (no I/O, no DB).
    Phase 2 — Initialization: heavy I/O (embeddings, similarity matrices).
    Phase 3 — Persistence: save to DB (bridge records, sub-table rows).
"""

import json
import logging
import os
from dataclasses import dataclass
from typing import Any, Callable, Mapping, TypeVar

import numpy as np
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from DashAI.back.core.schema_fields.utils import normalize_payload
from DashAI.back.dependencies.database.models import RAGRetriever
from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.models.RAG.documents.chunk import Chunk
from DashAI.back.models.RAG.documents.source_document import SourceDocument
from DashAI.back.models.RAG.exceptions import (
    RAGRetrieverEmptyChildrenError,
    RAGRetrieverError,
    RAGRetrieverMissingParameterError,
)
from DashAI.back.models.RAG.RAG_constants import (
    COMPONENT_KEY,
    PARAMS_KEY,
)
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.composite.composite_retriever import (
    CompositeRetriever,
)
from DashAI.back.models.RAG.retrievers.dense.dense_embedding_retriever import (
    VECTOR_DATABASE_FIELD,
    DenseEmbeddingRetriever,
)
from DashAI.back.models.RAG.retrievers.persistence import (
    CompositePersistence,
    DensePersistence,
    SparsePersistence,
)
from DashAI.back.models.RAG.retrievers.persistence_signature import (
    persistence_signature,
    reference_signature,
)
from DashAI.back.models.RAG.retrievers.retriever_factory import (
    RetrieverFactory,
    composite_child_configs,
    unit_persistence_type,
)
from DashAI.back.models.RAG.retrievers.sparse.sparse_retriever import SparseRetriever
from DashAI.back.models.RAG.retrievers.unit_retriever import UnitRetriever
from DashAI.back.models.RAG.utils import hash_function
from DashAI.back.services.RAG.embedding_storage_service import EmbeddingStorageService
from DashAI.back.services.RAG.retrieval_llm_service import (
    RetrievalLLMService,
    RetrievalLLMServiceResult,
)
from DashAI.back.services.RAG.retriever_db_service import RetrieverDBService
from DashAI.back.services.RAG.storage_layout import (
    EMBEDDINGS_DIRNAME,
    SPARSE_RETRIEVERS_DIRNAME,
    VECTOR_INDEXES_DIRNAME,
)
from DashAI.back.services.RAG.utils import build_corpus_content_hash

log = logging.getLogger(__name__)

#: Prefix of the folder that holds one dense retriever's saved vector index.
VECTOR_INDEX_DIR_PREFIX = "vector_index-"

_Handler = TypeVar("_Handler")

#: Loads a cached unit retriever: ``(class_name, identity_params, model_params)``.
_UnitLoader = Callable[[str, dict[str, Any], dict[str, Any]], BaseRetriever | None]

#: Builds the persistence of a unit retriever: ``(model_class, params)``.
_UnitPersistenceBuilder = Callable[
    [type[UnitRetriever], dict[str, Any]], DensePersistence | SparsePersistence
]


def _handler_for(
    model_class: type[UnitRetriever], handlers: Mapping[type, _Handler]
) -> _Handler:
    """Return the handler registered for a unit class's persistence type.

    Args:
        model_class: The unit retriever class.
        handlers: Handlers keyed by persistence type.

    Returns:
        The handler of the class's ``PERSISTENCE_TYPE``.

    Raises:
        RAGRetrieverError: If no handler is registered for that type.
    """
    persistence_type = unit_persistence_type(model_class)
    try:
        return handlers[persistence_type]
    except KeyError as err:
        raise RAGRetrieverError(
            f"Unsupported persistence type {persistence_type.__name__} for "
            f"{model_class.__name__}."
        ) from err


@dataclass(frozen=True)
class RetrieverSetupResult:
    db_record_id: int
    model: BaseRetriever


class RetrieverSetupService:
    """Orchestrates the complete retriever lifecycle.

    Combines the pure :class:`RetrieverFactory` with database persistence
    and embedding storage so that higher-level pipeline code only needs to
    call a single ``setup()`` method per retriever configuration.

    The lifecycle is divided into three explicit phases:
        1. Construction — build the model in memory (no I/O, no DB).
           **Note:** Phase 1 includes one exception — an idempotent
           ``find_or_create_embedding_model`` call to resolve the embedding
           model id used in the :class:`DensePersistence` stub.
        2. Initialization — heavy I/O (embeddings, similarity matrices).
        3. Persistence — save to DB (bridge records, sub-table rows).

    **Composite retrievers** are never cached in the DB.  Their live object is
    always reconstructed fresh because it is lightweight to build (their
    children are individually cached). Their bridge row is reused when the same
    children are wired again in the same order, so a rebuild with an unchanged
    composite creates no new root.
    """

    def __init__(
        self,
        db: Session,
        registry: ComponentRegistry,
        env_RAG_path: str,  # noqa: N803
        chunks: dict[int, dict[int, Chunk]],
        chunk_set_id: int,
        pipeline_id: int,
        chunking_key: str,
        documents: dict[int, SourceDocument] | None = None,
    ):
        """Initialize the retriever setup service.

        Internally creates :attr:`_db_service` (:class:`RetrieverDBService`)
        and :attr:`_embedding_service` (:class:`EmbeddingStorageService`).

        Args:
            db: SQLAlchemy session.
            registry: Application component registry.
            env_RAG_path: Base RAG data directory path.
            chunks: Nested dict of chunks keyed by document_id and index.
            chunk_set_id: FK to the owning chunk set. It keys this session's DB
                rows only; fitted artifacts are addressed by content, so the
                same corpus and configuration share them across chunk sets.
            pipeline_id: FK to the owning pipeline.
            chunking_key: Session-independent hash of the chunking
                configuration. Different chunking always resolves to different
                artifact folders, even if it happens to produce identical
                chunks. Required: the chunking configuration is part of every
                artifact identity.
            documents: Optional document mapping injected into the retrievers.
        """
        self._db = db
        self._registry = registry
        self._env_RAG_path = env_RAG_path
        self._chunks = chunks
        self._chunk_set_id = chunk_set_id
        self._pipeline_id = pipeline_id
        self._documents = documents
        self._chunking_key = chunking_key
        self._db_service = RetrieverDBService(db)
        self._embedding_service = EmbeddingStorageService(
            env_RAG_path, self._db_service
        )
        self._retrieval_llms: dict[int, RetrievalLLMServiceResult] = {}

    # ── Public API ─────────────────────────────────────────────────────

    def _new_factory(self) -> RetrieverFactory:
        """Return a factory bound to this service's registry and infrastructure."""
        return RetrieverFactory(
            self._registry, self._env_RAG_path, self._chunks, self._documents
        )

    def build_model(
        self,
        component_name: str,
        params: dict[str, Any],
        persistence: DensePersistence | SparsePersistence | None = None,
    ) -> BaseRetriever:
        """Phase 1: Build model in memory. No I/O, no DB."""
        result = self._new_factory().create(component_name, params, persistence)
        return result.model

    def initialize_model(self, model: BaseRetriever) -> None:
        """Phase 2: Initialize model (load embeddings, similarity matrices)."""
        model.init_model()

    def persist_model(
        self, model: BaseRetriever, component_name: str, sorted_params: dict[str, Any]
    ) -> int:
        """Phase 3: Persist to DB and return bridge_id."""
        bridge_id = self._save_unit(model, sorted_params)
        model.set_id(bridge_id)
        return bridge_id

    def setup(
        self, component_name: str, params: dict[str, Any]
    ) -> RetrieverSetupResult:
        """Complete retriever setup: build -> initialize -> persist.

        The retrieve-then-expand options are post-processing knobs, so they are
        removed from the configuration used as the *identity* (cache lookup and
        persistence) while the live model is still built from the full
        parameters. Toggling them therefore never forces a re-index.

        Parameters
        ----------
        component_name : str
            Registered component name (e.g. ``"DenseEmbeddingRetriever"``).
        params : dict[str, Any]
            Raw frontend-style configuration parameters.

        Returns
        -------
        RetrieverSetupResult
            Tuple of the database record id and the fully-initialised model.
        """
        params = normalize_payload(params)
        model_class = self._registry[component_name]["class"]
        return model_class.setup_with(self, params)

    # ── Public: family setup paths (reached through setup_with) ──────

    def setup_composite(
        self, model_class: type[CompositeRetriever], params: dict[str, Any]
    ) -> RetrieverSetupResult:
        """Set up a composite retriever (Sequential/Parallel) with children.

        The composite is validated before any child is set up, so an invalid
        configuration never persists child bridge rows. Validation runs once:
        the validated object is what the factory assembles the composite from.

        Always builds fresh — composites are NOT cached since they are
        lightweight to reconstruct (children are individually cached).

        Args:
            model_class: The composite retriever class.
            params: Configuration parameters including ``children``.

        Returns:
            A result with the bridge DB record id and initialized model.

        Raises:
            RAGRetrieverMissingParameterError: If ``children`` is missing.
            RAGRetrieverEmptyChildrenError: If ``children`` is empty.
            pydantic.ValidationError: If *params* do not satisfy the schema.
            TypeError: If the composite's persistence is not an instance of its
                ``PERSISTENCE_TYPE``.
        """
        children_configs = composite_child_configs(params)
        if not children_configs:
            raise RAGRetrieverEmptyChildrenError(
                "Composite retriever must have at least one child"
            )
        factory = self._new_factory()
        validated = factory.validate_composite(model_class, params)
        persistence = self._build_composite_persistence_for(model_class, params)
        if persistence is not None and not isinstance(
            persistence, model_class.PERSISTENCE_TYPE
        ):
            raise TypeError(
                f"{model_class.__name__} expects "
                f"{model_class.PERSISTENCE_TYPE.__name__} or None, got "
                f"{type(persistence).__name__}"
            )
        children = [self._setup_child(c) for c in children_configs]
        model = factory.assemble_composite(
            model_class,
            validated,
            [c.model for c in children],
            llm_resolver=self._resolve_retrieval_llm,
            persistence=persistence,
        ).model

        bridge = self._composite_bridge(
            model_class.__name__, [c.db_record_id for c in children]
        )
        model.set_id(bridge.id)
        return RetrieverSetupResult(db_record_id=bridge.id, model=model)

    def setup_unit(
        self, model_class: type[UnitRetriever], params: dict[str, Any]
    ) -> RetrieverSetupResult:
        """Set up a unit retriever: reuse its cached fit or build and persist it.

        Args:
            model_class: The unit retriever class.
            params: Raw configuration parameters.

        Returns:
            A result with the bridge DB record id and initialized model.
        """
        identity_params = persistence_signature(model_class, params, self._registry)
        loaded = self._load_unit_from_db(
            model_class, model_class.__name__, identity_params, params
        )
        if loaded is not None:
            return RetrieverSetupResult(db_record_id=loaded.get_id(), model=loaded)

        persistence = self._build_persistence_for(model_class, params)
        model = self.build_model(model_class.__name__, params, persistence)

        self.initialize_model(model)

        bridge_id = self.persist_model(model, model_class.__name__, identity_params)
        return RetrieverSetupResult(db_record_id=bridge_id, model=model)

    # ── Private: Composite ─────────────────────────────────────────────

    def _build_composite_persistence_for(
        self, model_class: type[CompositeRetriever], params: dict[str, Any]
    ) -> CompositePersistence | None:
        """Build the persistence a composite retriever needs, if any.

        No composite persists state of its own yet, so this returns ``None``.
        A composite that does must be handled here, the counterpart of
        :meth:`_build_persistence_for` for unit retrievers. Its result is
        checked against ``model_class.PERSISTENCE_TYPE`` by the caller.

        Args:
            model_class: Composite retriever class.
            params: Configuration parameters, children included.

        Returns:
            A :class:`CompositePersistence`, or ``None`` when the composite
            persists nothing.
        """
        return None

    def _composite_bridge(
        self, class_name: str, child_bridge_ids: list[int]
    ) -> RAGRetriever:
        """Return the composite bridge over these children, creating it if absent.

        The bridge is matched by class, pipeline and the ordered child bridge
        ids, and :meth:`RetrieverDBService.save_composite` returns the existing
        root when there is one. Creating a new root on every setup would make an
        unchanged index look rebuilt, so the existing root is reused.

        Args:
            class_name: The composite class name.
            child_bridge_ids: Ordered bridge ids of the composite's children.

        Returns:
            The existing or newly saved composite bridge record.

        Raises:
            SQLAlchemyError: If the lookup or the save fails.
        """
        try:
            return self._db_service.save_composite(
                class_name,
                self._pipeline_id,
                child_bridge_ids,
                commit=True,
            )
        except SQLAlchemyError:
            log.exception("Failed to save composite retriever.")
            raise

    def _setup_child(self, child_config: dict[str, Any]) -> RetrieverSetupResult:
        if "component" not in child_config or "params" not in child_config:
            raise RAGRetrieverMissingParameterError(
                f"Missing 'component' or 'params' in child config: {child_config}"
            )
        return self.setup(
            component_name=child_config["component"],
            params=child_config["params"],
        )

    def _resolve_retrieval_llm(
        self, component_name: str, params: dict[str, Any]
    ) -> RetrievalLLMServiceResult:
        """Resolve a nested ``llm_model`` reference through the DB-backed service.

        The lookup-or-create still runs for every reference, so the stored record
        is found or created exactly as before. Identical configurations (same
        ``db_record_id``) within this service share one lazy proxy, so sibling
        retrievers that nest the same helper LLM load its backend once. Sharing
        is safe because :class:`LazyLLM` reloads itself after ``close()``.

        Parameters
        ----------
        component_name : str
            Registered LLM component name.
        params : dict[str, Any]
            LLM constructor parameters.

        Returns
        -------
        RetrievalLLMServiceResult
            The lookup-or-create result exposing ``db_record_id`` and a lazy
            proxy for ``model``. The real backend is constructed on first use
            and released when the retriever's stage ends.
        """
        service = RetrievalLLMService(self._db, self._registry)
        lookup = service.get_or_create_lazy(component_name, params)
        shared = self._retrieval_llms.get(lookup.db_record_id)
        if shared is None:
            self._retrieval_llms[lookup.db_record_id] = lookup
            return lookup
        return shared

    # ── Private: Unit ──────────────────────────────────────────────────

    def _load_unit_from_db(
        self,
        model_class: type[UnitRetriever],
        class_name: str,
        identity_params: dict[str, Any],
        model_params: dict[str, Any],
    ) -> BaseRetriever | None:
        """Load a unit retriever (dense or sparse) from the DB cache.

        The loader is chosen by the class's ``PERSISTENCE_TYPE``.

        Args:
            model_class: Retriever model class.
            class_name: Component class name string.
            identity_params: Deterministically sorted parameters without the
                retrieve-then-expand options; this is the cache key.
            model_params: Full configuration, used to build the live model so it
                keeps its expansion options.

        Returns:
            Initialized retriever model, or ``None`` if not cached.

        Raises:
            RAGRetrieverError: If the class's persistence type has no loader.
        """
        loaders: dict[type, _UnitLoader] = {
            DensePersistence: self._load_dense,
            SparsePersistence: self._load_sparse,
        }
        load = _handler_for(model_class, loaders)
        return load(class_name, identity_params, model_params)

    def _load_dense(
        self,
        class_name: str,
        identity_params: dict[str, Any],
        model_params: dict[str, Any],
    ) -> BaseRetriever | None:
        """Load a dense retriever from the DB cache by its natural key.

        Args:
            class_name: Component class name string.
            identity_params: Deterministically sorted parameters without the
                retrieve-then-expand options; this is the cache key.
            model_params: Full configuration used to build the live model.

        Returns:
            Fully initialized DenseEmbeddingRetriever, or ``None`` if not cached.

        Raises:
            SQLAlchemyError: On database lookup failure.
        """
        try:
            record = self._db_service.find_dense(
                class_name, identity_params, self._chunk_set_id
            )
        except SQLAlchemyError:
            log.exception("Database error during dense retriever lookup.")
            raise
        if record is None:
            return None
        persistence = self._build_dense_persistence(
            record.embedding_model_id, model_params
        )
        result = self._new_factory().create(
            class_name, dict(model_params), persistence=persistence
        )
        model = result.model
        model.init_model()
        bridge = self._db_service.find_bridge_for_sub_table(record, class_name)
        if bridge is not None:
            model.set_id(bridge.id)
        return model

    def _load_sparse(
        self,
        class_name: str,
        identity_params: dict[str, Any],
        model_params: dict[str, Any],
    ) -> BaseRetriever | None:
        """Load a sparse retriever from the DB cache by its natural key.

        Args:
            class_name: Component class name string.
            identity_params: Deterministically sorted parameters without the
                retrieve-then-expand options; this is the cache key.
            model_params: Full configuration used to build the live model.

        Returns:
            Fully initialized SparseRetriever, or ``None`` if not cached.

        Raises:
            SQLAlchemyError: On database lookup failure.
        """
        try:
            record = self._db_service.find_sparse(
                class_name, identity_params, self._chunk_set_id
            )
        except SQLAlchemyError:
            log.exception("Database error during sparse retriever lookup.")
            raise
        if record is None:
            return None
        persistence = SparsePersistence(model_dir=record.storage_folder)
        result = self._new_factory().create(
            class_name, dict(model_params), persistence=persistence
        )
        model = result.model
        model.init_model()
        bridge = self._db_service.find_bridge_for_sub_table(record, class_name)
        if bridge is not None:
            model.set_id(bridge.id)
        return model

    def _build_persistence_for(
        self, model_class: type[UnitRetriever], params: dict[str, Any]
    ) -> DensePersistence | SparsePersistence:
        """Build the appropriate persistence object for a retriever type.

        The builder is chosen by the class's ``PERSISTENCE_TYPE``.

        Args:
            model_class: Retriever model class.
            params: Configuration parameters.

        Returns:
            A DensePersistence or SparsePersistence instance.

        Raises:
            RAGRetrieverError: If the retriever's persistence type is unsupported.
        """
        builders: dict[type, _UnitPersistenceBuilder] = {
            DensePersistence: lambda _, model_params: self._build_dense_persistence_for(
                model_params
            ),
            SparsePersistence: self._build_sparse_persistence_for,
        }
        build = _handler_for(model_class, builders)
        return build(model_class, params)

    def _build_dense_persistence_for(self, params: dict[str, Any]) -> DensePersistence:
        """Build a DensePersistence from the embedding model component ref.

        Reads ``params["embedding_model"]`` which at Phase 1 always has the
        schema-component format ``{"component": "<class>", "params": {...}}``,
        set by ``DenseEmbeddingRetriever.__init__``.

        When the embedding model key is absent, an empty persistence is
        returned and the caller must handle embedding computation in Phase 2.

        Args:
            params: Configuration parameters containing ``embedding_model``
                in component-ref format.

        Returns:
            A DensePersistence with matrix directories and embedding model id,
            or an empty one when no embedding model reference is present.
        """
        emb_ref = params.get("embedding_model")
        if not isinstance(emb_ref, dict):
            return DensePersistence(matrix_dirs={}, embedding_model_id=0)

        class_name = emb_ref.get("component")
        parameters = emb_ref.get("params")
        if not class_name or not isinstance(parameters, dict):
            return DensePersistence(matrix_dirs={}, embedding_model_id=0)

        # Query-time/speed knobs (e.g. batch_size) must not key the embedding
        # row, or changing them would re-embed every document.
        identity_parameters = reference_signature(emb_ref, self._registry)[PARAMS_KEY]
        try:
            emb_record = self._db_service.find_or_create_embedding_model(
                class_name,
                identity_parameters,
                commit=False,
            )
        except SQLAlchemyError:
            log.exception("Failed to find or create embedding model record.")
            raise
        return self._build_dense_persistence(emb_record.id, params)

    def _build_sparse_persistence_for(
        self, model_class: type[BaseRetriever], params: dict[str, Any]
    ) -> SparsePersistence:
        """Build a SparsePersistence object with a content-addressed folder.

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
            model_class: Retriever model class.
            params: Configuration parameters.

        Returns:
            A SparsePersistence instance pointing to the computed folder.
        """
        artifact_params = persistence_signature(model_class, params, self._registry)
        identity = hash_function(
            json.dumps(
                {
                    "class_name": model_class.__name__,
                    "params": dict(sorted(artifact_params.items())),
                    "corpus": build_corpus_content_hash(self._chunks),
                    "chunking": self._chunking_key,
                },
                sort_keys=True,
            )
        )[:16]
        storage_folder = os.path.join(
            self._env_RAG_path,
            SPARSE_RETRIEVERS_DIRNAME,
            f"sparse_retriever_id-{identity}",
        )
        return SparsePersistence(model_dir=storage_folder)

    def _build_dense_persistence(
        self, embedding_model_id: int, params: dict[str, Any]
    ) -> DensePersistence:
        """Build a DensePersistence with matrix directories for every document.

        Each folder is addressed by the document's own content, so the same
        document and embedding model reuse one ``embeddings.npy`` across
        sessions and ``compute_missing_embeddings`` skips re-embedding it.

        A session indexed before the folders were addressed by content keeps
        its matrices under ``doc_id-{doc}__chunk_set_id-{set}__…``. While the
        content folder holds no matrix yet, that folder is used instead, so the
        first answer after an upgrade does not embed the documents again.

        Args:
            embedding_model_id: FK to the embedding model record.
            params: The retriever's configuration, whose ``vector_database``
                reference decides where the vector index is saved.

        Returns:
            A DensePersistence instance with per-document matrix dirs and the
            folder of the vector index, when the vector database keeps one.
        """
        matrix_dirs: dict[int, str] = {}
        for doc_id, document_chunks in self._chunks.items():
            content_key = hash_function(
                json.dumps(
                    {
                        "corpus": build_corpus_content_hash({doc_id: document_chunks}),
                        "chunking": self._chunking_key,
                    },
                    sort_keys=True,
                )
            )[:16]
            folder = EmbeddingStorageService.build_matrix_dir_name(
                doc_id,
                content_key,
                embedding_model_id,
            )
            matrix_dirs[doc_id] = self._existing_matrix_dir(
                os.path.join(self._env_RAG_path, EMBEDDINGS_DIRNAME, folder),
                doc_id,
                embedding_model_id,
            )
        return DensePersistence(
            matrix_dirs=matrix_dirs,
            embedding_model_id=embedding_model_id,
            vector_index_dir=self._vector_index_dir(embedding_model_id, params),
        )

    def _vector_index_dir(
        self, embedding_model_id: int, params: dict[str, Any]
    ) -> str | None:
        """Return the folder that holds a dense retriever's saved vector index.

        The index belongs to one retriever over one chunk set, so the folder is
        named after the chunk set, the embedding model and the vector database's
        persistence signature (its query-time knobs are left out, so tuning them
        reuses the index). It is not shared between sessions: the rows of an
        index are addressed by the chunk set's ordinals, and the folder goes with
        the dense retriever row that records it.

        Args:
            embedding_model_id: FK to the embedding model record.
            params: The retriever's configuration.

        Returns:
            The absolute folder path, or ``None`` when the vector database does
            not persist its index.

        Raises:
            KeyError: If ``params`` has no ``vector_database`` reference.
            RAGComponentNotFoundError: If the vector database is not registered.
        """
        reference = params[VECTOR_DATABASE_FIELD]
        database_class = self._registry[reference[COMPONENT_KEY]]["class"]
        if not database_class.PERSISTS_INDEX:
            return None
        identity = hash_function(
            json.dumps(
                {
                    "chunk_set_id": self._chunk_set_id,
                    "corpus": build_corpus_content_hash(self._chunks),
                    "chunking": self._chunking_key,
                    "embedding_model_id": embedding_model_id,
                    "vector_database": reference_signature(reference, self._registry),
                },
                sort_keys=True,
            )
        )[:16]
        return os.path.join(
            self._env_RAG_path,
            VECTOR_INDEXES_DIRNAME,
            f"{VECTOR_INDEX_DIR_PREFIX}{identity}",
        )

    def _existing_matrix_dir(
        self, content_dir: str, doc_id: int, embedding_model_id: int
    ) -> str:
        """Return the folder that already holds this document's matrix.

        The content folder wins whenever it has a matrix. Otherwise a matrix
        written for this very chunk set before the folders were addressed by
        content is reused: the chunk set fixes the chunks, and they were
        embedded in the same order (document position ascending), so its rows
        line up. Without either, the content folder is where the matrix goes.

        Args:
            content_dir: The content-addressed folder of the matrix.
            doc_id: Owning document id.
            embedding_model_id: FK to the embedding model record.

        Returns:
            The folder to read the matrix from, or to write it into.
        """
        if os.path.isfile(os.path.join(content_dir, "embeddings.npy")):
            return content_dir
        legacy_dir = os.path.join(
            self._env_RAG_path,
            EMBEDDINGS_DIRNAME,
            f"doc_id-{doc_id}__chunk_set_id-{self._chunk_set_id}__"
            f"embedding_model_id-{embedding_model_id}",
        )
        if os.path.isfile(os.path.join(legacy_dir, "embeddings.npy")):
            return legacy_dir
        return content_dir

    # ── Private: Persistence ───────────────────────────────────────────

    def _save_unit(self, model: BaseRetriever, sorted_params: dict[str, Any]) -> int:
        """Persist a unit retriever (dense or sparse) and return its bridge id.

        Args:
            model: The initialized retriever model.
            sorted_params: Deterministically sorted parameters.

        Returns:
            The bridge record primary key.

        Raises:
            ValueError: If the retriever type is unsupported.
        """
        if isinstance(model, DenseEmbeddingRetriever):
            return self._save_dense(model, sorted_params)
        if isinstance(model, SparseRetriever):
            return self._save_sparse(model, sorted_params)
        raise ValueError(f"Unsupported retriever: {type(model).__name__}")

    def _save_dense(
        self, model: DenseEmbeddingRetriever, sorted_params: dict[str, Any]
    ) -> int:
        """Persist a dense retriever: embedding matrices, bridge, and detail record.

        All DB operations share a single transaction; the caller's session
        is committed once at the end.

        Args:
            model: The initialized DenseEmbeddingRetriever.
            sorted_params: Deterministically sorted parameters.

        Returns:
            The bridge record primary key.

        Raises:
            SQLAlchemyError: On any DB persistence failure.
            IOError: If an embedding matrix file cannot be read.
            OSError: If an embedding matrix file cannot be read.
            ValueError: If an embedding matrix file contains invalid data.
        """
        try:
            for doc_id, mdir in model.persistence.matrix_dirs.items():
                path = os.path.join(mdir, "embeddings.npy")
                if not os.path.exists(path):
                    continue
                try:
                    exists = self._db_service.find_embedding_matrix(
                        doc_id,
                        self._chunk_set_id,
                        model.persistence.embedding_model_id,
                    )
                except SQLAlchemyError:
                    log.exception("Database error during embedding matrix lookup.")
                    raise
                if exists:
                    continue
                try:
                    shape = list(np.load(path).shape)
                except (IOError, OSError, ValueError) as exc:
                    log.error("Failed to load %s to record its shape: %s", path, exc)
                    raise

                self._db_service.save_embedding_matrix(
                    doc_id,
                    self._chunk_set_id,
                    model.persistence.embedding_model_id,
                    mdir,
                    shape,
                    commit=False,
                )

            bridge = self._db_service.create_bridge(
                model.__class__.__name__,
                self._pipeline_id,
                commit=False,
            )
            self._db_service.save_dense(
                model.__class__.__name__,
                sorted_params,
                bridge.id,
                self._chunk_set_id,
                model.persistence.embedding_model_id,
                vector_index_folder=model.persistence.vector_index_dir,
                commit=False,
            )

            self._db.commit()
        except Exception:
            self._db.rollback()
            log.exception("Failed to persist dense retriever.")
            # No row records the index folder, so nothing would ever remove it.
            if model.persistence.vector_index_dir is not None:
                EmbeddingStorageService.delete_storage(
                    model.persistence.vector_index_dir
                )
            raise

        return bridge.id

    def _save_sparse(
        self, model: SparseRetriever, sorted_params: dict[str, Any]
    ) -> int:
        """Persist a sparse retriever: filesystem save, bridge, and detail record.

        All DB operations share a single transaction; the caller's session
        is committed once at the end.

        Args:
            model: The initialized SparseRetriever.
            sorted_params: Deterministically sorted parameters.

        Returns:
            The bridge record primary key.

        Raises:
            SQLAlchemyError: On any DB persistence failure.
            IOError: If the model cannot be saved to disk.
        """
        model_dir = model.persistence.model_dir
        if model.needs_save() or not model_dir or not os.path.isdir(model_dir):
            model.save()

        try:
            bridge = self._db_service.create_bridge(
                model.__class__.__name__,
                self._pipeline_id,
                commit=False,
            )
            self._db_service.save_sparse(
                model.__class__.__name__,
                sorted_params,
                model.persistence.model_dir,
                bridge.id,
                self._chunk_set_id,
                commit=False,
            )
            self._db.commit()
        except Exception:
            self._db.rollback()
            log.exception("Failed to persist sparse retriever.")
            raise

        return bridge.id
