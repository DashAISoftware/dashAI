"""Read-only view of whether a RAG session's documents are already indexed.

Indexing normally runs as ``RAGIndexJob``, started when documents change or a
configuration change invalidates the index. Everything it builds is
content-addressed, so "is this indexed?" is answered by looking for the rows
that job would otherwise create — which also covers the fallback case where the
chat job did the indexing itself.

Whether a run is currently *in flight* is the one thing the database cannot
answer, so that comes from the job queue via ``index_job_service``.

This service only reads. It never chunks, embeds or writes, so it is safe to
call on every page load.
"""

import logging
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from DashAI.back.core.schema_fields.utils import normalize_payload
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.database.models import (
    DataDocument,
    GenerativeSession,
    GenerativeSessionParameterHistory,
    RAGChunkSet,
    RAGChunkSetDocument,
)
from DashAI.back.dependencies.job_queues.base_job_queue import BaseJobQueue
from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.models.RAG.exceptions import (
    RAGComponentNotFoundError,
    RAGPipelineConfigError,
    RAGRetrieverError,
)
from DashAI.back.models.RAG.RAG_constants import (
    CHILDREN_KEY,
    COMPONENT_KEY,
    PARAMS_KEY,
    RAG_PARAM_CHUNKING_MODEL,
    RAG_PARAM_DOCUMENTS,
    RAG_PARAM_RETRIEVER_MODEL,
)
from DashAI.back.models.RAG.retrievers.composite.composite_retriever import (
    CompositeRetriever,
)
from DashAI.back.models.RAG.retrievers.persistence import (
    CompositePersistence,
    DensePersistence,
    SparsePersistence,
)
from DashAI.back.models.RAG.retrievers.persistence_signature import (
    persistence_signature,
)
from DashAI.back.models.RAG.retrievers.ref_utils import (
    component_is_subclass_of,
    resolve_component_class,
)
from DashAI.back.services.RAG.chunking_service import ChunkingService
from DashAI.back.services.RAG.config_equality import configs_equal
from DashAI.back.services.RAG.index_job_service import get_index_job, get_live_index_job
from DashAI.back.services.RAG.retriever_db_service import RetrieverDBService

log = logging.getLogger(__name__)

#: The session holds no documents, so there is nothing to index yet.
STATUS_NO_DOCUMENTS = "no_documents"
#: Session has never been indexed under any configuration.
STATUS_NOT_INDEXED = "not_indexed"
#: A previous configuration was indexed, the current one is not.
STATUS_STALE = "stale"
#: An indexing job is running right now.
STATUS_INDEXING = "indexing"
#: Everything the pipeline needs is already on disk and in the database.
STATUS_INDEXED = "indexed"

_MESSAGES = {
    STATUS_NO_DOCUMENTS: MultilingualString(
        en="Add a document to this session to start asking questions.",
        es="Agrega un documento a esta sesión para empezar a hacer preguntas.",
        pt="Adicione um documento a esta sessão para começar a fazer perguntas.",
        de="Fügen Sie dieser Sitzung ein Dokument hinzu, um Fragen zu stellen.",
        zh="向此会话添加文档后即可开始提问。",
    ),
    STATUS_NOT_INDEXED: MultilingualString(
        en="These documents are not indexed yet.",
        es="Estos documentos aún no están indexados.",
        pt="Estes documentos ainda não estão indexados.",
        de="Diese Dokumente sind noch nicht indexiert.",
        zh="这些文档尚未建立索引。",
    ),
    STATUS_STALE: MultilingualString(
        en="The configuration changed, so the documents need to be indexed again.",
        es=("La configuración cambió, así que los documentos se deben reindexar."),
        pt=("A configuração mudou, então os documentos precisam ser reindexados."),
        de=(
            "Die Konfiguration hat sich geändert, daher müssen die Dokumente "
            "neu indexiert werden."
        ),
        zh="配置已更改，文档需要重新建立索引。",
    ),
    STATUS_INDEXING: MultilingualString(
        en="Indexing the documents…",
        es="Indexando los documentos…",
        pt="Indexando os documentos…",
        de="Die Dokumente werden indexiert…",
        zh="正在为文档建立索引…",
    ),
    STATUS_INDEXED: MultilingualString(
        en="The documents are indexed and ready to answer questions.",
        es="Los documentos están indexados y listos para responder preguntas.",
        pt="Os documentos estão indexados e prontos para responder perguntas.",
        de="Die Dokumente sind indexiert und bereit für Fragen.",
        zh="文档已建立索引，可以开始提问。",
    ),
}


