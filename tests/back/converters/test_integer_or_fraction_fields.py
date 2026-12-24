"""Converter parameters that take an integer or a decimal.

In these fields the library reads the integer ``1`` and the decimal ``1.0``
differently, and a browser sends ``1`` for both. Nothing tells them apart, so
``1`` is always the integer, which is the reading that works in every one.
"""

import pandas as pd
import pytest
from pydantic import ValidationError

from DashAI.back.converters.drop_source_columns import split_converter_params
from DashAI.back.converters.scikit_learn.generic_univariate_select import (
    GenericUnivariateSelect,
)
from DashAI.back.converters.scikit_learn.one_hot_encoder import OneHotEncoder
from DashAI.back.converters.scikit_learn.ordinal_encoder import OrdinalEncoder
from DashAI.back.converters.scikit_learn.pca import PCA
from DashAI.back.converters.scikit_learn.simple_imputer import SimpleImputer
from DashAI.back.core.schema_fields.utils import schema_placeholder_defaults
from DashAI.back.dataloaders.classes.dashai_dataset import (
    to_dashai_dataset,
    transform_dataset_with_schema,
)
from DashAI.back.dependencies.registry import ComponentRegistry
from DashAI.back.initial_components import get_initial_components
from DashAI.back.preprocessing.column_ref import ConverterStep, RawColumnRef
from DashAI.back.preprocessing.structure import infer_structure
from tests.back.javascript_json import through_javascript

# Each field with the columns to fit on and the parameters that make it count.
INTEGER_OR_FRACTION = {
    (PCA, "n_components"): (["height", "weight"], {}),
    (OneHotEncoder, "min_frequency"): (["city"], {}),
    (OrdinalEncoder, "min_frequency"): (["city"], {}),
    (GenericUnivariateSelect, "param"): (["height", "weight"], {"mode": "k_best"}),
    (SimpleImputer, "fill_value"): (["children"], {"strategy": "constant"}),
}
FIELDS = [
    pytest.param(*key, *value, id=f"{key[0].__name__}.{key[1]}")
    for key, value in INTEGER_OR_FRACTION.items()
]
ENCODERS = [OneHotEncoder, OrdinalEncoder]


@pytest.fixture(scope="module", name="dataset")
def _dataset():
    frame = pd.DataFrame(
        {
            "city": ["a"] * 6 + ["b"] * 3 + ["c"],
            "height": [1.7, 1.8, 1.6, 1.75, 1.65, 1.9, 1.5, 1.55, 1.85, 1.6],
            "weight": [70.0, 82.5, 55.0, 71.5, 64.0, 95.0, 48.0, 52.0, 88.0, 60.0],
            "children": [0, 1, 2, 0, 3, 1, 0, 2, 1, 0],
            "label": ["yes", "no"] * 5,
        }
    )
    types = {
        "city": {"type": "Categorical", "dtype": "string"},
        "height": {"type": "Float", "dtype": "float64"},
        "weight": {"type": "Float", "dtype": "float64"},
        "children": {"type": "Integer", "dtype": "int64"},
        "label": {"type": "Categorical", "dtype": "string"},
    }
    return transform_dataset_with_schema(to_dashai_dataset(frame), types)


def _params(converter_class, **chosen):
    """What the form sends: the defaults with the chosen values over them."""
    return through_javascript(
        {**schema_placeholder_defaults(converter_class), **chosen}
    )


def _fitted(converter_class, dataset, columns, params):
    converter = converter_class(**split_converter_params(params)[0])
    return converter.fit(
        dataset.select_columns(columns), dataset.select_columns(["label"])
    )


def test_these_are_all_the_converter_fields_that_take_both():
    registry = ComponentRegistry(initial_components=get_initial_components())
    found = set()
    for entry in registry.get_components_by_types(select="Converter"):
        for name, field in entry["schema"].get("properties", {}).items():
            types = {branch.get("type") for branch in field.get("anyOf", [])}
            if {"integer", "number"} <= types:
                found.add((entry["name"], name))

    assert found == {(cls.__name__, name) for cls, name in INTEGER_OR_FRACTION}


@pytest.mark.parametrize(("converter_class", "field", "columns", "others"), FIELDS)
def test_one_is_the_integer(converter_class, field, columns, others, dataset):
    params = _params(converter_class, **{field: 1.0}, **others)

    checked = getattr(converter_class.SCHEMA.model_validate(params), field)
    fitted = _fitted(converter_class, dataset, columns, params)

    assert (type(checked), checked) == (int, 1)
    assert (type(getattr(fitted, field)), getattr(fitted, field)) == (int, 1)


@pytest.mark.parametrize("converter_class", ENCODERS)
@pytest.mark.parametrize(
    ("min_frequency", "infrequent"),
    [(1, None), (2, ["c"]), (4, ["b", "c"]), (0.2, ["c"]), (0.999, ["a", "b", "c"])],
)
def test_min_frequency_takes_a_count_or_a_fraction(
    converter_class, min_frequency, infrequent, dataset
):
    params = _params(converter_class, min_frequency=min_frequency)

    checked = converter_class.SCHEMA.model_validate(params).min_frequency
    fitted = _fitted(converter_class, dataset, ["city"], params)

    assert (type(checked), checked) == (type(min_frequency), min_frequency)
    (categories,) = fitted.infrequent_categories_
    assert (None if categories is None else list(categories)) == infrequent


@pytest.mark.parametrize("converter_class", ENCODERS)
@pytest.mark.parametrize("min_frequency", [0, 0.0, -1, -0.1, 1.5])
def test_min_frequency_refuses_what_is_outside_its_limits(
    converter_class, min_frequency
):
    params = {
        **schema_placeholder_defaults(converter_class),
        "min_frequency": min_frequency,
    }

    with pytest.raises(ValidationError, match="min_frequency"):
        converter_class.SCHEMA.model_validate(params)


@pytest.mark.parametrize("converter_class", ENCODERS)
def test_a_step_stored_with_zero_still_groups_nothing(converter_class, dataset):
    """The old limits took 0, and a job builds the converter without the schema."""
    params = _params(converter_class, min_frequency=0)

    fitted = _fitted(converter_class, dataset, ["city"], params)

    assert fitted.infrequent_categories_ == [None]


@pytest.mark.parametrize("converter_class", ENCODERS)
def test_a_session_refuses_a_min_frequency_of_zero(converter_class, dataset):
    def error_of(min_frequency):
        result = infer_structure(
            dataset_types=dataset.types,
            candidates=["city"],
            target=["label"],
            steps=[
                ConverterStep(
                    converter=converter_class.__name__,
                    params={"min_frequency": min_frequency},
                    scope=[RawColumnRef(name="city")],
                )
            ],
            component_registry={converter_class.__name__: {"class": converter_class}},
        )
        return result.steps[0].error

    assert error_of(1) is None
    assert error_of(0).code == "invalid_params"
