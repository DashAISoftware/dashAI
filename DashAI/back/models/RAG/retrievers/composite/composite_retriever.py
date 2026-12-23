from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, ClassVar, Dict, List

from DashAI.back.core.schema_fields.component_field import is_component_ref
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.component_references import (
    resolve_subclass,
)
from DashAI.back.models.RAG.documents import Chunk, SourceDocument
from DashAI.back.models.RAG.exceptions import (
    RAGReferenceValidationError,
    RAGRetrieverCompositeValidationError,
    RAGRetrieverError,
)
from DashAI.back.models.RAG.RAG_constants import (
    CHILDREN_KEY,
    COMPONENT_KEY,
    PARAMS_KEY,
)
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.persistence import CompositePersistence
from DashAI.back.models.RAG.retrievers.retrieval_result import (
    TRACE_CHILDREN,
    RetrievalResult,
    TraceExtension,
    TraceNode,
)

if TYPE_CHECKING:
    from DashAI.back.dependencies.registry.component_registry import (
        ComponentRegistry,
    )
    from DashAI.back.models.RAG.retrievers.retriever_factory import (
        RetrieverFactory,
        RetrieverFactoryResult,
    )
    from DashAI.back.services.RAG.retriever_setup_service import (
        RetrieverSetupResult,
        RetrieverSetupService,
    )


