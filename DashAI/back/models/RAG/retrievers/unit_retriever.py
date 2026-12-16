from abc import ABC
from typing import TYPE_CHECKING, Any, ClassVar, Dict, List

from DashAI.back.models.RAG.documents import Chunk, SourceDocument
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.persistence import (
    DensePersistence,
    SparsePersistence,
)

if TYPE_CHECKING:
    from DashAI.back.models.RAG.retrievers.retriever_factory import (
        RetrieverFactory,
        RetrieverFactoryResult,
    )
    from DashAI.back.services.RAG.retriever_setup_service import (
        RetrieverSetupResult,
        RetrieverSetupService,
    )


class UnitRetriever(BaseRetriever, ABC):
    """Leaf: abstract base for unit retrievers.

    A unit retriever cannot contain children — it is the leaf node in the
    Composite design pattern.  Concrete subclasses must be either sparse
    or dense retrievers.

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
            RuntimeError: If ``inject_infra()`` has not been called yet.
        """
        if self._persistence is None:
            raise RuntimeError(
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
