"""Service that orchestrates the complete retriever lifecycle.

Handles lookup-or-create, factory invocation, DB persistence, and embedding
matrix storage for both unit retrievers (dense/sparse) and composite retrievers
(with recursive children).

The lifecycle is divided into three explicit phases:
    Phase 1 — Construction: build the model in memory (no I/O, no DB).
    Phase 2 — Initialization: heavy I/O (embeddings, similarity matrices).
    Phase 3 — Persistence: save to DB (bridge records, sub-table rows).

The service holds no per-family behaviour. Each unit family declares how its
fitted state is found, rebuilt and written (see :class:`UnitRetriever`), and
the service runs those steps inside its own transaction and retry logic.
"""

import logging
import os
from dataclasses import dataclass
from typing import Any

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from DashAI.back.core.schema_fields.utils import normalize_payload
from DashAI.back.dependencies.database.models import (
    RAGDenseRetriever,
    RAGRetriever,
    RAGSparseRetriever,
)
from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.models.RAG.component_references import resolve_component_class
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
from DashAI.back.models.RAG.retrievers.persistence import (
    DensePersistence,
    SparsePersistence,
)
from DashAI.back.models.RAG.retrievers.persistence_signature import (
    persistence_signature,
)
from DashAI.back.models.RAG.retrievers.retriever_factory import (
    RetrieverFactory,
    composite_child_configs,
)
from DashAI.back.models.RAG.retrievers.unit_retriever import UnitRetriever
from DashAI.back.services.RAG.embedding_storage_service import EmbeddingStorageService
from DashAI.back.services.RAG.retrieval_llm_service import (
    RetrievalLLMService,
    RetrievalLLMServiceResult,
)
from DashAI.back.services.RAG.retriever_db_service import RetrieverDBService

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class RetrieverSetupResult:
    """Outcome of setting a retriever up.

    Attributes:
        db_record_id: Primary key of the retriever's bridge record.
        model: The initialized retriever, carrying that id.
    """

    db_record_id: int
    model: BaseRetriever


