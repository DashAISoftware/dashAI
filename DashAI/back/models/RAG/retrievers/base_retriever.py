import copy
import logging
import os
import re
from abc import ABC, abstractmethod
from bisect import bisect_left
from enum import Enum
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    ClassVar,
    Dict,
    Final,
    Iterable,
    List,
    NotRequired,
    Protocol,
    Tuple,
    TypedDict,
    runtime_checkable,
)

from DashAI.back.config_object import ConfigObject
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.documents import Chunk, SourceDocument
from DashAI.back.models.RAG.exceptions import (
    RAGReferenceValidationError,
    RAGRetrieverError,
    RAGWorkflowError,
)
from DashAI.back.models.RAG.RAG_constants import COMPONENT_KEY, PARAMS_KEY
from DashAI.back.models.RAG.retrievers.ref_utils import (
    ParamsRecurse,
    is_component_ref,
    map_params,
    resolve_subclass,
)
from DashAI.back.models.RAG.retrievers.retrieval_expansion import (
    DEFAULT_ENABLE_RETRIEVE_THEN_EXPAND,
    DEFAULT_EXPAND_WINDOW,
    ENABLE_FIELD,
    EXPANDED_CHUNK_SEPARATOR,
    WINDOW_FIELD,
)
from DashAI.back.models.RAG.retrievers.trace_utils import chunk_ref

if TYPE_CHECKING:
    from DashAI.back.dependencies.registry.component_registry import (
        ComponentRegistry,
    )
    from DashAI.back.models.RAG.retrievers.persistence import RetrieverPersistence
    from DashAI.back.models.RAG.retrievers.retriever_factory import (
        RetrieverFactory,
        RetrieverFactoryResult,
    )
    from DashAI.back.services.RAG.retriever_setup_service import (
        RetrieverSetupResult,
        RetrieverSetupService,
    )

log = logging.getLogger(__name__)

#: Sentinel returned when a parameter path cannot be resolved.
_UNRESOLVED: Final = object()

#: Maximum number of nested composite levels summarized before stopping.
_MAX_SCHEMA_SUMMARY_DEPTH: Final = 32

#: Schema summary field names.
SCHEMA_CLASS = "class"
SCHEMA_PARAMS = "params"
SCHEMA_CHILDREN = "children"

#: Trace node keys populated from the retriever itself; extras may never shadow
#: them.
TRACE_NAME = "name"
TRACE_CHUNKS = "chunks"
TRACE_DESCRIPTION = "description"
TRACE_REPRESENTATION = "representation"
TRACE_SCHEMA_SUMMARY = "schema_summary"
_CANONICAL_TRACE_KEYS: Final = (
    TRACE_NAME,
    TRACE_CHUNKS,
    TRACE_DESCRIPTION,
    TRACE_REPRESENTATION,
    TRACE_SCHEMA_SUMMARY,
)

#: Text rendered when a representation placeholder cannot be resolved.
_MISSING_VALUE: Final = MultilingualString(
    en="not set",
    es="sin definir",
    pt="não definido",
    de="nicht gesetzt",
    zh="未设置",
)

#: ``{name}`` placeholder of a representation template.
_PLACEHOLDER_RE: Final = re.compile(r"\{([^{}]+)\}")


@runtime_checkable
class Closeable(Protocol):
    """A resource that releases itself through a ``close()`` hook."""

    def close(self) -> None:
        """Release the resource."""
        ...


#: Recursive, JSON-serializable summary of a configured retriever.
SchemaSummary = TypedDict(
    "SchemaSummary",
    {
        SCHEMA_CLASS: str,
        SCHEMA_PARAMS: Dict[str, Any],
        SCHEMA_CHILDREN: NotRequired[List["SchemaSummary"]],
    },
)


def _json_safe_leaf(value: Any, recurse: ParamsRecurse) -> Any:
    """Make a scalar leaf JSON-serializable; tuples are walked as lists."""
    if isinstance(value, Enum):
        return recurse(value.value)
    if isinstance(value, tuple):
        return recurse(list(value))
    return value


def _json_safe(value: Any) -> Any:
    """Return a JSON-serializable copy of ``value``.

    Enums are replaced by their ``.value``; lists, tuples and dicts are walked
    recursively by :func:`map_params`; every other value (primitives included)
    is returned as-is.

    Parameters
    ----------
    value : Any
        Value to make JSON-serializable.

    Returns
    -------
    Any
        A JSON-serializable value with enum instances replaced by their values.
    """
    return map_params(value, on_leaf=_json_safe_leaf)


