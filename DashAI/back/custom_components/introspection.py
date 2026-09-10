"""Introspection of extendable base classes for the custom component editor.

The editor offers the abstract base of every component type the
ComponentRegistry knows about, so a base contributed by a plugin appears
without any change here.

Surfaces abstract methods, overridable methods, and key class attributes so
the frontend can display exactly what a user may implement.
"""

from __future__ import annotations

import inspect
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Type

from DashAI.back.custom_components.loader import MODULE_PREFIX

if TYPE_CHECKING:
    from DashAI.back.dependencies.registry.component_registry import ComponentRegistry

EXCLUDED_TYPES = frozenset({"Job", "Task", "GenerativeTask"})


def abstract_base_of(cls: Type) -> Optional[Type]:
    """Return the single ``Base*`` ancestor carrying ``TYPE``, if any.

    Mirrors ``ComponentRegistry._get_base_type`` so the editor and the
    registry always agree on what a component's base class is.
    """
    candidates = [
        ancestor
        for ancestor in cls.__mro__
        if "Base" in ancestor.__name__ and hasattr(ancestor, "TYPE")
    ]
    return candidates[0] if len(candidates) == 1 else None


def classify_origin(cls: Type) -> str:
    """Best-effort classification of a class's origin by module path."""
    module = cls.__module__ or ""
    if module.startswith(MODULE_PREFIX):
        return "custom"
    if module.startswith("DashAI."):
        return "core"
    return "plugin"


def _summary_line(cls: Type) -> str:
    """First paragraph of the class docstring, for the picker subtitle."""
    return (inspect.getdoc(cls) or "").split("\n\n")[0]


def _describe_candidate(
    cls: Type,
    component_type: str,
    is_abstract: bool,
) -> Dict[str, Any]:
    return {
        "name": cls.__name__,
        "type": component_type,
        "import_path": cls.__module__,
        "origin": classify_origin(cls),
        "is_abstract": is_abstract,
        "docstring": _summary_line(cls),
    }


def get_extendable_components(registry: "ComponentRegistry") -> List[Dict[str, Any]]:
    """List the abstract base classes a user may extend.

    Derived from the live registry rather than hardcoded, so a base
    contributed by a plugin shows up without any change here. Only the bases
    are offered: they define the contract a component must satisfy, which is
    what the author needs to see.

    Types in `EXCLUDED_TYPES` are omitted: jobs are queue-internal execution
    units, and tasks restructure app-wide component compatibility.
    """
    abstract_bases: Dict[str, Type] = {}

    for component_type, components in registry.registry.items():
        if component_type in EXCLUDED_TYPES:
            continue
        for entry in components.values():
            base = abstract_base_of(entry["class"])
            if base is not None:
                abstract_bases.setdefault(base.__name__, base)

    candidates = [
        _describe_candidate(base, base.TYPE, True) for base in abstract_bases.values()
    ]
    return sorted(candidates, key=lambda row: (row["type"], row["name"]))


def _index_parents(registry: "ComponentRegistry") -> Dict[str, Type]:
    """Map every extendable class name to its class object."""
    index: Dict[str, Type] = {}
    for component_type, components in registry.registry.items():
        if component_type in EXCLUDED_TYPES:
            continue
        for entry in components.values():
            cls = entry["class"]
            index[cls.__name__] = cls
            base = abstract_base_of(cls)
            if base is not None:
                index.setdefault(base.__name__, base)
    return index


def resolve_parent_class(name: str, registry: "ComponentRegistry") -> Type:
    """Look up an extendable class by name.

    Raises
    ------
    ValueError
        If the name is unknown to the registry, or names a class whose type
        the editor refuses to extend.
    """
    parent = _index_parents(registry).get(name)
    if parent is not None:
        return parent

    if _is_registered_anywhere(name, registry):
        raise ValueError(f"Components of this type cannot be extended: '{name}'.")

    raise ValueError(f"Parent class '{name}' is not supported.")


