import logging
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, ClassVar, Dict, List, Tuple

from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.documents import Chunk
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.persistence import CompositePersistence

if TYPE_CHECKING:
    from DashAI.back.models.RAG.documents import SourceDocument
    from DashAI.back.models.RAG.retrievers.retriever_factory import (
        RetrieverFactory,
        RetrieverFactoryResult,
    )
    from DashAI.back.services.RAG.retriever_setup_service import (
        RetrieverSetupResult,
        RetrieverSetupService,
    )

log = logging.getLogger(__name__)


class CompositeRetriever(BaseRetriever, ABC):
    """
    Composite: abstract base for retrievers that contain child retrievers.

    Implements the Composite role in the Composite design pattern (GoF).
    """

    REQUIRED_EXTRA_KWARGS: list = []
    CATEGORY: MultilingualString = MultilingualString(
        en="Composite retrievers",
        es="Recuperadores compuestos",
        pt="Recuperadores compostos",
        de="Zusammengesetzte Retriever",
        zh="组合检索器",
    )

    PERSISTENCE_TYPE: ClassVar[type[CompositePersistence]] = CompositePersistence

    @classmethod
    def build_with(
        cls,
        factory: "RetrieverFactory",
        params: Dict[str, Any],
        persistence: CompositePersistence | None,
    ) -> "RetrieverFactoryResult":
        """Build this composite by recursively creating its children.

        Args:
            factory: The factory that owns the construction paths.
            params: Raw configuration parameters, children included.
            persistence: The composite's own :class:`CompositePersistence`, or
                ``None`` when it persists nothing.

        Returns:
            The factory result wrapping the new composite.
        """
        return factory.create_composite(cls, params, persistence)

    @classmethod
    def setup_with(
        cls,
        service: "RetrieverSetupService",
        params: Dict[str, Any],
    ) -> "RetrieverSetupResult":
        """Set this composite up by setting up its children first.

        Args:
            service: The setup service that owns the setup paths.
            params: Raw configuration parameters, children included.

        Returns:
            The setup result wrapping the composite and its bridge record.
        """
        return service.setup_composite(cls, params)

    def inject_infra(
        self,
        env_RAG_path: str,  # noqa: N803
        chunks: Dict[int, Dict[int, Chunk]],
        persistence: CompositePersistence | None,
        documents: "Dict[int, SourceDocument] | None" = None,
    ) -> None:
        """Inject runtime infrastructure with type-checked persistence.

        Args:
            env_RAG_path: Root directory path for RAG data.
            chunks: Nested dictionary mapping document IDs to chunk IDs
                to :class:`Chunk` instances.
            persistence: The composite's own persistence, or ``None`` for a
                composite that persists nothing (all of them, for now).
            documents: Optional document mapping forwarded to the base.

        Raises:
            TypeError: If *persistence* is neither ``None`` nor an instance of
                the class's :attr:`PERSISTENCE_TYPE`.
        """
        expected = type(self).PERSISTENCE_TYPE
        if persistence is not None and not isinstance(persistence, expected):
            raise TypeError(
                f"Expected {expected.__name__} or None, "
                f"got {type(persistence).__name__}"
            )
        super().inject_infra(env_RAG_path, chunks, persistence, documents)

    def __init__(self, **kwargs):
        """Initialize the composite retriever with its children.

        Pops the ``children`` key from *kwargs* and validates that it is
        a list of :class:`BaseRetriever` instances.

        Args:
            **kwargs: Must contain a ``children`` key mapping to a list
                of :class:`BaseRetriever` instances.

        Raises:
            TypeError: If ``children`` is not a list or contains
                non-retriever elements.
        """
        children_data = kwargs.pop("children")
        if not isinstance(children_data, list):
            raise TypeError(
                f"'children' must be a list, got {type(children_data).__name__}"
            )
        if children_data and not all(
            isinstance(c, BaseRetriever) for c in children_data
        ):
            raise TypeError(
                "All elements in 'children' must be BaseRetriever instances"
            )
        self._children: List[BaseRetriever] = children_data
        super().__init__(**kwargs)

    def add(self, child: BaseRetriever) -> None:
        """Add a child retriever.

        Args:
            child: The :class:`BaseRetriever` instance to add.
        """
        self._children.append(child)

    def remove(self, child: BaseRetriever) -> None:
        """Remove a child retriever.

        Args:
            child: The :class:`BaseRetriever` instance to remove.
        """
        self._children.remove(child)

    def get_children(self) -> List[BaseRetriever]:
        """Return a copy of the children list.

        Returns:
            A new list containing all child :class:`BaseRetriever`
            instances.
        """
        return list(self._children)

    def close(self) -> None:
        """Release every child's resources and this composite's own.

        Each child is closed in order when it exposes a ``close`` hook. A
        child's close failure is logged as a warning and isolated: the
        remaining children and the base ``close`` still run, so one broken
        child cannot leave the others holding resources.

        Returns
        -------
        None
            Nothing.
        """
        for child in self._children:
            close = getattr(child, "close", None)
            if not callable(close):
                continue
            try:
                close()
            except Exception:
                log.warning(
                    "Error closing %s child retriever %s.",
                    type(self).__name__,
                    type(child).__name__,
                    exc_info=True,
                )
        super().close()

    @abstractmethod
    def retrieve(self, query, **kwargs) -> Tuple[List[Chunk], Dict[str, Any]]:
        """Retrieve chunks by delegating to child retrievers.

        Args:
            query: The search query string.
            **kwargs: Additional retrieval parameters.

        Returns:
            A ``(chunks, trace)`` tuple. ``trace`` is a trace node whose
            ``children`` list holds the child retrievers' own trace nodes (in
            execution order).
        """
        raise NotImplementedError

    def score_chunks(self, chunk_ids: List[int], query: str) -> list:
        """Score chunks against a query.

        .. note::
           The base ``CompositeRetriever`` does not implement chunk scoring —
           each concrete composite subclass that supports scoring must
           override this method.  The ``SequentialRetriever``, for instance,
           delegates ``score_chunks`` to its leaf children.

        Args:
            chunk_ids: List of chunk IDs to score.
            query: The search query string.

        Returns:
            A list of ``(chunk_id, distance)`` tuples.

        Raises:
            NotImplementedError: Always — subclasses must override.
        """
        raise NotImplementedError(
            f"{type(self).__name__} does not implement score_chunks. "
            "Concrete composite retrievers that support re-ranking "
            "must override this method."
        )
