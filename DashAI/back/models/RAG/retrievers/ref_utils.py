"""Helpers for the ``{component, params}`` reference shape used by RAG configs.

Every lookup of a referenced component by name goes through
:func:`resolve_component_class` (construction, unknown names are a missing
component) or :func:`resolve_subclass` (validation, unknown names and misplaced
components are reference errors that the services report as ``ValueError``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, TypeGuard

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
    from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever

#: Registry entry field holding the registered class of a component.
REGISTRY_CLASS_KEY = "class"

#: The key constants are defined once in ``RAG_constants``; they are re-exported
#: here for the modules that import the reference helpers from this package.
__all__ = [
    "CHILDREN_KEY",
    "COMPONENT_KEY",
    "PARAMS_KEY",
    "component_is_subclass_of",
    "is_component_ref",
    "resolve_component_class",
    "resolve_subclass",
]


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


def resolve_component_class(
    registry: ComponentRegistry, name: str
) -> type[BaseRetriever]:
    """Return the registered retriever class of a component name.

    Used on the construction path, where the names were validated already.

    Parameters
    ----------
    registry : ComponentRegistry
        The application component registry.
    name : str
        Registered component name.

    Returns
    -------
    type[BaseRetriever]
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
    if name not in registry:
        raise RAGReferenceValidationError(
            f"Component '{name}' at {where} is not registered."
        )
    klass = registry[name][REGISTRY_CLASS_KEY]
    if not issubclass(klass, base):
        raise RAGReferenceValidationError(
            f"Component '{name}' at {where} must be a {base.__name__}."
        )
    return klass