def _is_registered_anywhere(name: str, registry: "ComponentRegistry") -> bool:
    return any(name in components for components in registry.registry.values())


def _format_signature(method: Any) -> str:
    try:
        return str(inspect.signature(method))
    except (TypeError, ValueError):
        return "(...)"


def _collect_abstract_methods(base_cls: Type) -> List[Dict[str, Any]]:
    abstract_names = getattr(base_cls, "__abstractmethods__", frozenset())
    methods = []
    for name in sorted(abstract_names):
        method = getattr(base_cls, name, None)
        if method is None:
            continue
        methods.append(
            {
                "name": name,
                "signature": _format_signature(method),
                "docstring": inspect.getdoc(method) or "",
            }
        )
    return methods


def _collect_class_attrs(base_cls: Type) -> List[Dict[str, Any]]:
    """Return the UI-facing class attributes users typically override."""
    candidate_names = [
        "DISPLAY_NAME",
        "DESCRIPTION",
        "SHORT_DESCRIPTION",
        "CATEGORY",
        "COLOR",
        "ICON",
        "IMAGE_PREVIEW",
    ]
    attrs: List[Dict[str, Any]] = []
    for attr in candidate_names:
        if not hasattr(base_cls, attr):
            continue
        default = getattr(base_cls, attr)
        attrs.append(
            {
                "name": attr,
                "type": type(default).__name__,
                "default": default
                if isinstance(default, (str, int, float, bool))
                else str(default),
            }
        )
    return attrs


def _suggested_child_name(parent_name: str) -> str:
    """Name for the generated subclass.

    Abstract bases lose their ``Base`` prefix (``BaseModel`` -> ``MyModel``);
    concrete parents keep their name (``RandomForest`` -> ``MyRandomForest``).
    """
    return f"My{parent_name.removeprefix('Base')}"


def _build_skeleton(parent_name: str, parent_cls: Type, type_value: str) -> str:
    """Render a minimal compileable scaffold the user can fill in.

    An abstract parent gets a stub per abstract method, since those must be
    implemented for the class to instantiate. A concrete parent already
    implements everything, so the body is left empty and the frontend offers
    its overridable methods for insertion on demand.
    """
    class_name = _suggested_child_name(parent_name)
    lines = [
        f"from {parent_cls.__module__} import {parent_name}",
        "",
        "",
        f"class {class_name}({parent_name}):",
        f'    """Custom {type_value} component."""',
        "",
        f'    DISPLAY_NAME = "{class_name}"',
        '    DESCRIPTION = "Describe what this component does."',
        "",
    ]
    for name in sorted(getattr(parent_cls, "__abstractmethods__", frozenset())):
        lines.extend(_build_abstract_stub(name, parent_cls))
    return "\n".join(lines)


_REGISTRATION_TIME_DEFAULTS = {"get_metadata": "{}"}


def _unwrap_member(parent_cls: Type, name: str) -> tuple[Optional[str], Any]:
    """Find a method along the MRO as it was declared.

    Returns the decorator needed to preserve its binding and the underlying
    function. Looking at the raw descriptor matters for classmethods: reading
    one off the class yields a bound method whose signature has already lost
    its `cls` parameter, which would produce an uncallable stub.
    """
    for klass in parent_cls.__mro__:
        member = vars(klass).get(name)
        if member is None:
            continue
        if isinstance(member, classmethod):
            return "@classmethod", member.__func__
        if isinstance(member, staticmethod):
            return "@staticmethod", member.__func__
        return None, member
    return None, getattr(parent_cls, name, None)


def _build_abstract_stub(name: str, parent_cls: Type) -> List[str]:
    """Render the stub for one abstract method the user must implement."""
    decorator, method = _unwrap_member(parent_cls, name)
    sig = _format_signature(method) if method is not None else "(self)"

    lines: List[str] = []
    if decorator is not None:
        lines.append(f"    {decorator}")
    lines.append(f"    def {name}{sig}:")
    lines.append(f'        """TODO: implement {name}."""')

    default = _REGISTRATION_TIME_DEFAULTS.get(name)
    if default is None:
        lines.append("        raise NotImplementedError")
    else:
        lines.append(f"        return {default}")
    lines.append("")
    return lines


