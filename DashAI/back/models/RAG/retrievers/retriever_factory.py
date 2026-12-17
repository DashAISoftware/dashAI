"""Pure factory for retriever instances.

Builds retriever models from the component registry.
Phase 1 only -- no I/O (embeddings, similarity matrices).
"""

import copy
from dataclasses import dataclass
from typing import Any, Callable, TypeAlias, cast

from DashAI.back.core.schema_fields import BaseSchema
from DashAI.back.core.schema_fields.utils import fill_objects, normalize_payload
from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.models.RAG.documents.chunk import Chunk
from DashAI.back.models.RAG.documents.source_document import SourceDocument
from DashAI.back.models.RAG.exceptions import (
    RAGReferenceValidationError,
    RAGRetrieverError,
    RAGRetrieverMissingParameterError,
)
from DashAI.back.models.RAG.nested_components import (
    LLMResolver,
    nested_component_fields,
    strategy_for,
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
from DashAI.back.models.RAG.retrievers.ref_utils import (
    is_component_ref,
    resolve_component_class,
)
from DashAI.back.models.RAG.retrievers.unit_retriever import UnitRetriever

#: Returns the persistence a child retriever needs, given its class and its
#: configuration. ``None`` means the child receives no persistence.
PersistenceResolver: TypeAlias = Callable[
    [type[BaseRetriever], dict[str, Any]], RetrieverPersistence | None
]


def resolve_component_params(
    model_class: type[BaseRetriever],
    params: dict[str, Any],
    registry: ComponentRegistry,
    llm_resolver: LLMResolver | None = None,
) -> dict[str, Any]:
    """Instantiate the nested component references a composite declares.

    Every nested component field of the class's schema (see
    :func:`nested_component_fields`) whose value is a ``{component, params}``
    reference is built by the strategy of the field's family, and the live
    instance replaces the reference. Other values are left untouched, so a
    composite without nested components is returned as it was given.

    Parameters
    ----------
    model_class : type[BaseRetriever]
        The retriever class about to be constructed.
    params : dict[str, Any]
        Raw construction parameters. Not mutated.
    registry : ComponentRegistry
        Application component registry.
    llm_resolver : LLMResolver | None
        Optional DB-backed resolver used by the setup service; when omitted the
        pure :class:`LLMFactory` path is used.

    Returns
    -------
    dict[str, Any]
        A new params mapping with resolved component instances.

    Raises
    ------
    RAGReferenceValidationError
        If a required nested field is missing, or a present value is not a
        ``{component, params}`` reference (an optional field may be ``None``).
    RAGRetrieverError
        If a nested field declares a family without a strategy, or a family
        that cannot be built as a nested component.
    """
    resolved = dict(params)
    for field, spec in nested_component_fields(_schema_of(model_class)).items():
        strategy = strategy_for(spec.parent)
        value = resolved.get(field)
        if value is None:
            if spec.optional:
                continue
            raise RAGReferenceValidationError(
                f"'{field}' is required in {model_class.__name__} and must be a "
                "component reference."
            )
        if not is_component_ref(value):
            raise RAGReferenceValidationError(
                f"'{field}' of {model_class.__name__} must be a component reference "
                f"with '{COMPONENT_KEY}' and '{PARAMS_KEY}', got {value!r}."
            )
        resolved[field] = strategy.instantiate(
            field, value[COMPONENT_KEY], value[PARAMS_KEY], registry, llm_resolver
        )
    return resolved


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
        ``llm_model``/``prompt`` references are instantiated, then the infra is
        injected.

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
        TypeError
            If *persistence* is not an instance of the class's
            ``PERSISTENCE_TYPE``.
        """
        own_params = validated.model_dump(exclude={CHILDREN_KEY})
        resolved = resolve_component_params(
            model_class, own_params, self._registry, llm_resolver
        )
        model = model_class(**resolved, children=children)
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
            pydantic.ValidationError: If *params* do not satisfy the schema.
        """
        persistence_type = unit_persistence_type(model_class)
        if not isinstance(persistence, persistence_type):
            raise RAGRetrieverMissingParameterError(
                f"A {persistence_type.__name__} is required for "
                f"{model_class.__name__} but none was provided."
            )
        validated = _schema_of(model_class).model_validate(params)
        resolved = fill_objects(validated, self._registry)
        model = model_class(**resolved)
        model.inject_infra(self._RAG_path, self._chunks, persistence, self._documents)

        return RetrieverFactoryResult(model=model)

    def _class_of(self, component_name: str) -> type[BaseRetriever]:
        """Return the registered class of a component name.

        Raises:
            RAGComponentNotFoundError: If the component is not registered.
        """
        return resolve_component_class(self._registry, component_name)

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