class BaseRetriever(ConfigObject, ABC):
    """
    Component: abstract base class for all retrievers.

    Implements the Component role in the Composite design pattern (GoF).
    """

    TYPE: Final[str] = "Retriever"

    #: Whether :meth:`retrieve` applies its ``top_k`` override. Every class that
    #: implements ``retrieve`` must declare it, itself or through an ancestor
    #: (enforced by :meth:`__init_subclass__`); there is no default. A parent
    #: composite passes a size only to children that declare ``True``.
    HONORS_TOP_K: ClassVar[bool]

    DISPLAY_NAME: MultilingualString = MultilingualString(
        en="Retriever",
        es="Recuperador",
        pt="Recuperador",
        de="Retriever",
        zh="检索器",
    )
    #: Localized description shown by the component picker. There is no default:
    #: every concrete retriever declares its own (enforced by ``__init_subclass__``).
    DESCRIPTION: ClassVar[MultilingualString]
    COLOR: str = "#9C27B0"
    ICON: str = "Search"
    CATEGORY: MultilingualString = MultilingualString(
        en="Other retrievers",
        es="Otros recuperadores",
        pt="Outros recuperadores",
        de="Andere Retriever",
        zh="其他检索器",
    )

    #: Per-retriever representation template rendered by the frontend.
    #: ``None`` means the frontend falls back to the component description.
    #: Placeholders follow this contract:
    #:
    #: * ``{param}`` resolves to a direct retriever parameter. When the
    #:   parameter is a component reference, the nested component class name
    #:   is rendered instead.
    #: * ``{nested.param}`` resolves to parameter ``param`` of the nested
    #:   component stored under ``nested``.
    #:
    #: The frontend tolerates missing values; the backend only supplies the
    #: template and never renders it.
    REPRESENTATION: ClassVar[MultilingualString | None] = None

    #: Parameters that act only at query time and never change what is stored
    #: for this retriever. They are left out of its persistence signature (see
    #: :mod:`DashAI.back.models.RAG.retrievers.persistence_signature`), so
    #: changing them reuses the fitted state instead of re-indexing. Subclasses
    #: extend the tuple with their own query-time parameters.
    NON_PERSISTENT_PARAMS: ClassVar[Tuple[str, ...]] = (ENABLE_FIELD, WINDOW_FIELD)

    env_RAG_path: str | os.PathLike | None  # noqa: N815
    chunks: Dict[int, Dict[int, Chunk]]
    documents: Dict[int, SourceDocument]
    params: Dict[str, Any]

    @classmethod
    def get_representation(cls) -> MultilingualString | None:
        """Return the retriever's representation template, if any.

        Returns
        -------
        MultilingualString | None
            The template with ``{param}`` / ``{nested.param}`` placeholders,
            or ``None`` when the frontend should fall back to the component
            description.
        """
        return cls.REPRESENTATION

    @classmethod
    def get_metadata(cls) -> Dict[str, Any]:
        """Return the UI metadata shared by every retriever.

        Returns
        -------
        Dict[str, Any]
            Dictionary with the icon shown for the retriever in the frontend
            and, when declared, its representation template and the category
            the retriever pickers group it under.
        """
        metadata: Dict[str, Any] = {"icon": cls.ICON, "category": cls.CATEGORY}
        representation = cls.get_representation()
        if representation is not None:
            metadata["representation"] = representation
        parameters = cls.get_schema_summary_parameters()
        if parameters:
            metadata["schema_summary_parameters"] = parameters
        return metadata

    def __init_subclass__(cls, **kwargs):
        """Require a concrete retriever to declare ``HONORS_TOP_K`` and ``DESCRIPTION``.

        A class whose ``retrieve`` is still abstract is an intermediate base and
        is not checked; the concrete subclass that implements ``retrieve`` is.

        Raises:
            TypeError: If the class that defines ``retrieve`` does not declare
                ``HONORS_TOP_K`` in its own body, or if no class in the hierarchy
                below :class:`BaseRetriever` declares ``DESCRIPTION``.
        """
        super().__init_subclass__(**kwargs)
        if getattr(cls.retrieve, "__isabstractmethod__", False):
            return
        defining = next(klass for klass in cls.__mro__ if "retrieve" in klass.__dict__)
        if "HONORS_TOP_K" not in defining.__dict__:
            raise TypeError(
                f"{defining.__name__} defines retrieve but does not declare the "
                "attribute HONORS_TOP_K in its own body: set HONORS_TOP_K = True "
                "when retrieve applies the top_k override, False when it does not."
            )
        if not any(
            "DESCRIPTION" in klass.__dict__
            for klass in cls.__mro__
            if issubclass(klass, BaseRetriever) and klass is not BaseRetriever
        ):
            raise TypeError(
                f"{cls.__name__} defines retrieve but no class in its hierarchy "
                "below BaseRetriever declares the attribute DESCRIPTION: declare "
                "DESCRIPTION = MultilingualString(...) on it or on a base class."
            )

    def __init__(self, **kwargs):
        """Initialize the retriever model.

        Stores keyword arguments as ``self.params`` and initialises the
        database ID to ``None``. The shared retrieve-then-expand options are
        popped from *kwargs* and kept as attributes so they never leak into the
        technique-specific parameters. They are not validated here: the retriever
        factory and setup service validate every configuration, composites
        included, against the retriever's schema before constructing it.

        Args:
            **kwargs: Configuration parameters for the retriever, already
                validated against its schema.
        """
        self._db_id: int | None = None
        self._trace_params: Dict[str, Any] = {}
        #: ``None`` until :meth:`inject_infra` supplies the chunk store. Every
        #: reader goes through :meth:`_require_chunks`, which raises instead.
        self.chunks: Dict[int, Dict[int, Chunk]] | None = None
        self.documents: Dict[int, SourceDocument] = {}
        self.enable_retrieve_then_expand: bool = kwargs.pop(
            ENABLE_FIELD, DEFAULT_ENABLE_RETRIEVE_THEN_EXPAND
        )
        self.expand_window: int = kwargs.pop(WINDOW_FIELD, DEFAULT_EXPAND_WINDOW)
        self.params = kwargs

    @classmethod
    def _get_main_parameters(cls) -> Dict[str, str]:
        """Return the display label -> dotted configuration path mapping.

        This is the single source of truth for the schema summary: the frontend
        receives the same mapping through ``schema_summary_parameters`` in the
        metadata, while :meth:`get_schema_summary` resolves each path against
        the live instance.

        Returns
        -------
        Dict[str, str]
            The retriever's summary parameters (empty by default).
        """
        return {}

    @classmethod
    def get_schema_summary_parameters(cls) -> Dict[str, str]:
        """Return a copy of the summary parameter mapping for the frontend."""
        return dict(cls._get_main_parameters())

    def _resolve_first_segment(self, segment: str) -> Any:
        """Resolve a first path segment from the construction snapshot.

        The schema summary and the representation read only the raw snapshot
        stored by :meth:`set_trace_params`. A retriever built without the factory
        has no snapshot, so every placeholder of it is unresolved.

        Parameters
        ----------
        segment : str
            First segment of a dotted path.

        Returns
        -------
        Any
            The snapshot value, or ``_UNRESOLVED`` when the segment is absent.
        """
        return self._trace_params.get(segment, _UNRESOLVED)

    @staticmethod
    def _resolve_next_segment(value: Any, segment: str) -> Any:
        """Resolve a nested segment through a component reference or a dict.

        Parameters
        ----------
        value : Any
            Current value in the path resolution.
        segment : str
            Next segment to resolve.

        Returns
        -------
        Any
            The resolved value, or ``_UNRESOLVED`` when it cannot be resolved.
        """
        if is_component_ref(value):
            value = value.get("params") or {}
        if isinstance(value, dict):
            return value.get(segment, _UNRESOLVED)
        return _UNRESOLVED

    def _resolve_parameter(self, path: str) -> Any:
        """Resolve a dotted parameter path against the construction snapshot.

        The schema summary and the representation both resolve their
        placeholders through this method, so the path contract is defined once.

        Parameters
        ----------
        path : str
            Dotted configuration path (for example ``"prompt.language"``).

        Returns
        -------
        Any
            The resolved value, or ``_UNRESOLVED`` when any segment is unknown.
        """
        segments = [segment for segment in path.split(".") if segment]
        if not segments:
            return _UNRESOLVED
        value = self._resolve_first_segment(segments[0])
        for segment in segments[1:]:
            if value is _UNRESOLVED:
                return _UNRESOLVED
            value = self._resolve_next_segment(value, segment)
        return value

    def _get_schema_summary(self, depth: int) -> SchemaSummary:
        """Build the recursive schema summary at a bounded nesting depth.

        This is the protected recursion hook: nested composites call it
        directly with ``depth + 1`` instead of restarting at zero.

        A path that ends on a component reference is rendered as the nested
        component's class name, matching the ``{component_param}`` placeholder
        contract of :meth:`get_representation` and the frontend resolver.

        Parameters
        ----------
        depth : int
            Current nesting depth. Children are summarized at ``depth + 1`` and
            recursion stops once ``_MAX_SCHEMA_SUMMARY_DEPTH`` is reached.

        Returns
        -------
        SchemaSummary
            ``{"class": ..., "params": ...}`` plus ``children`` when present.
        """
        params: Dict[str, Any] = {}
        for label, path in type(self).get_schema_summary_parameters().items():
            value = self._resolve_parameter(path)
            if is_component_ref(value):
                value = value["component"]
            if value is _UNRESOLVED or value is None:
                continue
            params[label] = _json_safe(value)
        summary: SchemaSummary = {
            SCHEMA_CLASS: type(self).__name__,
            SCHEMA_PARAMS: params,
        }
        if depth >= _MAX_SCHEMA_SUMMARY_DEPTH:
            return summary
        children = self.get_children()
        if children:
            child_summaries: List[SchemaSummary] = []
            for child in children:
                child_summaries.append(child._get_schema_summary(depth + 1))
            summary[SCHEMA_CHILDREN] = child_summaries
        return summary

    def get_schema_summary(self) -> SchemaSummary:
        """Return a recursive, JSON-serializable summary of this retriever.

        Each declared label is resolved against the live instance and omitted
        when its path cannot be resolved. Composite retrievers also nest their
        children's summaries under ``children``; unit retrievers omit that key.

        Returns
        -------
        SchemaSummary
            ``{"class": ..., "params": ...}`` plus ``children`` when present.
        """
        return self._get_schema_summary(0)

    def set_trace_params(self, params: Dict[str, Any]) -> None:
        """Store a JSON-serializable snapshot of this retriever's configuration.

        Parameters
        ----------
        params : Dict[str, Any]
            Raw construction parameters captured by the factory before any
            nested component reference is consumed. A deep copy is stored so
            later mutations of the original mapping cannot affect trace
            rendering.
        """
        self._trace_params = copy.deepcopy(params)

    def get_trace_params(self) -> Dict[str, Any]:
        """Return the raw construction snapshot used for trace rendering.

        Returns
        -------
        Dict[str, Any]
            The snapshot stored by :meth:`set_trace_params`, or an empty mapping
            when the retriever was built without the factory.
        """
        return self._trace_params

    @staticmethod
    def _localized_texts(text: MultilingualString) -> Dict[str, str]:
        """Return the non-empty language entries of a localized text.

        Parameters
        ----------
        text : MultilingualString
            The localized text to read. Its fields are read directly, so a
            missing translation is dropped rather than replaced by English.

        Returns
        -------
        Dict[str, str]
            One entry per declared, non-empty language.
        """
        declared = {
            "en": text.en,
            "es": text.es,
            "pt": text.pt,
            "de": text.de,
            "zh": text.zh,
        }
        return {language: value for language, value in declared.items() if value}

    def get_description(self) -> Dict[str, str] | None:
        """Return this retriever's description per language, if declared.

        Returns
        -------
        Dict[str, str] | None
            The localized ``DESCRIPTION`` this class inherits or declares, or
            ``None`` when no language carries a text.
        """
        description = self._localized_texts(type(self).DESCRIPTION)
        return description or None

    def _render_placeholder(self, path: str) -> str | None:
        """Render one representation placeholder as text.

        Parameters
        ----------
        path : str
            Dotted parameter path named by the placeholder.

        Returns
        -------
        str | None
            The scalar value, the nested component's class name for a component
            reference, or ``None`` when the path does not resolve to either.
        """
        value = self._resolve_parameter(path)
        if value is _UNRESOLVED or value is None:
            return None
        if is_component_ref(value):
            return value[COMPONENT_KEY] or None
        if isinstance(value, (str, int, float, bool)):
            return str(value) or None
        return None

    def _render_template(self, template: str, missing: str) -> str | None:
        """Interpolate one language of a representation template.

        A template without placeholders is returned as is. A template whose
        placeholders all fail to resolve returns ``None`` so the frontend can
        fall back to the component description.

        Parameters
        ----------
        template : str
            The representation template in one language.
        missing : str
            The text shown, in the template's language, for a placeholder that
            does not resolve.

        Returns
        -------
        str | None
            The rendered template, or ``None`` when no placeholder resolves.
        """
        saw_placeholder = False
        resolved_placeholder = False

        def replace(match: re.Match) -> str:
            nonlocal saw_placeholder, resolved_placeholder
            saw_placeholder = True
            value = self._render_placeholder(match.group(1).strip())
            if value is None:
                return missing
            resolved_placeholder = True
            return value

        rendered = _PLACEHOLDER_RE.sub(replace, template)
        if saw_placeholder and not resolved_placeholder:
            return None
        return rendered

    def render_representation(self) -> Dict[str, str] | None:
        """Render this retriever's representation template per language.

        Returns
        -------
        Dict[str, str] | None
            The rendered template per language, or ``None`` when the class
            declares no representation or no language renders.
        """
        template = type(self).get_representation()
        if template is None:
            return None
        rendered: Dict[str, str] = {}
        for language, text in self._localized_texts(template).items():
            line = self._render_template(text, _MISSING_VALUE.get(language))
            if line is not None:
                rendered[language] = line
        return rendered or None

    def build_trace_node(self, chunks: List[Chunk], **extras: Any) -> Dict[str, Any]:
        """Build the trace node describing one run of this retriever.

        Parameters
        ----------
        chunks : List[Chunk]
            The chunks this retriever returned, in retrieval order. Their
            references become the node's ``chunks`` list.
        **extras : Any
            Technique-specific keys merged into the node (e.g. ``children`` for
            composites, ``scores`` for the cross-encoder). They cannot shadow the
            canonical keys (``name``, ``chunks``, ``description``,
            ``representation``, ``schema_summary``).

        Returns
        -------
        Dict[str, Any]
            A JSON-serializable trace node. ``description`` and
            ``representation`` are present when available; ``schema_summary``
            is always present.

        Raises
        ------
        ValueError
            If *extras* names a canonical key.
        """
        canonical = [key for key in _CANONICAL_TRACE_KEYS if key in extras]
        if canonical:
            raise ValueError(
                "Trace node keys "
                + ", ".join(f"'{key}'" for key in canonical)
                + " are canonical and cannot be overridden by extras."
            )

        node: Dict[str, Any] = {
            TRACE_NAME: type(self).__name__,
            TRACE_CHUNKS: [chunk_ref(chunk) for chunk in chunks],
        }
        description = self.get_description()
        if description is not None:
            node[TRACE_DESCRIPTION] = description
        representation = self.render_representation()
        if representation is not None:
            node[TRACE_REPRESENTATION] = representation
        node[TRACE_SCHEMA_SUMMARY] = self.get_schema_summary()
        node.update(extras)
        return node

    def _require_chunks(self) -> Dict[int, Dict[int, Chunk]]:
        """Return the injected chunk store, or raise when none was injected.

        Returns
        -------
        Dict[int, Dict[int, Chunk]]
            The chunk store set by :meth:`inject_infra`.

        Raises
        ------
        RAGRetrieverError
            If :meth:`inject_infra` has not supplied a chunk store.
        """
        if self.chunks is None:
            raise RAGRetrieverError(
                f"{type(self).__name__} has no chunk store; inject the "
                "infrastructure (inject_infra) before reading or retrieving chunks."
            )
        return self.chunks

    def collect_documents(self) -> Dict[int, SourceDocument]:
        """Return the documents this retriever knows, keyed by document id.

        Returns
        -------
        Dict[int, SourceDocument]
            A copy of the injected document mapping. Composites merge their
            children's documents into it.
        """
        return dict(self.documents)

    def collect_corpus(self) -> Dict[int, Dict[int, Chunk]]:
        """Return the chunk corpus this retriever holds, by document and chunk id.

        Returns
        -------
        Dict[int, Dict[int, Chunk]]
            A copy of the injected chunk store. Composites merge their
            children's corpora into it.
        """
        return {
            document_id: dict(document_chunks)
            for document_id, document_chunks in self._require_chunks().items()
        }

    def get_id(self) -> int | None:
        """Return the database ID of this retriever, or ``None``.

        Returns:
            The database ID if already persisted, otherwise ``None``.
        """
        return self._db_id

    def set_id(self, id: int) -> None:
        """Assign a database ID to this retriever.

        The ID can only be set once; subsequent calls raise an error.

        Args:
            id: The database ID to assign.

        Raises:
            RAGWorkflowError: If an ID has already been assigned.
        """
        if self._db_id is not None:
            raise RAGWorkflowError(
                f"ID is already set to {self._db_id}, cannot reassign to {id}."
            )
        self._db_id = id

    def _validate_chunks_dict(self) -> None:
        """Validate the structure of the ``chunks`` attribute.

        Ensures it is a nested dictionary of the form
        ``{doc_id: {chunk_id: Chunk}}`` and that each chunk's
        ``document_id`` matches its parent key.

        Raises:
            ValueError: If the structure is invalid.
        """
        if not isinstance(self.chunks, dict):
            raise ValueError("Chunks must be a dictionary.")
        for doc_id, doc_chunks in self.chunks.items():
            if not isinstance(doc_id, int):
                raise ValueError(f"Document ID {doc_id} must be an integer.")
            if not isinstance(doc_chunks, dict):
                raise ValueError(
                    f"Chunks for document ID {doc_id} must be a dictionary."
                )
            for chunk_id, chunk in doc_chunks.items():
                if not isinstance(chunk_id, int):
                    raise ValueError(
                        f"Chunk ID {chunk_id} in document ID {doc_id}"
                        f" must be an integer."
                    )
                if not isinstance(chunk, Chunk):
                    raise ValueError(
                        f"Chunk {chunk_id} in document ID {doc_id}"
                        f" must be an instance of Chunk."
                    )
                if chunk.document_id != doc_id:
                    raise ValueError(
                        f"Chunk {chunk_id} document_id {chunk.document_id}"
                        f" != doc ID {doc_id}."
                    )

    def inject_infra(
        self,
        env_RAG_path: str | os.PathLike,  # noqa: N803
        chunks: Dict[int, Dict[int, Chunk]],
        persistence: Any,
        documents: Dict[int, SourceDocument] | None = None,
    ) -> None:
        """Inject runtime infrastructure *after* schema validation.

        Subclasses **must** store the arguments as instance attributes.  Raises
        ``TypeError`` if any argument has an unexpected type.

        Subclasses define required params in their ``__init__`` and
        pop them from ``self.params``.

        Args:
            env_RAG_path: Root directory path for RAG data.
            chunks: Nested dictionary mapping document IDs to chunk IDs
                to :class:`Chunk` instances.
            persistence: Persistence object for saving/loading state.
            documents: Optional document mapping used by the agentic
                retrievers to describe the corpus in their prompts.
        """
        self.env_RAG_path = env_RAG_path
        self.chunks = chunks
        self._persistence = persistence
        self.documents = documents or {}
        self._validate_chunks_dict()

    @property
    def persistence(self):
        """Get the persistence object."""
        return self._persistence

    @persistence.setter
    def persistence(self, value):
        """Set the persistence object.

        Args:
            value: The new persistence object.
        """
        self._persistence = value

    # Retrieve-then-expand

    def _window_bounds(
        self, positions: List[int], position: int, window_size: int
    ) -> Tuple[int, int]:
        """Return the inclusive document-position range of a centred window.

        Positions may have gaps, so the start is resolved in position space and
        then mapped back to the sorted chunk list. The window is shifted back at
        the end of the document to keep it full when there are enough chunks.

        Args:
            positions: Non-empty sorted document positions.
            position: Position the window is centred on.
            window_size: Number of stored chunks the window should cover.
        """
        total = len(positions)
        if total <= window_size:
            return positions[0], positions[-1]
        start_position = max(positions[0], position - (window_size - 1) // 2)
        start = min(bisect_left(positions, start_position), total - window_size)
        return positions[start], positions[start + window_size - 1]

    def _build_expanded_chunk(self, document_id: int, selected: List[Chunk]) -> Chunk:
        """Build one chunk covering the consecutive stored chunks *selected*.

        Args:
            document_id: Document the chunks belong to.
            selected: Non-empty stored chunks of the document, by position.
        """
        first = selected[0]
        if len(selected) == 1:
            return first
        return Chunk(
            id=first.id,
            document_id=document_id,
            document_position=first.document_position,
            text=EXPANDED_CHUNK_SEPARATOR.join(chunk.text for chunk in selected),
            page=first.page,
            source_positions=tuple(chunk.document_position for chunk in selected),
        )

    def _merge_by_range(
        self,
        chunks: List[Chunk],
        range_of: Callable[[Chunk, List[int]], Tuple[int, int]],
    ) -> List[Chunk]:
        """Replace each chunk by a position range and merge overlapping ranges.

        Args:
            chunks: The chunks to process. Never mutated.
            range_of: Maps a chunk and the sorted positions of its document to
                the inclusive ``(start, end)`` document-position range it
                covers.

        Returns:
            One chunk per merged range, placed where the earliest chunk of the
            range was. *chunks* itself when it is empty.

        Raises:
            RAGRetrieverError: If the retriever has no chunk store, or a chunk
                is not in it.
        """
        if not chunks:
            return chunks
        store = self._require_chunks()

        positions_by_document: Dict[int, List[int]] = {}
        chunk_by_position: Dict[int, Dict[int, Chunk]] = {}
        for document_id, document_chunks in store.items():
            by_position = {c.document_position: c for c in document_chunks.values()}
            chunk_by_position[document_id] = by_position
            positions_by_document[document_id] = sorted(by_position)

        # (order, document_id, start, end) per mergeable chunk; the rest
        # passes through at its own order.
        ranges: List[Tuple[int, int, int, int]] = []
        result: List[Tuple[int, Chunk]] = []
        for order, chunk in enumerate(chunks):
            by_position = chunk_by_position.get(chunk.document_id)
            if by_position is None or chunk.document_position not in by_position:
                raise RAGRetrieverError(
                    f"Retrieved chunk (document {chunk.document_id}, position "
                    f"{chunk.document_position}) is not in the retriever's chunk "
                    "store."
                )
            positions = positions_by_document[chunk.document_id]
            start, end = range_of(chunk, positions)
            ranges.append((order, chunk.document_id, start, end))

        ranges.sort(key=lambda r: (r[1], r[2]))
        merged: List[List[int]] = []
        for order, document_id, start, end in ranges:
            last = merged[-1] if merged else None
            if last is not None and last[1] == document_id and start <= last[3]:
                last[3] = max(last[3], end)
                last[0] = min(last[0], order)
            else:
                merged.append([order, document_id, start, end])

        for order, document_id, start, end in merged:
            by_position = chunk_by_position[document_id]
            selected = [
                by_position[p]
                for p in positions_by_document[document_id]
                if start <= p <= end
            ]
            result.append((order, self._build_expanded_chunk(document_id, selected)))
        result.sort(key=lambda item: item[0])
        return [chunk for _, chunk in result]

    def _apply_retrieval_expansion(self, chunks: List[Chunk]) -> List[Chunk]:
        """Apply retrieve-then-expand to the chunks a retriever returns.

        Each chunk is replaced by a window of ``expand_window`` stored chunks
        centred on its ``document_position`` (clamped to the document), and
        overlapping windows of the same document are merged into one unit.
        Every layer applies this to its own output, treating the incoming
        chunks as ordinary chunks.

        Args:
            chunks: The retriever's output. Never mutated.

        Returns:
            The expanded chunks, or *chunks* itself when expansion is disabled
            or the window is 1.

        Raises:
            RAGRetrieverError: If a chunk is not in the retriever's chunk store.
        """
        if not self.enable_retrieve_then_expand or self.expand_window <= 1:
            return chunks
        return self._merge_by_range(
            chunks,
            lambda chunk, positions: self._window_bounds(
                positions, chunk.document_position, self.expand_window
            ),
        )

    def collapse_overlapping_chunks(self, chunks: List[Chunk]) -> List[Chunk]:
        """Merge chunks whose covered positions overlap, never widening any.

        A chunk covers its ``source_positions`` range, or just its own
        position when it is a stored chunk. Every retriever runs it on its
        final output (see :meth:`_finalize_retrieval`) and the pipeline runs it
        on the merge of several queries, so the same text never appears twice
        regardless of the expansion option.

        Args:
            chunks: The combined output. Never mutated.

        Returns:
            The chunks with every overlapping group merged into one unit.

        Raises:
            RAGRetrieverError: If a chunk is not in the retriever's chunk store.
        """

        def covered(chunk: Chunk) -> Tuple[int, int]:
            if chunk.source_positions is not None:
                return min(chunk.source_positions), max(chunk.source_positions)
            return chunk.document_position, chunk.document_position

        ranges = sorted((chunk.document_id, *covered(chunk)) for chunk in chunks)
        overlaps = any(
            current[0] == following[0] and following[1] <= current[2]
            for current, following in zip(ranges, ranges[1:], strict=False)
        )
        if not overlaps:
            return chunks
        return self._merge_by_range(chunks, lambda chunk, _: covered(chunk))

    def _finalize_retrieval(self, chunks: List[Chunk]) -> List[Chunk]:
        """Return a retriever's final output with no repeated text.

        Every retriever returns its chunks through this method. Chunks whose
        covered positions overlap are merged into one unit, the
        retrieve-then-expand window is applied when it is enabled, and the
        overlaps are removed once more so that nothing the expansion produced
        can hand repeated text downstream.

        Args:
            chunks: The retriever's output. Never mutated.

        Returns:
            The de-duplicated, optionally expanded, de-duplicated chunks.

        Raises:
            RAGRetrieverError: If a chunk is not in the retriever's chunk store.
        """
        expanded = self._apply_retrieval_expansion(
            self.collapse_overlapping_chunks(chunks)
        )
        return self.collapse_overlapping_chunks(expanded)

    def init_model(self) -> None:
        """Called by the setup service **after** ``inject_infra()``.

        Subclasses restore saved state (``load()``) or compute initial
        state (``_fit()``, ``_init_embedding()``). The base has no state to
        initialise, so it raises: a class that owns no state declares that by
        overriding this method with an explicit no-op (see
        :class:`CompositeRetriever`).

        Raises
        ------
        NotImplementedError
            Always, in the base class.
        """
        raise NotImplementedError(
            f"{type(self).__name__} does not implement init_model()."
        )

    def close(self) -> None:
        """Release resources owned by this retriever.

        Lifecycle hook called by the pipeline when the retrieval stage ends.
        The default implementation does nothing; subclasses holding a model
        override it and must keep the call idempotent.

        Returns
        -------
        None
            Nothing.
        """

    def _close_resources(self, resources: Iterable[object]) -> None:
        """Close every resource that exposes a ``close()`` hook.

        Resources are closed in order, and a failing resource never prevents the
        others from closing. Each failure is logged with the owning retriever and
        the resource's class. After every resource has been tried, the first
        failure is raised, so the caller still sees that a close failed.

        Parameters
        ----------
        resources : Iterable[object]
            The resources this retriever owns, such as its children or its
            language model.

        Returns
        -------
        None
            Nothing.

        Raises
        ------
        Exception
            The first error raised by a resource's ``close()``.
        """
        first_error: Exception | None = None
        for resource in resources:
            if not isinstance(resource, Closeable):
                continue
            try:
                resource.close()
            except Exception as error:
                log.warning(
                    "Error closing %s of %s.",
                    type(resource).__name__,
                    type(self).__name__,
                    exc_info=True,
                )
                if first_error is None:
                    first_error = error
        if first_error is not None:
            raise first_error

    def _check_top_k_honored(self, top_k: int | None) -> None:
        """Reject a ``top_k`` override on a retriever that does not apply one.

        Args:
            top_k: The override a caller passed to :meth:`retrieve`.

        Raises:
            RAGRetrieverError: If *top_k* is set and ``HONORS_TOP_K`` is False.
        """
        if top_k is not None and not type(self).HONORS_TOP_K:
            raise RAGRetrieverError(
                f"{type(self).__name__} does not apply a top_k override; it "
                f"sizes its own output (got top_k={top_k})."
            )

    def effective_size(self, requested: int | None) -> int | None:
        """Return the size this retriever applies for a caller's size request.

        An agentic loop treats its requested size as a hint. A retriever that
        honors ``top_k`` applies the request, so it is the effective size; one
        that does not returns its own configured size, reported as ``None``.
        Loops record both the requested and this effective size in their trace.

        Args:
            requested: The size the loop asked for, or ``None``.

        Returns:
            The requested size if this retriever honors ``top_k``, else ``None``.
        """
        if requested is None or not self.HONORS_TOP_K:
            return None
        return requested

    @abstractmethod
    def retrieve(
        self, query: str, top_k: int | None = None
    ) -> Tuple[List[Chunk], Dict[str, Any]]:
        """Retrieve the top-k chunks most relevant to the query.

        Args:
            query: The search query string.
            top_k: Optional override for the number of chunks to return. When
                ``None``, the retriever's configured size is used. A retriever
                that does not apply an override (``HONORS_TOP_K`` False) raises
                :class:`RAGRetrieverError` when it is given one.

        Returns:
            A ``(chunks, trace)`` tuple. ``chunks`` is a list of
            :class:`Chunk` instances ordered by relevance. ``trace`` is a
            JSON-serializable trace node describing this retriever's run:
            ``{"name": <component class name>, "chunks": [<chunk refs>],
            "children": [<child trace nodes>], ...}`` where the chunk refs use
            the ``"<document_id>_<position>"`` format (the join key with the
            pipeline's Dict output row). Composites nest their children's nodes
            under ``children``; unit retrievers omit ``children``. Techniques
            may add extra keys (e.g. the cross-encoder adds ``scores``).
        """
        raise NotImplementedError

    def retrieve_checked(
        self, query: str, top_k: int | None = None
    ) -> Tuple[List[Chunk], Dict[str, Any]]:
        """Call :meth:`retrieve` and reject any result that is not a pair.

        Every caller that consumes a retriever's output (composites, the
        pipeline) goes through this method. A bare list of exactly two chunks
        would unpack silently into ``(chunks, trace)`` and corrupt the trace,
        so the shape is checked here instead of unpacking the result directly.

        Args:
            query: The search query string.
            top_k: Forwarded unchanged to :meth:`retrieve`.

        Returns:
            The checked ``(chunks, trace)`` tuple.

        Raises:
            RAGRetrieverError: If the result is not a ``(list, dict)`` two-tuple.
        """
        result = self.retrieve(query, top_k=top_k)
        if (
            not isinstance(result, tuple)
            or len(result) != 2
            or not isinstance(result[0], list)
            or not isinstance(result[1], dict)
        ):
            shape = (
                f"a {len(result)}-tuple"
                if isinstance(result, tuple)
                else type(result).__name__
            )
            raise RAGRetrieverError(
                f"retrieve() must return a (List[Chunk], Dict) tuple, got {shape}."
            )
        return result

    @property
    def retrieval_top_k(self) -> int:
        """Return the maximum number of chunks this retriever returns.

        Chunk scorers redeclare this property as abstract; see
        :class:`ChunkScorer`.

        Returns:
            The top-k value.
        """
        raise NotImplementedError

    # ── Configuration validation (before anything is built) ─────

    @classmethod
    def validate_children(
        cls, params: Dict[str, Any], registry: "ComponentRegistry"
    ) -> List[Dict[str, Any]]:
        """Check the child references a configuration of this class declares.

        A retriever without children has nothing to check and returns no
        references. Composites override this method.

        Args:
            params: Raw configuration of this class, children included.
            registry: The application component registry.

        Returns:
            The child ``{component, params}`` references, in order.

        Raises:
            RAGReferenceValidationError: If a child is misplaced, malformed or
                not registered (composites only).
        """
        return []

    @classmethod
    def validate_tree(cls, ref: Dict[str, Any], registry: "ComponentRegistry") -> None:
        """Validate a retriever reference and every composite below it.

        This is the single validation entry point for a retriever configuration.
        Each composite checks its own children against the parent its position
        requires, then the walk descends into every child, so a misplaced child
        is rejected at any depth. A reference is checked strictly: a missing or
        malformed ``params`` or ``children`` is an error, never a default.

        Args:
            ref: A ``{component, params}`` retriever reference.
            registry: The application component registry.

        Raises:
            RAGReferenceValidationError: If a reference is malformed, names an
                unregistered component, or a child is not of the parent its
                position requires.
            RAGRetrieverMissingParameterError: If a composite has no ``children``
                list.
        """
        if not is_component_ref(ref):
            raise RAGReferenceValidationError(
                f"A retriever must be a component reference with "
                f"'{COMPONENT_KEY}' and '{PARAMS_KEY}', got {ref!r}."
            )
        model_class = resolve_subclass(
            registry, ref[COMPONENT_KEY], BaseRetriever, "the retriever tree"
        )
        for child in model_class.validate_children(ref[PARAMS_KEY], registry):
            cls.validate_tree(child, registry)

    # ── Construction (double dispatch with the factory) ─────────

    @classmethod
    def build_with(
        cls,
        factory: "RetrieverFactory",
        params: Dict[str, Any],
        persistence: "RetrieverPersistence | None",
    ) -> "RetrieverFactoryResult":
        """Build an instance of this class through *factory*.

        The retriever family decides which factory construction path applies,
        so the factory never has to inspect the class hierarchy.

        Args:
            factory: The factory that owns the construction paths.
            params: Raw configuration parameters.
            persistence: Persistence of the family's ``PERSISTENCE_TYPE``, or
                ``None`` when the family persists nothing at construction.

        Returns:
            The factory result wrapping the new retriever.

        Raises:
            NotImplementedError: If the class belongs to no retriever family.
        """
        raise NotImplementedError

    @classmethod
    def setup_with(
        cls,
        service: "RetrieverSetupService",
        params: Dict[str, Any],
    ) -> "RetrieverSetupResult":
        """Set this class up (build, initialize, persist) through *service*.

        The retriever family decides which setup path applies, the counterpart
        of :meth:`build_with` for the DB-backed lifecycle.

        Args:
            service: The setup service that owns the setup paths.
            params: Raw configuration parameters.

        Returns:
            The setup result wrapping the persisted, initialized retriever.

        Raises:
            NotImplementedError: If the class belongs to no retriever family.
        """
        raise NotImplementedError

    # ── Child management (Composite pattern) ────────────────────

    def add(self, child: "BaseRetriever") -> None:
        """Add a child retriever (Composite pattern).

        Args:
            child: The child retriever to add.

        Raises:
            NotImplementedError: If the subclass does not support children.
        """
        raise NotImplementedError

    def remove(self, child: "BaseRetriever") -> None:
        """Remove a child retriever (Composite pattern).

        Args:
            child: The child retriever to remove.

        Raises:
            NotImplementedError: If the subclass does not support children.
        """
        raise NotImplementedError

    def get_children(self) -> List["BaseRetriever"]:
        """Return the list of child retrievers (Composite pattern).

        A retriever without children (a leaf) returns an empty list. Composites
        must override this method to return their children.

        Returns:
            A list of :class:`BaseRetriever` children.
        """
        return []

    def save(self, filename: str = "") -> None:
        """Persist the retriever's state to disk.

        The base has no state to persist, so it raises; retriever families that
        persist (unit retrievers) implement it, and a composite that owns no
        state overrides it with an explicit no-op.

        Args:
            filename: Optional filename override. Defaults to an empty
                string (subclasses determine their own default path).

        Raises:
            NotImplementedError: Always, in the base class.
        """
        raise NotImplementedError(f"{type(self).__name__} does not implement save().")

    def load(self, filename: str = "") -> None:
        """Restore the retriever's state from disk.

        The base has no state to restore, so it raises; see :meth:`save`.

        Args:
            filename: Optional filename override. Defaults to an empty
                string (subclasses determine their own default path).

        Raises:
            NotImplementedError: Always, in the base class.
        """
        raise NotImplementedError(f"{type(self).__name__} does not implement load().")
