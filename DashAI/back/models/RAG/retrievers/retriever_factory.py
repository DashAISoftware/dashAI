"""Pure factory for retriever instances.

Builds retriever models from the component registry.
Phase 1 only -- no I/O (embeddings, similarity matrices).
"""

import copy
from dataclasses import dataclass
from typing import Any, Callable, Final, TypeAlias, cast

from DashAI.back.core.schema_fields import BaseSchema
from DashAI.back.core.schema_fields.component_field import is_component_ref
from DashAI.back.core.schema_fields.utils import (
    ComponentBuilder,
    normalize_payload,
)
from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.models.RAG.component_references import (
    CoreErrorTypes,
    build_rag_component_fields,
    resolve_rag_component_class,
)
from DashAI.back.models.RAG.documents.chunk import Chunk
from DashAI.back.models.RAG.documents.source_document import SourceDocument
from DashAI.back.models.RAG.exceptions import (
    RAGComponentNotFoundError,
    RAGReferenceValidationError,
    RAGRetrieverError,
    RAGRetrieverEvaluationError,
    RAGRetrieverMissingParameterError,
)
from DashAI.back.models.RAG.RAG_constants import (
    CHILDREN_KEY,
    COMPONENT_KEY,
    PARAMS_KEY,
)
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.composite.composite_retriever import (
    CompositeRetriever,
    composite_child_configs,
)
from DashAI.back.models.RAG.retrievers.persistence import (
    CompositePersistence,
    DensePersistence,
    RetrieverPersistence,
    SparsePersistence,
)
from DashAI.back.models.RAG.retrievers.unit_retriever import UnitRetriever
from DashAI.back.models.text_to_text_generation_model import (
    TextToTextGenerationTaskModel,
)

#: Returns the persistence a child retriever needs, given its class and its
#: configuration. ``None`` means the child receives no persistence.
PersistenceResolver: TypeAlias = Callable[
    [type[BaseRetriever], dict[str, Any]], RetrieverPersistence | None
]


#: Resolves a nested ``llm_model`` reference as ``(component, params)`` to a
#: result exposing a ``model`` attribute. The setup service supplies a DB-backed
#: one; without it the registered class is built.
LLMResolver: TypeAlias = Callable[[str, dict[str, Any]], Any]


def _schema_of(model_class: type[BaseRetriever]) -> type[BaseSchema]:
    """Return the schema a retriever class validates its configuration against.

    Every retriever inherits ``SCHEMA`` from :class:`ConfigObject`, so a class
    that forgot to declare its own would silently validate against an empty
    schema. Such a class is rejected here instead.

    Parameters
    ----------
    model_class : type[BaseRetriever]
        The retriever class about to be validated or constructed.

    Returns
    -------
    type[BaseSchema]
        The class's own schema.

    Raises
    ------
    RAGRetrieverError
        If the class does not declare its own ``SCHEMA``.
    """
    if model_class.SCHEMA is BaseSchema:
        raise RAGRetrieverError(
            f"{model_class.__name__} does not declare its own SCHEMA; every "
            "retriever must validate its configuration against a schema."
        )
    return cast(type[BaseSchema], model_class.SCHEMA)


def unit_persistence_type(
    model_class: type[UnitRetriever],
) -> type[DensePersistence] | type[SparsePersistence]:
    """Return the persistence type a unit retriever class declares.

    Parameters
    ----------
    model_class : type[UnitRetriever]
        The unit retriever class.

    Returns
    -------
    type[DensePersistence] | type[SparsePersistence]
        The declared ``PERSISTENCE_TYPE``.

    Raises
    ------
    RAGRetrieverError
        If the class does not declare ``PERSISTENCE_TYPE``.
    """
    try:
        return model_class.PERSISTENCE_TYPE
    except AttributeError as err:
        raise RAGRetrieverError(
            f"{model_class.__name__} does not declare PERSISTENCE_TYPE; every unit "
            "retriever must name the persistence family it needs."
        ) from err