def composite_child_configs(params: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the raw ``children`` configuration of a composite.

    Children are required: a missing key or a non-list value is an error, never
    an empty default.

    Parameters
    ----------
    params : dict[str, Any]
        Raw composite configuration.

    Returns
    -------
    list[dict[str, Any]]
        The child ``{component, params}`` references, in declaration order.

    Raises
    ------
    RAGReferenceValidationError
        If ``children`` is absent or is not a list.
    """
    if CHILDREN_KEY not in params:
        raise RAGReferenceValidationError(
            f"A composite retriever requires '{CHILDREN_KEY}'."
        )
    children = params[CHILDREN_KEY]
    if not isinstance(children, list):
        raise RAGReferenceValidationError(
            f"'{CHILDREN_KEY}' must be a list of component references, got "
            f"{type(children).__name__}."
        )
    return children


class CompositeRetriever(BaseRetriever, ABC):
    """
    Composite: abstract base for retrievers that contain child retrievers.

    Implements the Composite role in the Composite design pattern (GoF).
    """

    CATEGORY: MultilingualString = MultilingualString(
        en="Composite retrievers",
        es="Recuperadores compuestos",
        pt="Recuperadores compostos",
        de="Zusammengesetzte Retriever",
        zh="组合检索器",
    )

    PERSISTENCE_TYPE: ClassVar[type[CompositePersistence]] = CompositePersistence

    #: Parent class every child of this composite must derive from. Declared by
    #: each concrete composite (there is no default, so a composite that forgets
    #: it fails loudly); a composite whose positions differ overrides
    #: :meth:`child_parent` instead. The schema's ``component_field(parent=...)``
    #: carries the same class name for the frontend and must match it.
    CHILD_PARENT: ClassVar[type[BaseRetriever]]

    def __init_subclass__(cls, **kwargs):
        """Require a concrete composite to declare the parent of its children.

        A class whose ``retrieve`` is still abstract is an intermediate base and
        is not checked. A concrete one must declare :attr:`CHILD_PARENT`, or
        override :meth:`child_parent` when its positions differ.

        Raises:
            TypeError: If the class that defines ``retrieve`` declares neither
                ``CHILD_PARENT`` nor ``child_parent`` in its own body.
        """
        super().__init_subclass__(**kwargs)
        if getattr(cls.retrieve, "__isabstractmethod__", False):
            return
        defining = next(klass for klass in cls.__mro__ if "retrieve" in klass.__dict__)
        if "CHILD_PARENT" not in defining.__dict__ and (
            "child_parent" not in defining.__dict__
        ):
            raise TypeError(
                f"{defining.__name__} defines retrieve but declares neither the "
                "attribute CHILD_PARENT nor a child_parent override in its own body: "
                "declare CHILD_PARENT as the class each child must derive from."
            )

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
        for index, child in enumerate(children_data):
            type(self).check_child_class(index, type(child))
        self._children: List[BaseRetriever] = children_data
        super().__init__(**kwargs)

    def add(self, child: BaseRetriever) -> None:
        """Add a child retriever, checking it against its position's parent.

        Args:
            child: The :class:`BaseRetriever` instance to add.

        Raises:
            RAGReferenceValidationError: If the child is not of the parent the
                next position requires.
        """
        type(self).check_child_class(len(self._children), type(child))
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

    def init_model(self) -> None:
        """Initialise nothing: a composite owns no state of its own.

        Each child is initialised by its own setup. The composite states this
        explicitly, so the base class's refusal never applies to it by accident.
        """

    def save(self, filename: str = "") -> None:
        """Persist nothing: a composite owns no state of its own.

        Its children persist themselves; the composite's bridge row is written
        by the setup service. The base class's refusal does not apply.

        Args:
            filename: Ignored; a composite has no file of its own.
        """

    def load(self, filename: str = "") -> None:
        """Restore nothing: a composite owns no state of its own.

        Args:
            filename: Ignored; a composite has no file of its own.
        """

    def close(self) -> None:
        """Release every child's resources and this composite's own.

        The children are closed through :meth:`BaseRetriever._close_resources`,
        so one broken child cannot leave the others holding resources.

        Returns
        -------
        None
            Nothing.
        """
        self._close_resources(self._children)
        super().close()

    def collect_documents(self) -> Dict[int, SourceDocument]:
        """Return this composite's documents merged with its children's.

        Entries owned by this composite win over a child's entry with the same
        document id.

        Returns
        -------
        Dict[int, SourceDocument]
            The merged document mapping keyed by document id.
        """
        collected = super().collect_documents()
        for child in self._children:
            for document_id, document in child.collect_documents().items():
                collected.setdefault(document_id, document)
        return collected

    def collect_corpus(self) -> Dict[int, Dict[int, Chunk]]:
        """Return this composite's chunk corpus merged with its children's.

        Chunks owned by this composite win over a child's chunk with the same
        document and chunk id.

        Returns
        -------
        Dict[int, Dict[int, Chunk]]
            The merged corpus keyed by document id and chunk id.
        """
        corpus = super().collect_corpus()
        for child in self._children:
            for document_id, document_chunks in child.collect_corpus().items():
                merged = corpus.setdefault(document_id, {})
                for chunk_id, chunk in document_chunks.items():
                    merged.setdefault(chunk_id, chunk)
        return corpus

    def _result(
        self,
        chunks: List[Chunk],
        child_nodes: List[TraceNode],
        extension: TraceExtension | None = None,
    ) -> RetrievalResult:
        """Finalize this composite's chunks and build its result.

        Every composite ends ``retrieve`` through this method: the chunks are
        finalized once by :meth:`BaseRetriever._finalize_retrieval`, then the
        trace node lists them with the children's nodes under ``children``.

        Parameters
        ----------
        chunks : List[Chunk]
            The composite's output before finalization. Never mutated.
        child_nodes : List[TraceNode]
            The trace nodes of the children consulted, in execution order.
        extension : TraceExtension | None
            Technique-specific trace keys (e.g. ``rounds``) added after
            ``children``.

        Returns
        -------
        RetrievalResult
            The finalized chunks and this composite's trace node.
        """
        results = self._finalize_retrieval(chunks)
        node = self.build_trace_node(
            results, {TRACE_CHILDREN: child_nodes, **(extension or {})}
        )
        return RetrievalResult(results, node)

    @abstractmethod
    def retrieve(self, query: str, top_k: int | None = None) -> RetrievalResult:
        """Retrieve chunks by delegating to child retrievers.

        Args:
            query: The search query string.
            top_k: Optional override for the number of chunks to return. A
                composite whose size is fixed by its own budget accepts it as a
                hint and does not apply it.

        Returns:
            A :class:`RetrievalResult` whose trace node has a ``children`` list
            holding the child retrievers' own trace nodes (in execution order).
        """
        raise NotImplementedError

    @classmethod
    def child_parent(cls, index: int) -> type[BaseRetriever]:
        """Return the parent class the child at *index* must derive from.

        Args:
            index: Zero-based position of the child in ``children``.

        Returns:
            The class the child must derive from.
        """
        return cls.CHILD_PARENT

    @classmethod
    def check_child_class(cls, index: int, child_class: type) -> None:
        """Require the class at *index* to derive from the parent that position needs.

        This is the single place the child-parent rule is enforced. The
        constructor and :meth:`add` check every instance with it, and
        :meth:`validate_children` checks a configuration with it before anything
        is built.

        Args:
            index: Zero-based position of the child.
            child_class: The class of the child at that position.

        Raises:
            RAGReferenceValidationError: If the class does not derive from the
                parent the position requires.
        """
        expected = cls.child_parent(index)
        if not issubclass(child_class, expected):
            raise RAGReferenceValidationError(
                f"{cls.__name__} child {index} must be a {expected.__name__}, "
                f"got {child_class.__name__}."
            )

    @classmethod
    def validate_children(
        cls, params: Dict[str, Any], registry: "ComponentRegistry"
    ) -> List[Dict[str, Any]]:
        """Check that every direct child of a configuration has the right parent.

        Only the direct children are checked here;
        :meth:`BaseRetriever.validate_tree` descends into them. The factory calls
        this before building anything, so a bad configuration fails before any
        child is constructed; the constructor then checks the built instances.
        The children are read strictly: a configuration without ``params``,
        without a ``children`` list, or with a child that is not a component
        reference is rejected.

        Args:
            params: Raw configuration of this composite, children included.
            registry: The application component registry.

        Returns:
            The child ``{component, params}`` references, in order.

        Raises:
            RAGReferenceValidationError: If the configuration is malformed, a
                child is unregistered, or a child is not of the parent its
                position requires.
        """
        if not isinstance(params, dict):
            raise RAGReferenceValidationError(
                f"{cls.__name__} requires a 'params' dict, got {type(params).__name__}."
            )
        children = composite_child_configs(params)
        for index, child in enumerate(children):
            if not is_component_ref(child):
                raise RAGReferenceValidationError(
                    f"{cls.__name__} child {index} must be a component reference "
                    f"with '{COMPONENT_KEY}' and '{PARAMS_KEY}', got {child!r}."
                )
            child_class = resolve_subclass(
                registry,
                child[COMPONENT_KEY],
                BaseRetriever,
                f"{cls.__name__} child {index}",
            )
            cls.check_child_class(index, child_class)
        return children

    def retrieve_child(
        self, child: BaseRetriever, query: str, top_k: int | None
    ) -> RetrievalResult:
        """Retrieve from *child*, refusing a size request it cannot apply.

        This is the refusal rule for composites that forward a size: Parallel and
        Sequential declare ``HONORS_TOP_K`` False, reject an override themselves,
        and route child calls here. A request is forwarded only to a child whose
        ``HONORS_TOP_K`` is True; any other child raises
        :class:`RAGRetrieverError`, so a size is never dropped silently. The
        agentic loops do not refuse: they treat their size as a hint, use
        :meth:`BaseRetriever.effective_size`, and record both values in the trace.

        Args:
            child: The child to retrieve from.
            query: The search query string.
            top_k: The size request, or ``None`` for the child's own size.

        Returns:
            The child's :class:`RetrievalResult`.

        Raises:
            RAGRetrieverError: If *top_k* is set and *child* does not honor it, or
                if *child* does not return a :class:`RetrievalResult`.
        """
        if top_k is None:
            result = child.retrieve(query)
        else:
            if not child.HONORS_TOP_K:
                raise RAGRetrieverError(
                    f"{type(child).__name__} cannot honor a top_k override, so "
                    f"{type(self).__name__} cannot forward a size request to it."
                )
            result = child.retrieve(query, top_k=top_k)
        if not isinstance(result, RetrievalResult):
            raise RAGRetrieverError(
                f"{type(child).__name__}.retrieve() must return a RetrievalResult, "
                f"got {type(result).__name__}."
            )
        return result

    def _single_child(self) -> BaseRetriever:
        """Return the single child of a composite that takes exactly one.

        Returns:
            The configured child retriever.

        Raises:
            RAGRetrieverCompositeValidationError: If the child list does not hold
                exactly one child.
        """
        if len(self._children) != 1:
            raise RAGRetrieverCompositeValidationError(
                f"{type(self).__name__} requires exactly one child retriever, "
                f"got {len(self._children)}."
            )
        return self._children[0]
