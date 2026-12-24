"""Resolution of component defaults from their schema placeholders.

``schema_field`` never sets a pydantic ``default``: every field of every
component schema is required, and ``placeholder`` is only a UI hint carried in
``json_schema_extra``.  This module is the single place that turns those
placeholders into a real params dict, so the backend can hand out complete,
ready-to-persist configurations instead of expecting the client to assemble
them.
"""

import copy
from typing import TYPE_CHECKING, Any, Dict

from DashAI.back.core.schema_fields.utils import ComponentNotRegisteredError

if TYPE_CHECKING:
    from DashAI.back.dependencies.registry import ComponentRegistry

__all__ = [
    "complete_component_params",
    "fresh_component_defaults",
    "resolve_component_defaults",
]


def resolve_component_defaults(component_name: str, registry) -> Dict[str, Any]:
    """Resolve a component's schema placeholders into a params dict.

    Recursively resolves nested component placeholders of the form
    ``{"component": ..., "params": {}}`` into
    ``{"component": ..., "params": {...}}``.  Unregistered components resolve
    to an empty dict so a stale placeholder cannot crash the caller.  A field
    declared without a placeholder has no default and is left out, rather
    than resolved to None.

    Parameters
    ----------
    component_name : str
        Name of the component whose defaults are wanted.
    registry : ComponentRegistry
        Registry used to look up the component schema.

    Returns
    -------
    dict
        The resolved parameters for ``component_name``.
    """
    if component_name not in registry:
        return {}
    schema = registry[component_name].get("schema") or {}
    params: Dict[str, Any] = {}
    for key, prop in schema.get("properties", {}).items():
        if "placeholder" not in prop:
            continue
        placeholder = prop["placeholder"]
        if isinstance(placeholder, dict) and "component" in placeholder:
            params[key] = {
                "component": placeholder["component"],
                "params": {
                    **resolve_component_defaults(placeholder["component"], registry),
                    **placeholder.get("params", {}),
                },
            }
        else:
            params[key] = placeholder
    return params


def fresh_component_defaults(
    component_name: str, registry: "ComponentRegistry"
) -> Dict[str, Any]:
    """Return a deep copy of a component's resolved schema defaults.

    Use this instead of calling :func:`resolve_component_defaults` directly
    when the result is going to be modified or stored. The shared resolver
    assigns list- and dict-valued placeholders (notably the ``children`` of a
    composite) by reference from the registry schema, so mutating its result
    would alter the schema every later session is resolved from. Unlike the
    shared resolver, an unregistered name is an error here, not an empty dict.

    Parameters
    ----------
    component_name : str
        Name of the registered component whose defaults are wanted.
    registry : ComponentRegistry
        Registry used to look up the component schema.

    Returns
    -------
    dict
        A new params dict that shares no mutable state with the registry.

    Raises
    ------
    ComponentNotRegisteredError
        If ``component_name`` is not registered.
    """
    if component_name not in registry:
        raise ComponentNotRegisteredError(
            f"Component '{component_name}' is not registered."
        )
    return copy.deepcopy(resolve_component_defaults(component_name, registry))


def complete_component_params(
    component_name: str, params: Dict[str, Any], registry: "ComponentRegistry"
) -> Dict[str, Any]:
    """Complete a component's params with its schema defaults under the caller's values.

    The merge is shallow: every key the caller sent wins at the top level, and
    every other key takes its schema default, deep-copied as in
    :func:`fresh_component_defaults`. Nested component placeholders are already
    resolved by the defaults. ``params`` itself is not modified.

    Parameters
    ----------
    component_name : str
        Name of the registered component the params belong to.
    params : dict
        The params the caller sent; they win over the schema defaults.
    registry : ComponentRegistry
        Registry used to look up the component schema.

    Returns
    -------
    dict
        A new params dict holding every schema default and every caller value.

    Raises
    ------
    ComponentNotRegisteredError
        If ``component_name`` is not registered.
    """
    return {**fresh_component_defaults(component_name, registry), **params}