#: The family whose nested components the setup service's LLM resolver builds.
_LLM_FAMILY: Final[str] = TextToTextGenerationTaskModel.__name__

#: The family every retriever derives from.
_RETRIEVER_FAMILY: Final[str] = BaseRetriever.__name__

#: Location of a retriever, used in the error messages.
_RETRIEVER_WHERE: Final[str] = "the retriever factory"

#: RAG error types the core's component errors are reported as.
_RETRIEVER_ERRORS: Final[CoreErrorTypes] = CoreErrorTypes(
    not_registered=RAGComponentNotFoundError,
    family=RAGRetrieverEvaluationError,
    field=RAGReferenceValidationError,
)


def _family_builders(llm_resolver: LLMResolver | None) -> dict[str, ComponentBuilder]:
    """Return the family builders a composite's nested references are built with.

    Without a resolver every family is built from its registered class. With
    one, nested language models are built through it, so the setup service
    keeps its DB-backed lookup and sharing.

    Parameters
    ----------
    llm_resolver : LLMResolver | None
        Optional DB-backed resolver for nested ``llm_model`` references.

    Returns
    -------
    dict[str, ComponentBuilder]
        The builders keyed by family name; empty without a resolver.
    """
    if llm_resolver is None:
        return {}
    return {
        _LLM_FAMILY: lambda component, params: llm_resolver(component, params).model
    }


@dataclass(frozen=True)
class RetrieverFactoryResult:
    """Result of building a retriever via :class:`RetrieverFactory`.

    Attributes:
        model: The fully constructed :class:`BaseRetriever` instance.
    """

    model: BaseRetriever


