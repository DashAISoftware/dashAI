"""A model nested in another receives the types its own schema declares."""

import pytest
from kink import di

from DashAI.back.core.schema_fields.defaults import resolve_component_defaults
from DashAI.back.core.schema_fields.typed_values import typed_parameters
from DashAI.back.models.model_factory import ModelFactory
from tests.back.javascript_json import through_javascript

NESTED_SHAPES = {
    "reference": lambda name, params: {"component": name, "params": params},
    "form_shape": lambda name, params: {
        "component": "Parent",
        "params": {"comp": {"component": name, "params": params}},
    },
    "form_wrapper": lambda name, params: {
        "properties": {
            "component": "Parent",
            "params": {"comp": {"component": name, "params": params}},
        }
    },
}


@pytest.mark.parametrize("shape", list(NESTED_SHAPES))
@pytest.mark.parametrize(
    ("model", "field", "attribute", "nested", "parameter"),
    [
        (
            "RecursiveRegressionForecaster",
            "regressor",
            "regressor",
            "RandomForestRegression",
            "max_features",
        ),
        (
            "BagOfWordsTextClassificationModel",
            "tabular_classifier",
            "classifier",
            "BaggingClassifier",
            "max_samples",
        ),
    ],
)
def test_a_nested_component_is_typed_in_every_shape(
    shape, model, field, attribute, nested, parameter
):
    registry = di["component_registry"]
    model_class = registry[model]["class"]
    sent = through_javascript(
        {
            **resolve_component_defaults(model, registry),
            **({"season_length": 2} if field == "regressor" else {}),
            field: NESTED_SHAPES[shape](
                nested, resolve_component_defaults(nested, registry)
            ),
        }
    )

    typed = typed_parameters(model_class, sent, registry)
    inner = typed[field].get("properties", typed[field])
    inner = inner["params"].get("comp", inner)
    assert inner["component"] == nested
    assert repr(inner["params"][parameter]["fixed_value"]) == "1.0"

    built = getattr(ModelFactory(model_class, sent).model, attribute)
    assert repr(getattr(built, parameter)) == "1.0"
