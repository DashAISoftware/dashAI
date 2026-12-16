"""Pure factory for retriever instances.

Builds retriever models from the component registry.
Phase 1 only -- no I/O (embeddings, similarity matrices).
"""

import copy
from dataclasses import dataclass
from typing import Any, Callable, Final, TypeAlias, cast

from DashAI.back.core.schema_fields import BaseSchema
from DashAI.back.core.schema_fields.utils import fill_objects, normalize_payload
from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.models.RAG.documents.chunk import Chunk
from DashAI.back.models.RAG.documents.source_document import SourceDocument
from DashAI.back.models.RAG.exceptions import (
    RAGComponentNotFoundError,
    RAGRetrieverError,
    RAGRetrieverMissingParameterError,
)
from DashAI.back.models.RAG.exceptions.retriever import RAGRetrieverEvaluationError
from DashAI.back.models.RAG.llm_factory import LLMFactory
from DashAI.back.models.RAG.prompts.base_prompt import BasePrompt
from DashAI.back.models.RAG.prompts.prompt_factory import PromptFactory
from DashAI.back.models.RAG.RAG_constants import (
    CHILDREN_KEY,
    COMPONENT_KEY,
    PARAMS_KEY,
    RAG_LLM_MODEL_KEY,
    RAG_PARAM_PROMPT,
)
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.composite.composite_retriever import (
    CompositeRetriever,
)
from DashAI.back.models.RAG.retrievers.persistence import (
    CompositePersistence,
    DensePersistence,
    RetrieverPersistence,
    SparsePersistence,
)
from DashAI.back.models.RAG.retrievers.ref_utils import is_component_ref
from DashAI.back.models.RAG.retrievers.unit_retriever import UnitRetriever
from DashAI.back.models.text_to_text_generation_model import (
    TextToTextGenerationTaskModel,
)

#: Resolves a nested ``llm_model`` reference as ``(component, params)`` to a
#: result exposing a ``model`` attribute. The setup service supplies a DB-backed
#: one; without it :class:`LLMFactory` is used.
LLMResolver: TypeAlias = Callable[[str, dict[str, Any]], Any]

#: Returns the persistence a child retriever needs, given its class and its
#: configuration. ``None`` means the child receives no persistence.
PersistenceResolver: TypeAlias = Callable[
    [type[BaseRetriever], dict[str, Any]], RetrieverPersistence | None
]


@dataclass(frozen=True)
class _RefContext:
    """What a nested-reference resolver needs besides the reference itself.

    Attributes:
        model_class: The retriever class about to be constructed.
        registry: Application component registry.
        llm_resolver: Optional :data:`LLMResolver`. When ``None``,
            :class:`LLMFactory` resolves ``llm_model`` references.
    """

    model_class: type[BaseRetriever]
    registry: ComponentRegistry
    llm_resolver: LLMResolver | None


def _resolve_llm(
    component: str, params: dict[str, Any], context: _RefContext
) -> TextToTextGenerationTaskModel:
    """Instantiate a nested ``llm_model`` reference and type-check it.

    Parameters
    ----------
    component : str
        Registered LLM component name.
    params : dict[str, Any]
        LLM constructor parameters.
    context : _RefContext
        Resolution context: its ``llm_resolver`` or, when ``None``, its
        registry through :class:`LLMFactory`.

    Returns
    -------
    TextToTextGenerationTaskModel
        The instantiated model.

    Raises
    ------
    RAGRetrieverEvaluationError
        If the resolved object is not a text-to-text generation model.
    """
    if context.llm_resolver is not None:
        model = context.llm_resolver(component, params).model
    else:
        model = LLMFactory(context.registry).create(component, params).model
    if not isinstance(model, TextToTextGenerationTaskModel):
        raise RAGRetrieverEvaluationError(
            f"Component '{component}' for '{RAG_LLM_MODEL_KEY}' must be a "
            "TextToTextGenerationTaskModel."
        )
    return model


def _resolve_prompt(
    component: str, params: dict[str, Any], context: _RefContext
) -> BasePrompt:
    """Instantiate a nested ``prompt`` reference and type-check it.

    Parameters
    ----------
    component : str
        Registered prompt component name.
    params : dict[str, Any]
        Prompt constructor parameters.
    context : _RefContext
        Resolution context. The required prompt family is the retriever's
        ``EVALUATION_PROMPT_BASE``.

    Returns
    -------
    BasePrompt
        The instantiated prompt.

    Raises
    ------
    RAGRetrieverEvaluationError
        If the resolved object is not a prompt of the required family.
    """
    prompt_base = context.model_class.EVALUATION_PROMPT_BASE
    model = PromptFactory(context.registry).create(component, params).model
    if not isinstance(model, prompt_base):
        raise RAGRetrieverEvaluationError(
            f"Component '{component}' for '{RAG_PARAM_PROMPT}' must be a "
            f"{prompt_base.__name__}."
        )
    return model


