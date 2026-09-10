"""End-to-end check that every extendable type can actually be extended.

For each component type the registry knows about, generate the editor's
starter skeleton, validate it, and register the result. This is the guard
that keeps "support all components" honest: a base class whose skeleton does
not compile, or whose subclass the registry refuses, fails here.
"""

import pytest

from DashAI.back.custom_components.introspection import (
    describe_parent,
    get_extendable_components,
)
from DashAI.back.custom_components.registry_bridge import register_custom
from DashAI.back.custom_components.validator import validate_source
from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.initial_components import get_initial_components


@pytest.fixture(scope="module")
def full_registry():
    return ComponentRegistry(initial_components=get_initial_components())


@pytest.fixture(scope="module")
def candidates(full_registry):
    return get_extendable_components(full_registry)


def _one_per_type(rows):
    chosen = {}
    for row in rows:
        chosen.setdefault(row["type"], row["name"])
    return chosen


def _child_name(parent_name):
    return f"My{parent_name.removeprefix('Base')}"


def _roundtrip(parent_name, registry):
    info = describe_parent(parent_name, registry)
    child = _child_name(parent_name)

    result = validate_source(
        source=info["skeleton"],
        class_name=child,
        parent_class_name=parent_name,
        registry=registry,
    )
    assert result.ok, f"{parent_name}: {result.errors}"

    scratch = ComponentRegistry(initial_components=[])
    register_custom(result.cls, scratch, override=True)
    assert child in scratch


def test_only_abstract_bases_are_offered(candidates):
    assert candidates
    assert all(row["is_abstract"] for row in candidates)


@pytest.mark.parametrize(
    "component_type",
    [
        "Converter",
        "DataLoader",
        "DatasetSource",
        "EvaluationStrategy",
        "Explorer",
        "GlobalExplainer",
        "LocalExplainer",
        "Metric",
        "Model",
        "Optimizer",
        "Report",
        "Splitter",
        "StatisticalTest",
    ],
)
def test_skeleton_from_abstract_base_validates_and_registers(
    component_type,
    candidates,
    full_registry,
):
    parent_name = _one_per_type(candidates).get(component_type)
    assert parent_name is not None, f"no abstract base offered for {component_type}"

    _roundtrip(parent_name, full_registry)
