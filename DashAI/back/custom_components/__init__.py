"""In-app custom component authoring.

Provides utilities to introspect extendable DashAI classes, validate
user-authored Python source, load it into a fresh namespace, and register
the resulting class into the live ComponentRegistry.
"""

from DashAI.back.custom_components.introspection import (
    describe_parent,
    get_extendable_components,
    resolve_parent_class,
)
from DashAI.back.custom_components.loader import load_user_class
from DashAI.back.custom_components.registry_bridge import (
    register_custom,
    unregister_custom,
)
from DashAI.back.custom_components.validator import (
    ValidationError,
    ValidationResult,
    validate_source,
)

__all__ = [
    "describe_parent",
    "get_extendable_components",
    "resolve_parent_class",
    "load_user_class",
    "register_custom",
    "unregister_custom",
    "ValidationError",
    "ValidationResult",
    "validate_source",
]