class IndexStatusService:
    """Reports the indexing state of a RAG session without mutating anything."""

    def __init__(
        self,
        db: Session,
        registry: ComponentRegistry,
        job_queue: Optional[BaseJobQueue] = None,
    ):
        """Initialise the service.

        Parameters
        ----------
        db : Session
            SQLAlchemy session used for the read-only lookups.
        registry : ComponentRegistry
            Registry used to tell dense retrievers from sparse ones.
        job_queue : Optional[BaseJobQueue]
            Queue consulted for a running indexing job. Optional so callers
            that only care about what is persisted can omit it; without it the
            service simply never reports ``indexing``.
        """
        self._db = db
        self._registry = registry
        self._job_queue = job_queue
        # Reused so the signature matches the one the pipeline computes; a
        # second implementation would drift and misreport a stale index.
        self._chunking = ChunkingService(db, registry)
        self._retrievers = RetrieverDBService(db)

    # ── Public API ────────────────────────────────────────────────────

    def get_status(self, session_id: int) -> Dict[str, Any]:
        """Return the indexing status of a RAG session.

        Parameters
        ----------
        session_id : int
            The generative session to inspect.

        Returns
        -------
        dict
            ``{status, reindexing, chunk_set_id, total_chunks, retriever_ready,
            documents, message, needs_reindex}``. ``reindexing`` is True only
            while a run is redoing an index the session already had. ``message`` is a
            :class:`MultilingualString` the caller is expected to localize;
            ``needs_reindex`` is True after legacy documents were converted
            or a session was imported with its documents, and until the
            session is indexed again.

        Raises
        ------
        ValueError
            If the session does not exist.
        """
        session = self._db.get(GenerativeSession, session_id)
        if session is None:
            raise ValueError(f"Generative session {session_id} does not exist.")

        parameters = dict(session.parameters or {})
        # Read from the parameters rather than the session's documents
        # relationship: _was_indexed_before compares against historized
        # parameters, and both sides have to come from the same source.
        document_ids: list[int] = []
        for doc_id in parameters.get(RAG_PARAM_DOCUMENTS) or []:
            if doc_id:
                document_ids.append(doc_id)

        chunk_set = self._find_chunk_set(session_id, document_ids, parameters)
        counts = self._chunk_counts(chunk_set.id, document_ids) if chunk_set else {}
        documents = self._describe_documents(document_ids, counts)
        total_chunks = sum(counts.values())

        retriever_ready = bool(chunk_set) and self._retriever_ready(
            parameters.get(RAG_PARAM_RETRIEVER_MODEL), chunk_set.id
        )
        all_chunked = bool(document_ids) and all(doc["indexed"] for doc in documents)
        # Resolved even when the job is already over: a failed run has to stay
        # visible after a reload, and the queue row holds the error message.
        job = get_index_job(session, self._job_queue)
        is_indexing = get_live_index_job(session, self._job_queue) is not None
        status = self._resolve_status(
            session_id=session_id,
            parameters=parameters,
            all_chunked=all_chunked,
            retriever_ready=retriever_ready,
            has_documents=bool(document_ids),
            is_indexing=is_indexing,
        )
        # A run is a re-index when the session already holds an index: either
        # the current configuration is fully in place and the run redoes it, or
        # an earlier configuration left chunks behind.
        reindexing = is_indexing and (
            (all_chunked and retriever_ready)
            or self._was_indexed_before(session_id, parameters)
        )

        return {
            "status": status,
            "reindexing": reindexing,
            "chunk_set_id": chunk_set.id if chunk_set else None,
            "total_chunks": total_chunks,
            "retriever_ready": retriever_ready,
            "documents": documents,
            "message": _MESSAGES[status],
            "needs_reindex": bool(session.needs_reindex),
            "job_id": session.index_job_id if job else None,
            "job": {
                "status": job["status"],
                "progress": job["progress"],
                "progress_message": job["progress_message"],
                "error": job["error"],
            }
            if job
            else None,
        }

    # ── Private helpers ───────────────────────────────────────────────

    def _resolve_status(
        self,
        session_id: int,
        parameters: Dict[str, Any],
        all_chunked: bool,
        retriever_ready: bool,
        has_documents: bool,
        is_indexing: bool = False,
    ) -> str:
        """Classify the session into one of the five indexing states."""
        if not has_documents:
            # Reporting "not indexed" here would promise an indexing run that
            # cannot happen, and hide the one thing the user has to do.
            return STATUS_NO_DOCUMENTS
        if is_indexing:
            # Beats "indexed" on purpose: a re-index of a stale configuration
            # finds the old rows still in place, and reporting it as done would
            # invite a question the pipeline cannot yet answer.
            return STATUS_INDEXING
        if all_chunked and retriever_ready:
            return STATUS_INDEXED
        if self._was_indexed_before(session_id, parameters):
            return STATUS_STALE
        return STATUS_NOT_INDEXED

    def _pipeline_config(self, parameters: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Build the chunk-set config for a parameters payload, if complete."""
        chunking = parameters.get(RAG_PARAM_CHUNKING_MODEL)
        if not isinstance(chunking, dict) or not chunking.get("component"):
            return None
        params = chunking.get(PARAMS_KEY, {})
        if not isinstance(params, dict):
            raise RAGPipelineConfigError(
                "Stored 'params' of the chunking model is not a dict, got "
                f"{type(params).__name__}."
            )
        return {
            RAG_PARAM_CHUNKING_MODEL: {
                "component": chunking["component"],
                "params": params,
            }
        }

    def _find_chunk_set(
        self,
        session_id: int,
        document_ids: List[int],
        parameters: Dict[str, Any],
    ) -> Optional[RAGChunkSet]:
        """Return the session's chunk set for a configuration, without creating it.

        Parameters
        ----------
        session_id : int
            The session owning the chunk set.
        document_ids : list of int
            ``data_document`` ids of the configuration.
        parameters : dict
            Session parameters holding the chunking configuration.

        Returns
        -------
        RAGChunkSet or None
            The matching chunk set, if it was ever built.
        """
        config = self._pipeline_config(parameters)
        if not document_ids or config is None:
            return None
        signature = self._chunking.build_chunk_set_signature(
            session_id, document_ids, config
        )
        return (
            self._db.query(RAGChunkSet)
            .filter_by(signature=signature, session_id=session_id)
            .first()
        )

    def _was_indexed_before(
        self, session_id: int, current_parameters: Dict[str, Any]
    ) -> bool:
        """Whether an earlier configuration of this session left chunks behind.

        Distinguishes "changed the settings on a working session" from "brand
        new session", which is the difference the user needs to see: only the
        former warrants a re-indexing warning.
        """
        current = self._pipeline_config(current_parameters)
        history = (
            self._db.query(GenerativeSessionParameterHistory)
            .filter_by(session_id=session_id)
            .order_by(GenerativeSessionParameterHistory.modified_at.desc())
            .all()
        )
        for entry in history:
            parameters = dict(entry.parameters or {})
            config = self._pipeline_config(parameters)
            if config is None or configs_equal(config, current):
                continue
            document_ids: List[int] = []
            for doc_id in parameters.get(RAG_PARAM_DOCUMENTS) or []:
                if doc_id:
                    document_ids.append(doc_id)
            chunk_set = self._find_chunk_set(session_id, document_ids, parameters)
            if chunk_set and self._chunk_counts(chunk_set.id, document_ids):
                return True
        return False

    def _chunk_counts(
        self, chunk_set_id: int, document_ids: List[int]
    ) -> Dict[int, int]:
        """Return ``{document_id: chunk_count}`` for a chunk set."""
        if not document_ids:
            return {}
        rows = (
            self._db.query(
                RAGChunkSetDocument.document_id, RAGChunkSetDocument.n_chunks
            )
            .filter(
                RAGChunkSetDocument.chunk_set_id == chunk_set_id,
                RAGChunkSetDocument.document_id.in_(document_ids),
                RAGChunkSetDocument.n_chunks > 0,
            )
            .all()
        )
        return dict(rows)

    def _describe_documents(
        self, document_ids: List[int], counts: Dict[int, int]
    ) -> List[Dict[str, Any]]:
        """Build the per document rows the UI renders next to each document.

        Parameters
        ----------
        document_ids : list of int
            ``data_document`` ids of the session.
        counts : dict of int to int
            Chunks per document in the current chunk set.

        Returns
        -------
        list of dict
            ``{document_id, name, file_name, chunks, indexed}`` per document.
        """
        documents = []
        for document_id in document_ids:
            record = self._db.get(DataDocument, document_id)
            chunks = counts.get(document_id, 0)
            documents.append(
                {
                    "document_id": document_id,
                    "name": record.name if record else None,
                    "file_name": record.file_name if record else None,
                    "chunks": chunks,
                    "indexed": chunks > 0,
                }
            )
        return documents

    def _retriever_ready(
        self, retriever: Optional[Dict[str, Any]], chunk_set_id: int
    ) -> bool:
        """Whether every unit retriever in a config is already fitted.

        Composite retrievers are never cached by the pipeline — only their
        children are — so a composite is ready exactly when all of its leaves
        are. A composite without children has no leaves to check, so it is not
        ready.

        Parameters
        ----------
        retriever : Optional[Dict[str, Any]]
            A stored ``{component, params}`` retriever reference, possibly
            wrapped in the frontend's ``properties`` form.
        chunk_set_id : int
            The chunk set the retriever was fitted on.

        Returns
        -------
        bool
            ``True`` when the retriever and all of its children are fitted.

        Raises
        ------
        RAGComponentNotFoundError
            If a referenced component is not registered.
        """
        if not isinstance(retriever, dict):
            return False
        # A stored session may still hold the frontend's ``properties`` wrapper;
        # reading the canonical form keeps the lookup key the same as setup's.
        canonical = normalize_payload(retriever)
        component = canonical.get(COMPONENT_KEY)
        if not isinstance(component, str) or not component:
            return False
        params = canonical.get(PARAMS_KEY)
        if not isinstance(params, dict):
            return False
        if component_is_subclass_of(self._registry, component, CompositeRetriever):
            return self._composite_children_ready(
                params.get(CHILDREN_KEY), chunk_set_id
            )
        return self._unit_ready(component, params, chunk_set_id)

    def _composite_children_ready(self, children: Any, chunk_set_id: int) -> bool:
        """Whether a composite's child list is non-empty and every child is fitted.

        Parameters
        ----------
        children : Any
            The ``children`` parameter of a composite. Anything other than a
            non-empty list is not ready.
        chunk_set_id : int
            The chunk set the children were fitted on.

        Returns
        -------
        bool
            ``True`` when every child is a fitted retriever.
        """
        if not isinstance(children, list) or not children:
            return False
        return all(self._retriever_ready(child, chunk_set_id) for child in children)

    def _unit_ready(
        self, component: str, params: Dict[str, Any], chunk_set_id: int
    ) -> bool:
        """Whether a unit retriever has a fitted row matching its signature.

        The lookup uses the retriever's persistence signature, so query-time
        knobs (``top_k``, the distance metric, retrieve-then-expand) never report
        a stale index.

        Parameters
        ----------
        component : str
            Registered name of the retriever.
        params : Dict[str, Any]
            The retriever's configuration parameters.
        chunk_set_id : int
            The chunk set the retriever was fitted on.

        Returns
        -------
        bool
            ``False`` when its configuration is unresolvable, or no matching
            dense or sparse row exists.

        Raises
        ------
        RAGComponentNotFoundError
            If the component is not registered.
        """
        model_class = resolve_component_class(self._registry, component)
        persistence_type = model_class.PERSISTENCE_TYPE
        # A composite persists nothing of its own: its children are checked one
        # by one, so the composite itself is never a blocker.
        if persistence_type is CompositePersistence:
            return True
        finders = {
            DensePersistence: self._retrievers.find_dense,
            SparsePersistence: self._retrievers.find_sparse,
        }
        try:
            find = finders[persistence_type]
        except KeyError as err:
            raise RAGRetrieverError(
                f"Unsupported persistence type {persistence_type.__name__} for "
                f"{component}."
            ) from err
        try:
            signature = persistence_signature(model_class, params, self._registry)
        except (RAGComponentNotFoundError, ValueError):
            # An unresolvable nested component means nothing fitted can match it.
            log.warning("Retriever %s has an unresolvable configuration.", component)
            return False
        try:
            return find(component, signature, chunk_set_id) is not None
        except Exception:  # pragma: no cover - defensive, status must not 500
            log.exception("Retriever lookup failed for %s", component)
            return False