class RetrieverSetupService:
    """Orchestrates the complete retriever lifecycle.

    Combines the pure :class:`RetrieverFactory` with database persistence
    and embedding storage so that higher-level pipeline code only needs to
    call a single ``setup()`` method per retriever configuration.

    The lifecycle is divided into three explicit phases:
        1. Construction — build the model in memory (no I/O, no DB).
           **Note:** Phase 1 includes one exception — an idempotent
           ``find_or_create_embedding_model`` call to resolve the embedding
           model id used in the dense persistence.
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

        Internally creates :attr:`_db_service` (:class:`RetrieverDBService`).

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
        self._retrieval_llms: dict[int, RetrievalLLMServiceResult] = {}

    # ── Infrastructure, shared with the family classes ─────────────────

    @property
    def registry(self) -> ComponentRegistry:
        """The application component registry."""
        return self._registry

    @property
    def db_service(self) -> RetrieverDBService:
        """The database service that reads and writes retriever rows."""
        return self._db_service

    @property
    def chunks(self) -> dict[int, dict[int, Chunk]]:
        """The chunks of the corpus, keyed by document id and chunk key."""
        return self._chunks

    @property
    def chunk_set_id(self) -> int:
        """FK of the chunk set; it keys this session's rows."""
        return self._chunk_set_id

    @property
    def chunking_key(self) -> str:
        """Session-independent hash of the chunking configuration."""
        return self._chunking_key

    def new_factory(self) -> RetrieverFactory:
        """Return a factory bound to this service's registry and infrastructure."""
        return RetrieverFactory(
            self._registry, self._env_RAG_path, self._chunks, self._documents
        )

    def artifact_folder(self, dirname: str, name: str) -> str:
        """Return the absolute path of a folder under the RAG storage root.

        Args:
            dirname: A sub-folder name from :mod:`storage_layout`.
            name: The folder name inside that sub-folder.

        Returns:
            The joined absolute path.
        """
        return os.path.join(self._env_RAG_path, dirname, name)

    def delete_storage(self, folder: str) -> None:
        """Delete a storage folder if it exists.

        Args:
            folder: Absolute path of the folder to remove.
        """
        EmbeddingStorageService.delete_storage(folder)

    # ── Public API ─────────────────────────────────────────────────────

    def build_model(
        self,
        component_name: str,
        params: dict[str, Any],
        persistence: DensePersistence | SparsePersistence | None = None,
    ) -> BaseRetriever:
        """Phase 1: Build model in memory. No I/O, no DB."""
        result = self.new_factory().create(component_name, params, persistence)
        return result.model

    def initialize_model(self, model: BaseRetriever) -> None:
        """Phase 2: Initialize model (load embeddings, similarity matrices)."""
        model.init_model()

    def persist_model(self, model: UnitRetriever, sorted_params: dict[str, Any]) -> int:
        """Phase 3: Persist a unit retriever to the DB and return its bridge id."""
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
        model_class = resolve_component_class(self._registry, component_name)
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
        """
        children_configs = composite_child_configs(params)
        if not children_configs:
            raise RAGRetrieverEmptyChildrenError(
                "Composite retriever must have at least one child"
            )
        factory = self.new_factory()
        validated = factory.validate_composite(model_class, params)
        children = [self._setup_child(c) for c in children_configs]
        model = factory.assemble_composite(
            model_class,
            validated,
            [c.model for c in children],
            llm_resolver=self._resolve_retrieval_llm,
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
        cached = model_class.load_cached(self, identity_params, params)
        if cached is not None:
            return cached

        model: UnitRetriever | None = None
        try:
            # The savepoint scopes this setup's flushes: a failure rolls back only
            # the rows this setup wrote, and the caller's pending work stays pending.
            with self._db.begin_nested():
                persistence = model_class.build_persistence(self, params)
                model = self.build_model(model_class.__name__, params, persistence)
                self.initialize_model(model)
        except Exception:
            # The savepoint drops any embedding-model row; a model that was built
            # may have written matrices, which are removed here.
            if model is not None:
                self._discard_after_failure(model_class, model)
            raise

        bridge_id = self.persist_model(model, identity_params)
        return RetrieverSetupResult(db_record_id=bridge_id, model=model)

    def restore_unit(
        self,
        model_class: type[UnitRetriever],
        record: RAGDenseRetriever | RAGSparseRetriever,
        persistence: DensePersistence | SparsePersistence,
        model_params: dict[str, Any],
    ) -> RetrieverSetupResult:
        """Rebuild a cached unit retriever from its stored row and initialize it.

        Called by each family's :meth:`UnitRetriever.load_cached`, which knows how
        its row maps to a persistence. The live model is built from the full
        configuration, so it keeps its expansion options.

        Args:
            model_class: The unit retriever class.
            record: The stored dense or sparse row of the configuration.
            persistence: The persistence the row points at.
            model_params: Full configuration used to build the live model.

        Returns:
            The initialized retriever with the bridge id of its row.

        Raises:
            RAGRetrieverError: If the stored row has no bridge record.
        """
        class_name = model_class.__name__
        bridge = self._db_service.find_bridge_for_sub_table(record, class_name)
        if bridge is None:
            raise RAGRetrieverError(
                f"The stored {class_name} has no bridge record; its index is corrupt."
            )
        model = (
            self.new_factory()
            .create(class_name, dict(model_params), persistence=persistence)
            .model
        )
        model.init_model()
        model.set_id(bridge.id)
        return RetrieverSetupResult(db_record_id=bridge.id, model=model)

    # ── Private: Composite ─────────────────────────────────────────────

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
        """Set up one child of a composite from its ``{component, params}`` reference.

        Args:
            child_config: The child reference, as stored in the composite's
                ``children`` list.

        Returns:
            The setup result of the child.

        Raises:
            RAGRetrieverMissingParameterError: If the reference has no
                ``component`` or no ``params``.
        """
        if COMPONENT_KEY not in child_config or PARAMS_KEY not in child_config:
            raise RAGRetrieverMissingParameterError(
                f"Missing '{COMPONENT_KEY}' or '{PARAMS_KEY}' in child config: "
                f"{child_config}"
            )
        return self.setup(
            component_name=child_config[COMPONENT_KEY],
            params=child_config[PARAMS_KEY],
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

    # ── Private: Unit persistence ──────────────────────────────────────

    def _save_unit(self, model: UnitRetriever, sorted_params: dict[str, Any]) -> int:
        """Persist a unit retriever in one transaction and return its bridge id.

        The family prepares what it writes on disk or in the DB, writes its
        detail row and cleans up after a failure. This method owns the bridge
        row, the savepoint that scopes those writes and the commit, so every
        family shares the same transaction.

        Args:
            model: The initialized retriever model.
            sorted_params: Deterministically sorted parameters.

        Returns:
            The bridge record primary key.

        Raises:
            Exception: Whatever the family or the database raised, after the
                transaction was rolled back and the family cleaned up.
        """
        model_class = type(model)
        try:
            with self._db.begin_nested():
                model_class.prepare_save(self, model)
                bridge = self._db_service.create_bridge(
                    model_class.__name__,
                    self._pipeline_id,
                    commit=False,
                )
                model_class.save_rows(self, model, sorted_params, bridge.id)
        except Exception:
            log.exception("Failed to persist %s.", model_class.__name__)
            self._discard_after_failure(model_class, model)
            raise

        try:
            self._db.commit()
        except Exception:
            self._db.rollback()
            log.exception("Failed to commit %s.", model_class.__name__)
            self._discard_after_failure(model_class, model)
            raise

        return bridge.id

    def _discard_after_failure(
        self, model_class: type[UnitRetriever], model: UnitRetriever
    ) -> None:
        """Remove what a failed unit build or save left behind.

        A cleanup failure is logged with its context and does not replace the
        exception the caller is about to re-raise, so the original error is never
        masked and the cleanup failure is never hidden either.

        Args:
            model_class: The unit retriever class of *model*.
            model: The retriever whose setup failed.
        """
        try:
            model_class.discard_unsaved(self, model)
        except Exception:
            log.exception(
                "Could not clean up the artifacts of a failed %s.",
                model_class.__name__,
            )
