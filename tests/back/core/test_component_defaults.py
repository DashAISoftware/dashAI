import pytest

from DashAI.back.core.schema_fields.defaults import (
    complete_component_params,
    fresh_component_defaults,
    resolve_component_defaults,
)
from DashAI.back.core.schema_fields.utils import ComponentNotRegisteredError

CHILD = "ChildComponent"
PARENT = "ParentComponent"


def _registry() -> dict:
    """Return a minimal registry: a child with flat defaults, and a parent.

    The parent holds a ``children`` list placeholder (assigned by reference by
    the shared resolver) and a nested component placeholder for ``llm``.
    """
    return {
        CHILD: {
            "schema": {
                "properties": {
                    "x": {"placeholder": 1},
                    "y": {"placeholder": 2},
                }
            }
        },
        PARENT: {
            "schema": {
                "properties": {
                    "top_k": {"placeholder": 5},
                    "children": {"placeholder": [{"component": CHILD, "params": {}}]},
                    "llm": {
                        "placeholder": {
                            "component": CHILD,
                            "params": {"x": 9},
                        }
                    },
                }
            }
        },
    }


def test_caller_value_wins_over_schema_default():
    registry = _registry()

    completed = complete_component_params(CHILD, {"x": 7}, registry)

    assert completed == {"x": 7, "y": 2}


def test_defaults_fill_every_key_the_caller_omits():
    registry = _registry()

    assert complete_component_params(CHILD, {}, registry) == {"x": 1, "y": 2}


def test_complete_does_not_modify_the_caller_params():
    registry = _registry()
    caller = {"x": 7}

    complete_component_params(CHILD, caller, registry)

    assert caller == {"x": 7}


def test_mutating_the_completed_params_never_changes_the_registry_schema():
    registry = _registry()
    before = resolve_component_defaults(PARENT, registry)

    completed = complete_component_params(PARENT, {}, registry)
    completed["children"].append({"component": CHILD, "params": {}})
    completed["llm"]["params"]["x"] = 100

    assert (
        completed["children"]
        is not registry[PARENT]["schema"]["properties"]["children"]["placeholder"]
    )
    assert resolve_component_defaults(PARENT, registry) == before
    assert registry[PARENT]["schema"]["properties"]["children"]["placeholder"] == [
        {"component": CHILD, "params": {}}
    ]
    assert registry[PARENT]["schema"]["properties"]["llm"]["placeholder"] == {
        "component": CHILD,
        "params": {"x": 9},
    }


def test_fresh_defaults_are_a_deep_copy_of_the_resolved_defaults():
    registry = _registry()

    fresh = fresh_component_defaults(PARENT, registry)
    fresh["children"].append({"component": CHILD, "params": {}})

    assert fresh == {
        **resolve_component_defaults(PARENT, registry),
        "children": [
            {"component": CHILD, "params": {}},
            {"component": CHILD, "params": {}},
        ],
    }
    assert registry[PARENT]["schema"]["properties"]["children"]["placeholder"] == [
        {"component": CHILD, "params": {}}
    ]


def test_nested_component_placeholders_are_resolved_recursively():
    registry = _registry()

    completed = complete_component_params(PARENT, {}, registry)

    assert completed["top_k"] == 5
    assert completed["llm"] == {
        "component": CHILD,
        "params": {"x": 9, "y": 2},
    }


def test_caller_nested_reference_replaces_the_placeholder_shallowly():
    registry = _registry()
    caller_llm = {"component": CHILD, "params": {}}

    completed = complete_component_params(PARENT, {"llm": caller_llm}, registry)

    assert completed["llm"] is caller_llm


def test_fresh_defaults_raise_for_an_unregistered_component():
    with pytest.raises(ComponentNotRegisteredError, match="MissingComponent"):
        fresh_component_defaults("MissingComponent", _registry())


def test_complete_raises_for_an_unregistered_component():
    with pytest.raises(ComponentNotRegisteredError, match="MissingComponent"):
        complete_component_params("MissingComponent", {"x": 1}, _registry())


def test_shared_resolver_still_returns_empty_for_unregistered_components():
    assert resolve_component_defaults("MissingComponent", _registry()) == {}
