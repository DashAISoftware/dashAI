from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, ClassVar, Dict, List

from DashAI.back.models.RAG.documents import Chunk, SourceDocument
from DashAI.back.models.RAG.exceptions import RAGRetrieverError
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.persistence import (
    DensePersistence,
    SparsePersistence,
)

if TYPE_CHECKING:
    from DashAI.back.dependencies.database.models import (
        RAGDenseRetriever,
        RAGSparseRetriever,
    )
    from DashAI.back.models.RAG.retrievers.retriever_factory import (
        RetrieverFactory,
        RetrieverFactoryResult,
    )
    from DashAI.back.services.RAG.retriever_db_service import RetrieverDBService
    from DashAI.back.services.RAG.retriever_setup_service import (
        RetrieverSetupResult,
        RetrieverSetupService,
    )


class UnitRetriever(BaseRetriever, ABC):
    """Leaf: abstract base for unit retrievers.

    A unit retriever cannot contain children — it is the leaf node in the
    Composite design pattern.  Concrete subclasses must be either sparse
    or dense retrievers.

    Each family owns its persistence behaviour: how its fitted state is looked
    up, rebuilt and written. The setup and index-status services call these
    classmethods and keep no per-family branches. Every family declares all of
    them; a family that omits one cannot be instantiated.

    Attributes:
        PERSISTENCE_TYPE: The persistence class the retriever needs. Each
            concrete family declares it; there is no default.
    """

    PERSISTENCE_TYPE: ClassVar[type[DensePersistence] | type[SparsePersistence]]

    @classmethod
    def build_with(
        cls,
        factory: "RetrieverFactory",
        params: Dict[str, Any],
        persistence: DensePersistence | SparsePersistence | None,
    ) -> "RetrieverFactoryResult":
        """Build this unit retriever with schema validation and infra injection.

        Args:
            factory: The factory that owns the construction paths.
            params: Raw configuration parameters.
            persistence: Instance of :attr:`PERSISTENCE_TYPE`.

        Returns:
            The factory result wrapping the new unit retriever.
        """
        return factory.create_unit(cls, params, persistence)

    @classmethod
    def setup_with(
        cls,
        service: "RetrieverSetupService",
        params: Dict[str, Any],
    ) -> "RetrieverSetupResult":
        """Set this unit retriever up through the cache-or-fit unit path.

        Args:
            service: The setup service that owns the setup paths.
            params: Raw configuration parameters.

        Returns:
            The setup result wrapping the persisted, initialized retriever.
        """
        return service.setup_unit(cls, params)

    # ── Persistence families (required of every unit family) ─────────

    @classmethod
    @abstractmethod
    def find_cached(
        cls,
        db: "RetrieverDBService",
        identity_params: Dict[str, Any],
        chunk_set_id: int,
    ) -> "RAGDenseRetriever | RAGSparseRetriever | None":
        """Return this family's stored row for a configuration, if there is one.

        Args:
            db: The retriever database service.
            identity_params: The persistence signature of the configuration.
            chunk_set_id: The chunk set the retriever was fitted on.

        Returns:
            The matching row, or ``None`` when the configuration is not fitted.
        """

    @classmethod
    @abstractmethod
    def load_cached(
        cls,
        service: "RetrieverSetupService",
        identity_params: Dict[str, Any],
        model_params: Dict[str, Any],
    ) -> "RetrieverSetupResult | None":
        """Rebuild and initialize this family's fitted retriever from its row.

        Args:
            service: The setup service that owns the infrastructure.
            identity_params: The persistence signature of the configuration.
            model_params: Full configuration, used to build the live model.

        Returns:
            The initialized retriever with its bridge id, or ``None`` if the
            configuration is not fitted yet.
        """

    @classmethod
    @abstractmethod
    def build_persistence(
        cls,
        service: "RetrieverSetupService",
        params: Dict[str, Any],
    ) -> DensePersistence | SparsePersistence:
        """Return the persistence a freshly built retriever of this family uses.

        Args:
            service: The setup service that owns the infrastructure.
            params: Raw configuration parameters.

        Returns:
            A persistence of :attr:`PERSISTENCE_TYPE`, addressed by the content
            of the configuration and its corpus.
        """

    @classmethod
    @abstractmethod
    def prepare_save(
        cls,
        service: "RetrieverSetupService",
        model: "UnitRetriever",
    ) -> None:
        """Write what this family needs on disk or in the database before its row.

        Runs inside the setup transaction, so a failure rolls it back.

        Args:
            service: The setup service that owns the infrastructure.
            model: The initialized retriever being saved.
        """

    @classmethod
    @abstractmethod
    def save_rows(
        cls,
        service: "RetrieverSetupService",
        model: "UnitRetriever",
        sorted_params: Dict[str, Any],
        bridge_id: int,
    ) -> None:
        """Write this family's detail row, linked to its bridge record.

        Args:
            service: The setup service that owns the infrastructure.
            model: The initialized retriever being saved.
            sorted_params: Deterministically sorted parameters, the cache key.
            bridge_id: Primary key of the bridge record of *model*.
        """

    @classmethod
    @abstractmethod
    def discard_unsaved(
        cls,
        service: "RetrieverSetupService",
        model: "UnitRetriever",
    ) -> None:
        """Remove what :meth:`prepare_save` or the build left behind on failure.

        Args:
            service: The setup service that owns the infrastructure.
            model: The retriever whose persistence failed.
        """

    def __init__(self, **kwargs):
        """Initialize the unit retriever.

        Args:
            **kwargs: Keyword arguments forwarded to the parent
                :class:`BaseRetriever`.
        """
        super().__init__(**kwargs)

    def inject_infra(
        self,
        env_RAG_path: str,  # noqa: N803
        chunks: Dict[int, Dict[int, Chunk]],
        persistence: Any,
        documents: Dict[int, SourceDocument] | None = None,
    ) -> None:
        """Inject runtime infrastructure with type-checked persistence.

        Args:
            env_RAG_path: Root directory path for RAG data.
            chunks: Nested dictionary mapping document IDs to chunk IDs
                to :class:`Chunk` instances.
            persistence: A :class:`SparsePersistence` or
                :class:`DensePersistence` instance.
            documents: Optional document mapping forwarded to the base.

        Raises:
            TypeError: If *persistence* is not a supported persistence type.
        """
        if not isinstance(persistence, (SparsePersistence, DensePersistence)):
            raise TypeError(
                f"Expected SparsePersistence or DensePersistence, "
                f"got {type(persistence).__name__}"
            )
        super().inject_infra(env_RAG_path, chunks, persistence, documents)

    def _check_infra(self) -> None:
        """Raise if infrastructure has not been injected.

        Raises:
            RAGRetrieverError: If ``inject_infra()`` has not been called yet.
        """
        if self._persistence is None:
            raise RAGRetrieverError(
                f"{self.__class__.__name__}: infrastructure not injected. "
                "Call inject_infra() before retrieve()."
            )

    def add(self, child: BaseRetriever) -> None:
        """Add a child retriever (not supported for unit retrievers).

        Args:
            child: The child retriever to add.

        Raises:
            TypeError: Always — unit retrievers cannot contain children.
        """
        raise TypeError(
            f"{self.__class__.__name__} is a unit retriever and"
            " cannot contain children."
        )

    def remove(self, child: BaseRetriever) -> None:
        """Remove a child retriever (not supported for unit retrievers).

        Args:
            child: The child retriever to remove.

        Raises:
            TypeError: Always — unit retrievers cannot contain children.
        """
        raise TypeError(
            f"{self.__class__.__name__} is a unit retriever and"
            " cannot contain children."
        )

    def get_children(self) -> List[BaseRetriever]:
        """Return the (empty) list of child retrievers.

        Returns:
            An empty list — unit retrievers have no children.
        """
        return []
