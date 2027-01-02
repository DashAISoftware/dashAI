"""A converter writes a result it cannot compute as a missing value, not NaN."""

import pandas as pd
import pytest

from DashAI.back.converters.simple_converters.column_arithmetic import ColumnArithmetic
from DashAI.back.converters.simple_converters.date_features import DateFeaturesConverter
from DashAI.back.converters.simple_converters.numeric_expansion import NumericExpansion
from DashAI.back.dataloaders.classes.dashai_dataset import (
    to_dashai_dataset,
    transform_dataset_with_schema,
)

DECIMAL = {"type": "Float", "dtype": "float64"}


def _dataset(columns, types):
    return transform_dataset_with_schema(
        to_dashai_dataset(pd.DataFrame(columns)), types
    )


def _result(converter, dataset, name):
    return converter.fit(dataset).transform(dataset).arrow_table[name].to_pylist()


@pytest.mark.parametrize("operation", ["add", "subtract", "multiply", "divide"])
def test_column_arithmetic(operation):
    dataset = _dataset(
        {"a": [4.0, None, 2.0], "b": [2.0, 1.0, None]}, dict.fromkeys("ab", DECIMAL)
    )
    result = _result(ColumnArithmetic(operation=operation), dataset, f"a_{operation}_b")

    assert result[0] is not None
    assert result[1:] == [None, None]


def test_column_arithmetic_divides_by_zero():
    dataset = _dataset({"a": [4.0, 0.0], "b": [0.0, 0.0]}, dict.fromkeys("ab", DECIMAL))

    assert _result(ColumnArithmetic(operation="divide"), dataset, "a_divide_b") == [
        None,
        None,
    ]


@pytest.mark.parametrize("operation", ["log1p", "sqrt", "square"])
def test_numeric_expansion(operation):
    dataset = _dataset({"a": [4.0, None]}, {"a": DECIMAL})
    converter = NumericExpansion(operation=operation)

    assert _result(converter, dataset, f"{operation}_a")[1] is None


def test_date_features():
    types = {"d": {"type": "Date", "dtype": "string", "format": "%Y-%m-%d"}}
    dataset = _dataset({"d": ["2024-03-10", None]}, types)
    converted = DateFeaturesConverter(cyclical=True)
    table = converted.fit(dataset).transform(dataset).arrow_table
    cyclical = [name for name in table.column_names if name.endswith(("_sin", "_cos"))]

    assert cyclical
    assert {table[name].to_pylist()[1] for name in cyclical} == {None}
