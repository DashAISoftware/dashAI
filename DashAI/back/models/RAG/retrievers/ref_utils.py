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
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Callable, TypeGuard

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
    from DashAI.back.dependencies.registry.component_registry import (
        ComponentRegistry,
    )

#: Registry entry field holding the registered class of a component.
REGISTRY_CLASS_KEY = "class"

#: The key constants are defined once in ``RAG_constants``; they are re-exported
#: here for the modules that import the reference helpers from this package.
__all__ = [
    "CHILDREN_KEY",
    "COMPONENT_KEY",
    "PARAMS_KEY",
    "ParamsRecurse",
    "component_is_subclass_of",
    "is_component_ref",
    "map_params",
    "resolve_component_class",
    "resolve_subclass",
]

#: Continuation a :func:`map_params` callback calls to walk a child value.
ParamsRecurse = Callable[[Any], Any]

#: Callback handling one node of a params tree; it receives the node and the
#: continuation that walks its children with the same callbacks.
ParamsCallback = Callable[[Any, ParamsRecurse], Any]


def is_component_ref(value: Any) -> TypeGuard[dict[str, Any]]:
    """Return whether ``value`` is a ``{component, params}`` reference dict.

    Parameters
    ----------
    value : Any
        Candidate configuration value.

    Returns
    -------
    bool
        ``True`` when ``value`` is a dict carrying a string ``component`` and a
        ``params`` entry.
    """
    return (
        isinstance(value, dict)
        and COMPONENT_KEY in value
        and PARAMS_KEY in value
        and isinstance(value.get(COMPONENT_KEY), str)
    )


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
