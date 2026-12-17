"""Persistence signature of a retriever configuration.

A retriever's configuration mixes two kinds of parameters. Some shape what is
stored on disk and in the database (the embedding model, the vectorizer, the
BM25 weights); others only act at query time (``top_k``, the distance metric,
the retrieve-then-expand options, a composite's merge strategy). Only the first
kind may take part in the identity under which a fitted retriever is looked up,
stored and cleaned up, or tuning a query-time knob would force a re-index.

Each retriever class declares its query-time parameters in
``NON_PERSISTENT_PARAMS``. The signature of a configuration is the
configuration without those parameters, resolved recursively: a parameter
holding a ``{component, params}`` reference is replaced by the signature of
that component, using the nested component class's own declaration, and a
``children`` list is resolved the same way. A class without a declaration
(converters, similarity functions, language models) keeps all of its
parameters, because nothing is known to be query-time only.

Mappings are returned with their keys sorted at every level, while lists keep
their order. The signature is compared as JSON text by the database natural-key
lookups, so two configurations that differ only in key order must serialise
identically.
"""

from typing import Any, Dict, Final, Tuple

from DashAI.back.core.schema_fields.component_field import is_component_ref
from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.models.RAG.retrievers.ref_utils import (
    COMPONENT_KEY,
    PARAMS_KEY,
    ParamsRecurse,
    map_params,
    resolve_component_class,
)

#: Name of the class attribute listing a class's query-time parameters.
NON_PERSISTENT_ATTRIBUTE: Final[str] = "NON_PERSISTENT_PARAMS"


def _non_persistent_params(model_class: type) -> Tuple[str, ...]:
    """Return the query-time parameter names declared by *model_class*.

    The declaration is the nearest ``NON_PERSISTENT_PARAMS`` in the class's own
    body or an ancestor's. Subclasses extend their parent's tuple, so the nearest
    declaration is the complete one. Retrievers, vector databases and text
    embedding converters declare one. A component whose hierarchy declares none
    (similarity functions, language models, other converters) has no query-time
    parameters, so every one of its parameters counts toward the identity: that
    is the rule, not a fallback.

    Parameters
    ----------
    model_class : type
        Component class to inspect.

    Returns
    -------
    Tuple[str, ...]
        The nearest declared names, or an empty tuple when no class in the
        hierarchy declares any.
    """
    for klass in model_class.__mro__:
        if NON_PERSISTENT_ATTRIBUTE in klass.__dict__:
            return tuple(klass.__dict__[NON_PERSISTENT_ATTRIBUTE])
    return ()


def _value_signature(value: Any, registry: ComponentRegistry) -> Any:
    """Return the signature of a parameter value.

    References are resolved through the registry, plain mappings are sorted by
    key, lists keep their order, and every other value (tuples included) is
    returned unchanged.

    Parameters
    ----------
    value : Any
        A parameter value, possibly a reference, mapping, list or scalar.
    registry : ComponentRegistry
        Registry used to resolve nested components.

    Returns
    -------
    Any
        The signature of *value*, in the same shape it was given.

    Raises
    ------
    ValueError
        If a nested reference's ``params`` is not a dict.
    RAGComponentNotFoundError
        If a nested component is not registered.
    """

    def on_mapping(mapping: Dict[str, Any], recurse: ParamsRecurse) -> Dict[str, Any]:
        return {key: recurse(mapping[key]) for key in sorted(mapping)}

    def on_ref(reference: Dict[str, Any], recurse: ParamsRecurse) -> Dict[str, Any]:
        component = reference[COMPONENT_KEY]
        params = reference[PARAMS_KEY]
        if not isinstance(params, dict):
            raise ValueError(
                f"The parameters of component '{component}' must be a dict, "
                f"got {type(params).__name__}."
            )
        nested_class = resolve_component_class(registry, component)
        signature: Dict[str, Any] = {}
        for key in sorted(reference):
            if key == PARAMS_KEY:
                signature[key] = persistence_signature(nested_class, params, registry)
            else:
                signature[key] = recurse(reference[key])
        return signature

    return map_params(value, on_mapping=on_mapping, on_ref=on_ref)


def reference_signature(
    reference: Dict[str, Any], registry: ComponentRegistry
) -> Dict[str, Any]:
    """Return the persistence signature of a ``{component, params}`` reference.

    Parameters
    ----------
    reference : Dict[str, Any]
        Component reference, as stored in a session's parameters.
    registry : ComponentRegistry
        Registry used to resolve the component and its nested components.

    Returns
    -------
    Dict[str, Any]
        The reference with ``params`` replaced by its persistence signature.

    Raises
    ------
    ValueError
        If *reference* is not a ``{component, params}`` reference, or its
        ``params`` is not a dict.
    RAGComponentNotFoundError
        If a component is not registered.
    """
    if not is_component_ref(reference):
        raise ValueError(
            f"Expected a {{component, params}} reference, got {reference!r}."
        )
    return _value_signature(reference, registry)


def persistence_signature(
    model_class: type, params: Dict[str, Any], registry: ComponentRegistry
) -> Dict[str, Any]:
    """Return the parameters of a configuration that shape what is persisted.

    Parameters
    ----------
    model_class : type
        Class the configuration belongs to. Its ``NON_PERSISTENT_PARAMS`` are
        dropped from *params*.
    params : Dict[str, Any]
        Configuration parameters, possibly holding nested component references.
    registry : ComponentRegistry
        Registry used to resolve the classes of nested components.

    Returns
    -------
    Dict[str, Any]
        A new mapping without the query-time parameters, at every level, with
        keys sorted at every level. The input is never mutated.

    Raises
    ------
    ValueError
        If a nested reference's ``params`` is not a dict.
    RAGComponentNotFoundError
        If a nested component is not registered.
    """
    ignored = _non_persistent_params(model_class)
    return {
        key: _value_signature(params[key], registry)
        for key in sorted(params)
        if key not in ignored
    }