def _plain_signature(method: Any) -> Optional[inspect.Signature]:
    """Signature with annotations stripped.

    Generated stubs drop annotations so the user's source never needs an
    import purely to satisfy a type hint it did not write.
    """
    try:
        sig = inspect.signature(method)
    except (TypeError, ValueError):
        return None
    params = [
        p.replace(annotation=inspect.Parameter.empty) for p in sig.parameters.values()
    ]
    return sig.replace(parameters=params, return_annotation=inspect.Signature.empty)


def _forwarded_args(sig: inspect.Signature) -> str:
    """Render the argument list that forwards a call on to ``super()``."""
    parts: List[str] = []
    for param in sig.parameters.values():
        if param.name == "self":
            continue
        if param.kind is inspect.Parameter.VAR_POSITIONAL:
            parts.append(f"*{param.name}")
        elif param.kind is inspect.Parameter.VAR_KEYWORD:
            parts.append(f"**{param.name}")
        elif param.kind is inspect.Parameter.KEYWORD_ONLY:
            parts.append(f"{param.name}={param.name}")
        else:
            parts.append(param.name)
    return ", ".join(parts)


def _collect_overridable_methods(parent_cls: Type) -> List[Dict[str, Any]]:
    """Public methods a subclass may usefully override, nearest ancestor first.

    Walks the MRO down to (but not including) `ConfigObject` and `object`:
    those hold framework plumbing such as `get_schema`, which a user should
    configure through `SCHEMA` rather than reimplement.

    Abstract methods are left out. They already appear as required stubs in
    the skeleton, and delegating one to `super()` would call the very
    `raise NotImplementedError` the author is supposed to replace.
    """
    stop_at = {"object", "ABC", "ConfigObject"}
    abstract = set(getattr(parent_cls, "__abstractmethods__", frozenset()))
    seen: Dict[str, Dict[str, Any]] = {}

    for klass in parent_cls.__mro__:
        if klass.__name__ in stop_at:
            continue
        for name, member in vars(klass).items():
            if name.startswith("_") or name in seen or name in abstract:
                continue
            func = (
                member.__func__
                if isinstance(member, (classmethod, staticmethod))
                else member
            )
            if not callable(func):
                continue
            sig = _plain_signature(func)
            if sig is None:
                continue
            seen[name] = {
                "name": name,
                "signature": str(sig),
                "docstring": inspect.getdoc(func) or "",
                "defined_in": klass.__name__,
                "stub": _build_override_stub(name, sig),
            }

    return sorted(seen.values(), key=lambda row: row["name"])


def _build_override_stub(name: str, sig: inspect.Signature) -> str:
    """Render a method body that delegates straight to the parent."""
    return "\n".join(
        [
            f"    def {name}{sig}:",
            f'        """Override of {name}."""',
            f"        return super().{name}({_forwarded_args(sig)})",
        ]
    )


def describe_parent(name: str, registry: "ComponentRegistry") -> Dict[str, Any]:
    """Describe an extendable class: methods, attrs, and a starter skeleton."""
    parent_cls = resolve_parent_class(name, registry)
    base = abstract_base_of(parent_cls)
    is_abstract = base is parent_cls
    type_value = getattr(parent_cls, "TYPE", "")

    return {
        "name": name,
        "type": type_value,
        "import_path": parent_cls.__module__,
        "origin": classify_origin(parent_cls),
        "is_abstract": is_abstract,
        "docstring": inspect.getdoc(parent_cls) or "",
        "abstract_methods": _collect_abstract_methods(parent_cls),
        "overridable_methods": _collect_overridable_methods(parent_cls),
        "class_attributes": _collect_class_attrs(parent_cls),
        "skeleton": _build_skeleton(name, parent_cls, type_value),
    }
