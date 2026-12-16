"""Helpers for the ``{component, params}`` reference shape used by RAG configs."""

from __future__ import annotations

from typing import Any, TypeGuard

from DashAI.back.models.RAG.RAG_constants import (
    CHILDREN_KEY,
    COMPONENT_KEY,
    PARAMS_KEY,
)

#: The key constants are defined once in ``RAG_constants``; they are re-exported
#: here for the modules that import the reference helpers from this package.
__all__ = ["CHILDREN_KEY", "COMPONENT_KEY", "PARAMS_KEY", "is_component_ref"]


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