class RetrieverFactory:
    """Creates retriever instances. Phase 1 only — no I/O.

    Builds retriever models from the component registry, handling both
    unit (leaf) and composite retrievers. Every configuration is validated
    once against its class schema, then the infrastructure is injected.

    Args:
        registry: Application component registry for resolving
            component name strings.
        RAG_path: Root path for RAG data storage.
        chunks: Nested mapping of document IDs to chunk IDs to
            :class:`Chunk` instances.
        documents: Optional document mapping forwarded to unit retrievers.
        persistence_resolver: Optional :data:`PersistenceResolver` giving the
            persistence of each child built by :meth:`create_composite`. Without
            it a unit child receives no persistence and fails loudly.
    """

    def __init__(
        self,
        registry: ComponentRegistry,
        RAG_path: str,  # noqa: N803
        chunks: dict[int, dict[int, Chunk]],
        documents: dict[int, SourceDocument] | None = None,
        persistence_resolver: PersistenceResolver | None = None,
    ) -> None:
        self._registry = registry
        self._RAG_path = RAG_path
        self._chunks = chunks
        self._documents = documents
        self._persistence_resolver = persistence_resolver

    def create(
        self,
        component_name: str,
        params: dict[str, Any],
        persistence: RetrieverPersistence | None = None,
    ) -> RetrieverFactoryResult:
        """Build a retriever by registered name through its family's path.

        Parameters
        ----------
        component_name : str
            Registered retriever name.
        params : dict[str, Any]
            Raw configuration parameters. Not mutated.
        persistence : RetrieverPersistence | None
            Persistence of the family's ``PERSISTENCE_TYPE``, or ``None``.

        Returns
        -------
        RetrieverFactoryResult
            The built retriever, carrying its raw configuration as trace params.

        Raises
        ------
        RAGComponentNotFoundError
            If the component is not registered.
        RAGRetrieverEvaluationError
            If the registered class is not a retriever.
        """
        params = normalize_payload(params)
        trace_params = copy.deepcopy(params)
        model_class = self._class_of(component_name)

        result = model_class.build_with(self, params, persistence)

        result.model.set_trace_params(trace_params)
        return result

    def validate_composite(
        self, model_class: type[CompositeRetriever], params: dict[str, Any]
    ) -> BaseSchema:
        """Validate a composite's configuration against its schema.

        Callers validate once and pass the returned object to
        :meth:`assemble_composite`, so the configuration is never checked twice.

        Parameters
        ----------
        model_class : type[CompositeRetriever]
            The composite class.
        params : dict[str, Any]
            Raw configuration, children included.

        Returns
        -------
        BaseSchema
            The validated schema instance of the composite.

        Raises
        ------
        RAGRetrieverError
            If the class does not declare its own ``SCHEMA``.
        RAGRetrieverCompositeValidationError
            If a child does not derive from the parent its position requires.
        pydantic.ValidationError
            If *params* do not satisfy the schema.
        """
        validated = _schema_of(model_class).model_validate(params)
        model_class.validate_children(params, self._registry)
        return validated

    def assemble_composite(
        self,
        model_class: type[CompositeRetriever],
        validated: BaseSchema,
        children: list[BaseRetriever],
        llm_resolver: LLMResolver | None = None,
        persistence: CompositePersistence | None = None,
    ) -> RetrieverFactoryResult:
        """Construct a composite from validated parameters and built children.

        This is the single construction path for composites: the factory's own
        :meth:`create_composite` and the setup service both end here. Nested
        ``llm_model``/``prompt`` references are built by
        :func:`build_component_fields`, then the infra is injected.

        Parameters
        ----------
        model_class : type[CompositeRetriever]
            The composite class to instantiate.
        validated : BaseSchema
            The result of :meth:`validate_composite` for the same configuration.
        children : list[BaseRetriever]
            The already built child retrievers, in order.
        llm_resolver : LLMResolver | None
            Optional DB-backed resolver for nested ``llm_model`` references.
        persistence : CompositePersistence | None
            The composite's own persistence, or ``None``.

        Returns
        -------
        RetrieverFactoryResult
            The assembled composite.

        Raises
        ------
        RAGComponentNotFoundError
            If a nested reference names an unregistered component.
        RAGRetrieverEvaluationError
            If a nested component is not of the family its field declares.
        RAGReferenceValidationError
            If a nested field of *validated* does not hold a component
            reference. Schema failures are raised earlier, by
            :meth:`validate_composite`, which is the only check of the
            configuration.
        TypeError
            If *persistence* is not an instance of the class's
            ``PERSISTENCE_TYPE``.
        """
        own_params = self._build_own_fields(
            validated,
            exclude=frozenset({CHILDREN_KEY}),
            llm_resolver=llm_resolver,
        )
        model = model_class(**own_params, children=children)
        model.inject_infra(self._RAG_path, self._chunks, persistence, self._documents)
        return RetrieverFactoryResult(model=model)

    def create_composite(
        self,
        model_class: type[CompositeRetriever],
        params: dict[str, Any],
        persistence: CompositePersistence | None = None,
    ) -> RetrieverFactoryResult:
        """Build a composite retriever by recursively creating its children.

        Args:
            model_class: The :class:`CompositeRetriever` subclass to
                instantiate.
            params: Configuration parameters, ``children`` included. Not
                mutated.
            persistence: The composite's own :class:`CompositePersistence`, or
                ``None``.

        Returns:
            A :class:`RetrieverFactoryResult` wrapping the new composite.

        Raises:
            pydantic.ValidationError: If *params* do not satisfy the composite's
                schema.
            RAGRetrieverMissingParameterError: If ``children`` is missing, or a
                unit child has no persistence from the resolver.
        """
        validated = self.validate_composite(model_class, params)
        children = [
            self._create_child(config) for config in composite_child_configs(params)
        ]
        return self.assemble_composite(
            model_class, validated, children, persistence=persistence
        )

    def create_unit(
        self,
        model_class: type[UnitRetriever],
        params: dict[str, Any],
        persistence: DensePersistence | SparsePersistence | None = None,
    ) -> RetrieverFactoryResult:
        """Build a unit (leaf) retriever with schema validation and injection.

        Args:
            model_class: The :class:`UnitRetriever` subclass to instantiate.
            params: Configuration parameters validated against the
                model's schema.
            persistence: A :class:`DensePersistence` or
                :class:`SparsePersistence` instance matching the
                retriever type.

        Returns:
            A :class:`RetrieverFactoryResult` wrapping the new unit retriever.

        Raises:
            RAGRetrieverError: If the class does not declare its own schema or
                ``PERSISTENCE_TYPE``.
            RAGRetrieverMissingParameterError: If the required persistence
                type is not provided for the retriever class.
            RAGComponentNotFoundError: If a nested component is not registered.
            RAGRetrieverEvaluationError: If a nested component is not of the
                family its field declares.
            RAGReferenceValidationError: If a nested field does not hold a
                component reference.
            pydantic.ValidationError: If *params* do not satisfy the schema.
        """
        persistence_type = unit_persistence_type(model_class)
        if not isinstance(persistence, persistence_type):
            raise RAGRetrieverMissingParameterError(
                f"A {persistence_type.__name__} is required for "
                f"{model_class.__name__} but none was provided."
            )
        validated = _schema_of(model_class).model_validate(params)
        own_params = self._build_own_fields(
            validated, exclude=frozenset(), llm_resolver=None
        )
        model = model_class(**own_params)
        model.inject_infra(self._RAG_path, self._chunks, persistence, self._documents)

        return RetrieverFactoryResult(model=model)

    def _build_own_fields(
        self,
        validated: BaseSchema,
        *,
        exclude: frozenset[str],
        llm_resolver: LLMResolver | None,
    ) -> dict[str, Any]:
        """Build the component fields of a validated retriever configuration.

        The one nested-field step for unit and composite retrievers. Each nested
        reference is family-checked and validated before it is built, and its
        error is reported as :data:`_RETRIEVER_ERRORS` maps it.

        Args:
            validated: The schema instance of an already validated configuration.
            exclude: Schema fields the caller builds itself, such as children.
            llm_resolver: Optional DB-backed resolver for nested ``llm_model``
                references.

        Returns:
            The dumped configuration with each component field built.
        """
        return build_rag_component_fields(
            validated,
            self._registry,
            errors=_RETRIEVER_ERRORS,
            exclude=exclude,
            builders=_family_builders(llm_resolver),
        )

    def _class_of(self, component_name: str) -> type[BaseRetriever]:
        """Return the registered class of a retriever name, after its family check.

        Raises:
            RAGComponentNotFoundError: If the component is not registered.
            RAGRetrieverEvaluationError: If the registered class is not a
                retriever.
        """
        return cast(
            type[BaseRetriever],
            resolve_rag_component_class(
                self._registry,
                component_name,
                family=_RETRIEVER_FAMILY,
                where=_RETRIEVER_WHERE,
                errors=_RETRIEVER_ERRORS,
            ),
        )

    def _create_child(self, config: dict[str, Any]) -> BaseRetriever:
        """Build one child of a composite from its ``{component, params}`` ref.

        The child's persistence comes from the injected resolver, when there is
        one.

        Raises:
            RAGRetrieverMissingParameterError: If *config* is not a component
                reference.
        """
        if not is_component_ref(config):
            raise RAGRetrieverMissingParameterError(
                f"A child must be a {{'{COMPONENT_KEY}', '{PARAMS_KEY}'}} "
                f"reference, got: {config!r}"
            )
        child_class = self._class_of(config[COMPONENT_KEY])
        child_params: dict[str, Any] = normalize_payload(config[PARAMS_KEY])
        persistence = (
            self._persistence_resolver(child_class, child_params)
            if self._persistence_resolver is not None
            else None
        )
        return self.create(config[COMPONENT_KEY], child_params, persistence).model
