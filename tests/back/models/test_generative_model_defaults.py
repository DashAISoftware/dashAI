"""Every registered generative model starts from defaults its own schema accepts."""

import math

import pytest

from DashAI.back.initial_components import get_initial_components
from DashAI.back.models.base_generative_model import BaseGenerativeModel

GENERATIVE_MODELS = sorted(
    (
        component
        for component in get_initial_components()
        if isinstance(component, type)
        and issubclass(component, BaseGenerativeModel)
        and component.__module__.startswith("DashAI.")
    ),
    key=lambda component: component.__name__,
)


def _properties(cls):
    return cls.SCHEMA.model_json_schema()["properties"]


def _placeholders(cls):
    return {key: prop.get("placeholder") for key, prop in _properties(cls).items()}


def _variants(prop):
    return [*prop.get("anyOf", []), *prop.get("oneOf", [])] or [prop]


def _within_bounds(value, prop):
    if value is None:
        return any(variant.get("type") == "null" for variant in _variants(prop))
    for variant in _variants(prop):
        if "enum" in variant and value not in variant["enum"]:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            if "enum" in variant or variant.get("type") not in ("integer", "number"):
                return True
            continue
        if variant.get("type") not in (None, "integer", "number"):
            continue
        if variant.get("type") == "integer" and not float(value).is_integer():
            continue
        if value < variant.get("minimum", -math.inf):
            continue
        if value > variant.get("maximum", math.inf):
            continue
        if value <= variant.get("exclusiveMinimum", -math.inf):
            continue
        if value >= variant.get("exclusiveMaximum", math.inf):
            continue
        multiple = variant.get("multipleOf")
        if multiple and not math.isclose(value / multiple, round(value / multiple)):
            continue
        return True
    return False


def test_every_generative_model_is_covered():
    assert len(GENERATIVE_MODELS) >= 30


@pytest.mark.parametrize("cls", GENERATIVE_MODELS, ids=lambda cls: cls.__name__)
def test_schema_validates_its_own_defaults(cls):
    cls.SCHEMA.model_validate(_placeholders(cls))


@pytest.mark.parametrize("cls", GENERATIVE_MODELS, ids=lambda cls: cls.__name__)
def test_every_default_lies_within_its_bounds(cls):
    properties = _properties(cls)
    outside = {
        key: value
        for key, value in _placeholders(cls).items()
        if not _within_bounds(value, properties[key])
    }

    assert outside == {}