#: Resolver of each nested-reference parameter a retriever may declare in
#: ``COMPONENT_PARAMS``: ``(component, params, context) -> live instance``.
_REF_RESOLVERS: Final[dict[str, Callable[[str, dict[str, Any], _RefContext], Any]]] = {
    RAG_LLM_MODEL_KEY: _resolve_llm,
    RAG_PARAM_PROMPT: _resolve_prompt,
}


def _check_component_params_declaration(model_class: type[BaseRetriever]) -> None:
    """Fail early when a retriever declares its nested components incompletely.

    Every key in ``COMPONENT_PARAMS`` needs a resolver in ``_REF_RESOLVERS``,
    and a class listing ``prompt`` must declare the ``EVALUATION_PROMPT_BASE``
    its resolver checks against.

    Parameters
    ----------
    model_class : type[BaseRetriever]
        The retriever class about to be constructed.

    Raises
    ------
    RAGRetrieverError
        If a ``COMPONENT_PARAMS`` key has no resolver, or ``prompt`` is listed
        without an ``EVALUATION_PROMPT_BASE``.
    """
    for key in model_class.COMPONENT_PARAMS:
        if key not in _REF_RESOLVERS:
            raise RAGRetrieverError(
                f"{model_class.__name__} lists '{key}' in COMPONENT_PARAMS, but "
                "no resolver is registered for it."
            )
        if key == RAG_PARAM_PROMPT and not hasattr(
            model_class, "EVALUATION_PROMPT_BASE"
        ):
            raise RAGRetrieverError(
                f"{model_class.__name__} lists '{key}' in COMPONENT_PARAMS but "
                "does not declare EVALUATION_PROMPT_BASE."
            )


def resolve_component_params(
    model_class: type[BaseRetriever],
    params: dict[str, Any],
    registry: ComponentRegistry,
    llm_resolver: LLMResolver | None = None,
) -> dict[str, Any]:
    """Resolve the nested component references declared in ``COMPONENT_PARAMS``.

    For every key listed in ``model_class.COMPONENT_PARAMS`` whose value is a
    ``{component, params}`` reference, the reference is instantiated (through
    :class:`LLMFactory`/``llm_resolver`` for ``llm_model`` and through
    :class:`PromptFactory` for ``prompt``) and the resulting live instance
    replaces the dict. Every other key is left untouched, so composites with an
    empty ``COMPONENT_PARAMS`` behave exactly as before. A retriever that lists
    ``prompt`` there must declare ``EVALUATION_PROMPT_BASE``, and every key it
    lists must have a resolver in ``_REF_RESOLVERS``.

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
    RAGRetrieverError
        If the class declares its ``COMPONENT_PARAMS`` incompletely.
    """
    _check_component_params_declaration(model_class)
    context = _RefContext(model_class, registry, llm_resolver)
    resolved = dict(params)
    for key in model_class.COMPONENT_PARAMS:
        value = resolved.get(key)
        if not is_component_ref(value):
            continue
        resolved[key] = _REF_RESOLVERS[key](
            value[COMPONENT_KEY], value[PARAMS_KEY], context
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
    RAGRetrieverMissingParameterError
        If ``children`` is absent or is not a list.
    """
    if CHILDREN_KEY not in params:
        raise RAGRetrieverMissingParameterError(
            f"A composite retriever requires '{CHILDREN_KEY}'."
        )
    children = params[CHILDREN_KEY]
    if not isinstance(children, list):
        raise RAGRetrieverMissingParameterError(
            f"'{CHILDREN_KEY}' must be a list of component references, got "
            f"{type(children).__name__}."
        )
    return children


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
        pydantic.ValidationError
            If *params* do not satisfy the schema.
        """
        return _schema_of(model_class).model_validate(params)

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
        try:
            return self._registry[component_name]["class"]
        except KeyError as err:
            raise RAGComponentNotFoundError(
                f"Component '{component_name}' not found in registry"
            ) from err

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
