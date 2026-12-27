"""Helpers for the ``{component, params}`` reference shape used by RAG configs.

Every lookup of a referenced component by name goes through
:func:`resolve_component_class`, which is the one place that reports an
unregistered name (:class:`RAGComponentNotFoundError`). Validation paths use
:func:`resolve_subclass`, which adds the required base-class check and reports
an unknown or misplaced component as :class:`RAGReferenceValidationError` (a
``ValueError``, so the API answers with a validation failure).

Every recursive walk over a params tree goes through :func:`map_params`, which
owns the dict / list / leaf recursion and the recognition of component
references. Each walk supplies only the callbacks that differ.

Every core call a factory makes (:func:`validate_component` through
:func:`validate_rag_component`, :func:`validate_component_class` through
:func:`validate_rag_component_class`, :func:`build_component` through
:func:`build_rag_component`, and :func:`build_component_fields` in
:func:`build_rag_component_fields`) runs inside :func:`core_errors_as`, the one
place that translates the core's errors into the RAG exception types of the
factory. A factory passes its own :class:`CoreErrorTypes`. The error types per
factory are:

* ``LLMFactory``: not registered ``RAGComponentNotFoundError``; wrong family
  ``RAGGenerationModelError``; other field errors not mapped.
* ``PromptFactory``: not registered ``RAGComponentNotFoundError``; wrong family
  ``RAGReferenceValidationError``; other field errors not mapped.
* ``ChunkingModelFactory``: not registered ``RAGComponentNotFoundError``; wrong
  family ``RAGReferenceValidationError``; other field errors not mapped.
* ``TransformationFactory``: not registered ``RAGComponentNotFoundError``; wrong
  family and other field errors ``RAGTransformationConfigError``.
* ``RetrieverFactory`` (every path): not registered
  ``RAGComponentNotFoundError``; wrong family ``RAGRetrieverEvaluationError``;
  other field errors ``RAGReferenceValidationError``. A class without its own
  ``SCHEMA`` is a :class:`ComponentSchemaError`, a field error, so it reports as
  ``RAGReferenceValidationError`` like every other field error.

``resolve_subclass`` is the validation-time check, which reports its own
failures as ``RAGReferenceValidationError`` and is not a core translation.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Callable

from DashAI.back.core.schema_fields.component_field import is_component_ref
from DashAI.back.core.schema_fields.utils import (
    ComponentBuilder,
    ComponentFamilyError,
    ComponentFieldError,
    ComponentNotRegisteredError,
    build_component,
    build_component_fields,
    resolve_component_family,
    validate_component,
    validate_component_class,
)
from DashAI.back.dependencies.registry.component_registry import REGISTRY_CLASS_KEY
from DashAI.back.models.RAG.exceptions import (
    RAGComponentNotFoundError,
    RAGReferenceValidationError,
)
from DashAI.back.models.RAG.RAG_constants import (
    CHILDREN_KEY,
    COMPONENT_KEY,
    PARAMS_KEY,
)

if TYPE_CHECKING:
    from DashAI.back.core.schema_fields.base_schema import BaseSchema
    from DashAI.back.dependencies.registry.component_registry import (
        ComponentRegistry,
    )

#: The key constants are defined once in ``RAG_constants``; they are re-exported
#: here for the modules that import the reference helpers from this module.
__all__ = [
    "CHILDREN_KEY",
    "COMPONENT_KEY",
    "PARAMS_KEY",
    "CoreErrorTypes",
    "ParamsRecurse",
    "build_rag_component",
    "build_rag_component_fields",
    "component_is_subclass_of",
    "core_errors_as",
    "map_params",
    "resolve_component_class",
    "resolve_subclass",
    "validate_rag_component",
    "validate_rag_component_class",
]

#: Continuation a :func:`map_params` callback calls to walk a child value.
ParamsRecurse = Callable[[Any], Any]

#: Callback handling one node of a params tree; it receives the node and the
#: continuation that walks its children with the same callbacks.
ParamsCallback = Callable[[Any, ParamsRecurse], Any]


def _copy_mapping(mapping: dict[Any, Any], recurse: ParamsRecurse) -> dict[Any, Any]:
    """Return a new mapping with every value walked, keys kept in order."""
    return {key: recurse(item) for key, item in mapping.items()}


def _copy_sequence(items: list[Any], recurse: ParamsRecurse) -> list[Any]:
    """Return a new list with every item walked, order kept."""
    return [recurse(item) for item in items]


def _keep_leaf(value: Any, recurse: ParamsRecurse) -> Any:
    """Return a scalar leaf unchanged."""
    return value


def map_params(
    value: Any,
    *,
    on_mapping: ParamsCallback | None = None,
    on_sequence: ParamsCallback | None = None,
    on_leaf: ParamsCallback | None = None,
    on_ref: ParamsCallback | None = None,
) -> Any:
    """Walk a params tree once, dispatching each node to its callback.

    This is the single recursion over params trees. A node is a component
    reference (when ``on_ref`` is given), a ``dict``, a ``list`` or a leaf.
    Tuples are leaves: a walk that needs them as sequences handles them in its
    leaf callback. Each callback receives the node and ``recurse``, which walks
    a child with the same callbacks.

    Parameters
    ----------
    value : Any
        The params node to walk.
    on_mapping : ParamsCallback, optional
        Handles a ``dict`` that is not a reference. Defaults to a copy with every
        value walked and the keys kept.
    on_sequence : ParamsCallback, optional
        Handles a ``list``. Defaults to a copy with every item walked.
    on_leaf : ParamsCallback, optional
        Handles any other value. Defaults to returning it unchanged.
    on_ref : ParamsCallback, optional
        Handles a ``{component, params}`` reference. Without it, a reference is
        handled by ``on_mapping`` like any other dict.

    Returns
    -------
    Any
        What the callback for the node returned.
    """

    def recurse(child: Any) -> Any:
        return map_params(
            child,
            on_mapping=on_mapping,
            on_sequence=on_sequence,
            on_leaf=on_leaf,
            on_ref=on_ref,
        )

    if on_ref is not None and is_component_ref(value):
        return on_ref(value, recurse)
    if isinstance(value, dict):
        return (_copy_mapping if on_mapping is None else on_mapping)(value, recurse)
    if isinstance(value, list):
        return (_copy_sequence if on_sequence is None else on_sequence)(value, recurse)
    return (_keep_leaf if on_leaf is None else on_leaf)(value, recurse)


def resolve_component_class(registry: ComponentRegistry, name: str) -> type:
    """Return the registered class of a component name.

    The single lookup of a referenced component. Construction and setup paths
    use it directly, because their names were validated already.

    Parameters
    ----------
    registry : ComponentRegistry
        The application component registry.
    name : str
        Registered component name.

    Returns
    -------
    type
        The registered class.

    Raises
    ------
    RAGComponentNotFoundError
        If the component is not registered.
    """
    if name not in registry:
        raise RAGComponentNotFoundError(f"Component '{name}' not found in registry")
    return registry[name][REGISTRY_CLASS_KEY]


@dataclass(frozen=True)
class CoreErrorTypes:
    """The RAG exception types a factory raises for the core's errors.

    Attributes
    ----------
    not_registered : type[Exception]
        Raised when a referenced name is not in the registry.
    family : type[Exception]
        Raised when a registered class does not derive from the family its
        field or factory declares.
    field : type[Exception] | None
        Raised for any other component field error, such as a value that is
        not a reference. ``None`` leaves such an error unmapped, so it
        propagates as the core raised it.
    """

    not_registered: type[Exception]
    family: type[Exception]
    field: type[Exception] | None


@contextmanager
def core_errors_as(errors: CoreErrorTypes) -> Iterator[None]:
    """Translate the core's component errors into a factory's RAG error types.

    The family and not-registered errors are both :class:`ComponentFieldError`
    subclasses, so they are matched first and the field error last.

    Parameters
    ----------
    errors : CoreErrorTypes
        The error types of the factory that wraps the core call.

    Raises
    ------
    Exception
        The RAG error type of the core error that was raised inside the block.
    """
    try:
        yield
    except ComponentNotRegisteredError as error:
        raise errors.not_registered(str(error)) from error
    except ComponentFamilyError as error:
        raise errors.family(str(error)) from error
    except ComponentFieldError as error:
        if errors.field is None:
            raise
        raise errors.field(str(error)) from error


def resolve_rag_component_class(
    registry: ComponentRegistry,
    name: str,
    *,
    family: str,
    where: str,
    errors: CoreErrorTypes,
) -> type:
    """Resolve a registered class of a family without validating or building it.

    The lookup and the family check of :func:`validate_rag_component`, for a
    caller that needs the class before it has any params, such as a factory
    that dispatches on the class.

    Parameters
    ----------
    registry : ComponentRegistry
        The application component registry.
    name : str
        Registered component name.
    family : str
        Name of the class the component must derive from.
    where : str
        Human-readable location of the component, used in the error messages.
    errors : CoreErrorTypes
        The error types of the calling factory.

    Returns
    -------
    type
        The registered class.

    Raises
    ------
    Exception
        The factory's not-registered error, if the component is not registered,
        or its family error, if the registered class does not derive from
        *family*.
    """
    with core_errors_as(errors):
        return resolve_component_family(registry, name, family=family, where=where)


def validate_rag_component(
    registry: ComponentRegistry,
    name: str,
    params: dict[str, Any],
    *,
    family: str,
    where: str,
    errors: CoreErrorTypes,
) -> tuple[type, BaseSchema]:
    """Resolve a registered class of a family and validate its params, before any build.

    This is the one sequence every RAG construction shares ahead of building the
    class: the name is resolved, the class is checked against *family*, and the
    params are validated against its ``SCHEMA``. The lookup and the family check
    run inside :func:`core_errors_as`; a schema failure is a
    :class:`pydantic.ValidationError` and is not mapped.

    Parameters
    ----------
    registry : ComponentRegistry
        The application component registry.
    name : str
        Registered component name.
    params : dict[str, Any]
        Parameters of the component, validated against its class schema.
    family : str
        Name of the class the component must derive from.
    where : str
        Human-readable location of the component, used in the error messages.
    errors : CoreErrorTypes
        The error types of the calling factory.

    Returns
    -------
    tuple[type, BaseSchema]
        The registered class and the validated schema instance of *params*.

    Raises
    ------
    Exception
        The factory's not-registered error, if the component is not registered,
        or its family error, if the registered class does not derive from
        *family*.
    pydantic.ValidationError
        If *params* do not satisfy the component's schema.
    """
    with core_errors_as(errors):
        return validate_component(registry, name, params, family=family, where=where)


def validate_rag_component_class(
    component_class: type,
    params: dict[str, Any],
    *,
    where: str,
    errors: CoreErrorTypes,
) -> BaseSchema:
    """Validate the params of an already resolved class against its own schema.

    The class-based twin of :func:`validate_rag_component`, for a factory that
    dispatches on the class before it has any params. The class must declare its
    own ``SCHEMA``; a class without one is a :class:`ComponentSchemaError`,
    reported through the factory's field error type. A schema failure is a
    :class:`pydantic.ValidationError` and is not mapped.

    Parameters
    ----------
    component_class : type
        The registered class, already checked against its family.
    params : dict[str, Any]
        Parameters of the component, validated against its class schema.
    where : str
        Human-readable location of the component, used in the error messages.
    errors : CoreErrorTypes
        The error types of the calling factory.

    Returns
    -------
    BaseSchema
        The validated schema instance of *params*.

    Raises
    ------
    Exception
        The factory's field error, if the class does not declare its own
        ``SCHEMA`` and the factory maps field errors.
    pydantic.ValidationError
        If *params* do not satisfy the class schema.
    """
    with core_errors_as(errors):
        return validate_component_class(component_class, params, where=where)


def build_rag_component(
    registry: ComponentRegistry,
    name: str,
    params: dict[str, Any],
    *,
    family: str,
    where: str,
    errors: CoreErrorTypes,
) -> Any:
    """Build a registered component of a family, reporting failures as RAG errors.

    Delegates the whole sequence to the core :func:`build_component`, inside
    :func:`core_errors_as`.

    Parameters
    ----------
    registry : ComponentRegistry
        The application component registry.
    name : str
        Registered component name.
    params : dict[str, Any]
        Parameters of the component, validated against its class schema.
    family : str
        Name of the class the component must derive from.
    where : str
        Human-readable location of the component, used in the error messages.
    errors : CoreErrorTypes
        The error types of the calling factory.

    Returns
    -------
    Any
        The built component.

    Raises
    ------
    Exception
        The factory's not-registered error, if the component is not registered,
        or its family error, if the registered class does not derive from
        *family*.
    pydantic.ValidationError
        If *params* do not satisfy the component's schema.
    """
    with core_errors_as(errors):
        return build_component(registry, name, params, family=family, where=where)


def build_rag_component_fields(
    validated: BaseSchema,
    registry: ComponentRegistry,
    *,
    errors: CoreErrorTypes,
    exclude: frozenset[str] = frozenset(),
    builders: dict[str, ComponentBuilder] | None = None,
) -> dict[str, Any]:
    """Dump a validated schema with its component fields built, as RAG errors.

    The one step that builds the nested components of a RAG configuration: it
    delegates to :func:`build_component_fields` inside :func:`core_errors_as`.

    Parameters
    ----------
    validated : BaseSchema
        The schema instance of an already validated configuration.
    registry : ComponentRegistry
        The application component registry.
    errors : CoreErrorTypes
        The error types of the calling factory.
    exclude : frozenset[str], optional
        Schema fields the caller builds itself.
    builders : dict[str, ComponentBuilder] | None, optional
        Builder per family, as :func:`build_component_fields` takes them.

    Returns
    -------
    dict[str, Any]
        The dumped schema, with each declared component field built.

    Raises
    ------
    Exception
        The factory's error for a component the core rejected, as
        :func:`core_errors_as` maps it.
    pydantic.ValidationError
        If the params of a nested component do not satisfy its schema.
    """
    with core_errors_as(errors):
        return build_component_fields(
            validated, registry, exclude=exclude, builders=builders
        )


def component_is_subclass_of(
    registry: ComponentRegistry, name: str, base: type
) -> bool:
    """Return whether a registered component's class derives from ``base``.

    Used where a registered name selects behavior, such as composite
    bookkeeping or judged-retriever validation. An unknown name is an error
    rather than a ``False`` answer: the caller must know the component exists.

    Parameters
    ----------
    registry : ComponentRegistry
        The application component registry.
    name : str
        Registered component name.
    base : type
        Ancestor class to test for.

    Returns
    -------
    bool
        ``True`` when the registered class is a subclass of ``base``.

    Raises
    ------
    RAGComponentNotFoundError
        If the component is not registered.
    """
    return issubclass(resolve_component_class(registry, name), base)


def resolve_subclass(
    registry: ComponentRegistry, name: str, base: type, where: str
) -> type:
    """Resolve a registered component and require it to derive from ``base``.

    Used on the validation path. An unknown name and a class outside ``base``
    are both reported as :class:`RAGReferenceValidationError`, a ``ValueError``.

    Parameters
    ----------
    registry : ComponentRegistry
        The application component registry.
    name : str
        Registered component name.
    base : type
        Required ancestor class.
    where : str
        Human-readable location of the reference, used in the error messages.

    Returns
    -------
    type
        The resolved component class.

    Raises
    ------
    RAGReferenceValidationError
        If the component is not registered or its class does not derive from
        ``base``.
    """
    try:
        klass = resolve_component_class(registry, name)
    except RAGComponentNotFoundError as error:
        raise RAGReferenceValidationError(
            f"Component '{name}' at {where} is not registered."
        ) from error
    if not issubclass(klass, base):
        raise RAGReferenceValidationError(
            f"Component '{name}' at {where} must be a {base.__name__}."
        )
    return klass
