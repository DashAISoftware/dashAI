"""The order of the categories that a user writes for the Ordinal Encoder."""

import pickle

import pandas as pd
import pytest

from DashAI.back.converters.scikit_learn.ordinal_encoder import OrdinalEncoder
from DashAI.back.core.schema_fields.utils import schema_placeholder_defaults
from DashAI.back.dataloaders.classes.dashai_dataset import (
    to_dashai_dataset,
    transform_dataset_with_schema,
)

SIZES = ["light", "heavy", "medium", "light"]
PACES = ["slow", "fast", "slow", "fast"]


def _dataset(columns, dtype="string"):
    schema = {name: {"type": "Categorical", "dtype": dtype} for name in columns}
    return transform_dataset_with_schema(
        to_dashai_dataset(pd.DataFrame(columns)), schema
    )


def _fitted(categories, dataset, **params):
    defaults = schema_placeholder_defaults(OrdinalEncoder)
    encoder = OrdinalEncoder(**{**defaults, "categories": categories, **params})
    return encoder.fit(dataset)


def _codes(categories, columns, dtype="string", **params):
    dataset = _dataset(columns, dtype)
    encoded = _fitted(categories, dataset, **params).transform(dataset).to_pandas()
    return {name: encoded[f"oe_{name}"].tolist() for name in columns}


@pytest.mark.parametrize("categories", ["auto", " Auto ", ""])
def test_auto_keeps_the_alphabetical_order(categories):
    assert _codes(categories, {"size": SIZES}) == {"size": [1, 0, 2, 1]}


@pytest.mark.parametrize(
    "categories",
    [
        "light, medium, heavy",
        "light,medium,heavy",
        "size: light, medium, heavy",
        '"size": "light", "medium", "heavy";',
    ],
)
def test_one_column_follows_the_written_order(categories):
    assert _codes(categories, {"size": SIZES}) == {"size": [0, 2, 1, 0]}


def test_each_column_follows_its_own_order():
    codes = _codes(
        "pace: slow, fast; size: light, medium, heavy",
        {"size": SIZES, "pace": PACES},
    )

    assert codes == {"size": [0, 2, 1, 0], "pace": [0, 1, 0, 1]}


def test_a_column_without_an_order_stays_alphabetical():
    codes = _codes("size: light, medium, heavy", {"size": SIZES, "pace": PACES})

    assert codes == {"size": [0, 2, 1, 0], "pace": [1, 0, 1, 0]}


def test_an_order_without_a_column_applies_to_every_column():
    codes = _codes("low, mid, high", {"a": ["high", "low"], "b": ["mid", "high"]})

    assert codes == {"a": [2, 0], "b": [1, 2]}


def test_quotes_protect_commas_colons_and_semicolons():
    values = ["b, c", "a: 1", "d;e", 'say "hi"']
    written = '"say ""hi""", "d;e", "b, c", "a: 1"'

    assert _codes(written, {"size": values}) == {"size": [2, 3, 1, 0]}


def test_numbers_follow_the_written_order():
    assert _codes("3, 1, 2", {"grade": [1, 2, 3]}, dtype="int64") == {
        "grade": [1, 2, 0]
    }


def test_a_category_that_the_column_lacks_keeps_its_place():
    assert _codes("tiny, light, medium, heavy", {"size": SIZES}) == {
        "size": [1, 3, 2, 1]
    }


@pytest.mark.parametrize(
    "params", [{}, {"handle_unknown": "use_encoded_value", "unknown_value": -1}]
)
def test_a_category_left_out_is_named_in_the_error(params):
    with pytest.raises(ValueError, match="'size' leaves out: medium") as error:
        _codes("light, heavy", {"size": SIZES}, **params)

    assert "You wrote: light, heavy" in str(error.value)


@pytest.mark.parametrize(
    ("categories", "message"),
    [
        ("weight: light, medium, heavy", "names 'weight'"),
        ("light, medium, heavy; slow, fast", "start each order with"),
        ("size: light, medium, heavy; size: light", "more than one order"),
        ("size: light, medium, heavy, light", "repeats: light"),
    ],
)
def test_an_order_that_does_not_fit_the_columns_is_explained(categories, message):
    with pytest.raises(ValueError, match=message):
        _codes(categories, {"size": SIZES, "pace": PACES})


def test_a_saved_encoder_keeps_the_order_and_refuses_new_categories():
    encoder = _fitted("3, 1, 2", _dataset({"grade": [1, 2, 3]}, "int64"))
    restored = pickle.loads(pickle.dumps(encoder))

    assert restored.categories == "3, 1, 2"
    rows = _dataset({"grade": [3, 2]}, "int64")
    assert restored.transform(rows).to_pandas()["oe_grade"].tolist() == [0, 2]
    assert restored.unseen_values(_dataset({"grade": [3, 9]}, "int64")) == {
        "grade": ["9"]
    }


def test_an_encoder_saved_before_the_written_order_still_transforms():
    dataset = _dataset({"size": SIZES})
    encoder = _fitted("auto", dataset)
    del encoder._ordered_columns
    restored = pickle.loads(pickle.dumps(encoder))

    assert restored.transform(dataset).to_pandas()["oe_size"].tolist() == [1, 0, 2, 1]
