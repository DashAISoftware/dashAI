"""The column field: its declaration, its JSON schema and its checks."""

import pytest
from pydantic import ValidationError

from DashAI.back.core.schema_fields import (
    COLUMN_KEY,
    BaseSchema,
    ColumnSpec,
    column_field,
    column_fields,
    column_problems,
    find_column_problems,
    int_field,
    missing_columns,
    schema_field,
    with_column_values,
)
from DashAI.back.types.categorical import Categorical
from DashAI.back.types.value_types import Float, Integer


class ColumnsSchema(BaseSchema):
    labels: schema_field(
        column_field(allowed_types=(Integer, Categorical)),
        None,
        description="The labels.",
    )  # type: ignore
    color: schema_field(
        column_field(required=False, scope="any"),
        None,
        description="The colour.",
    )  # type: ignore
    size: schema_field(
        column_field(allowed_types=(Float, Integer), required=False),
        None,
        description="The size.",
    )  # type: ignore
    bins: schema_field(int_field(ge=1), 10, description="Not a column.")  # type: ignore


COLUMNS = {
    "x": {"type": "Float"},
    "y": {"type": "Float"},
    "cluster": {"type": "Integer"},
    "name": {"type": "Text"},
}


def test_column_fields_lists_only_the_column_fields_in_order():
    fields = column_fields(ColumnsSchema)

    assert list(fields) == ["labels", "color", "size"]
    assert fields["labels"] == ColumnSpec(
        allowed_types=("Integer", "Categorical"),
        required=True,
        scope="outside",
    )
    assert fields["color"] == ColumnSpec(required=False, scope="any")


def test_the_json_schema_carries_the_declaration():
    properties = ColumnsSchema.model_json_schema()["properties"]

    assert properties["labels"][COLUMN_KEY] == {
        "allowed_types": ["Integer", "Categorical"],
        "non_allowed_dtypes": [],
        "required": True,
        "scope": "outside",
    }
    assert properties["color"][COLUMN_KEY] == {
        "allowed_types": [],
        "non_allowed_dtypes": [],
        "required": False,
        "scope": "any",
    }
    assert properties["labels"]["placeholder"] is None
    assert COLUMN_KEY not in properties["bins"]


@pytest.mark.parametrize("scope", ["inside", "", None, True])
def test_a_scope_other_than_outside_or_any_is_refused(scope):
    with pytest.raises(ValueError, match="scope"):
        column_field(scope=scope)


def test_pydantic_takes_a_name_or_none_defaults_to_none_and_refuses_an_index():
    ColumnsSchema.model_validate({"labels": "cluster", "bins": 3})
    ColumnsSchema.model_validate({"labels": None, "bins": 3})
    assert ColumnsSchema.model_validate({"bins": 3}).labels is None

    with pytest.raises(ValidationError):
        ColumnsSchema.model_validate({"labels": 2, "bins": 3})


def test_an_empty_column_validates_as_none():
    validated = ColumnsSchema.model_validate({"labels": "", "color": "", "bins": 3})

    assert validated.labels is None
    assert validated.color is None


def test_with_column_values_turns_only_empty_column_fields_into_none():
    params = {"labels": "", "color": "x", "bins": 3, "other": ""}

    cleaned = with_column_values(ColumnsSchema, params)

    assert cleaned == {"labels": None, "color": "x", "bins": 3, "other": ""}
    assert params["labels"] == ""
    assert "size" not in cleaned


def test_valid_columns_have_no_problems():
    params = {"labels": "cluster", "color": "x", "size": "y"}

    assert column_problems(ColumnsSchema, params, COLUMNS, ["x"]) == []


@pytest.mark.parametrize("value", [None, ""])
def test_a_required_column_left_unset_is_a_problem(value):
    assert column_problems(ColumnsSchema, {"labels": value}, COLUMNS) == [
        "Parameter 'labels' requires a column"
    ]
    assert missing_columns(ColumnsSchema, {"labels": value}) == ["labels"]


def test_an_optional_column_may_be_left_unset():
    params = {"labels": "cluster", "color": "", "size": None}

    assert column_problems(ColumnsSchema, params, COLUMNS) == []
    assert missing_columns(ColumnsSchema, params) == []


def test_a_column_outside_the_dataset_is_a_problem():
    problems = column_problems(ColumnsSchema, {"labels": "gone"}, COLUMNS)

    assert problems == [
        "The column 'gone' of parameter 'labels' is not a column of the dataset"
    ]


def test_a_column_of_a_type_not_allowed_is_a_problem():
    problems = column_problems(
        ColumnsSchema, {"labels": "cluster", "size": "name"}, COLUMNS
    )

    assert problems == [
        "The column 'name' of parameter 'size' is Text, and the parameter takes "
        "a column of type Float, Integer"
    ]


class AxisSchema(BaseSchema):
    axis: schema_field(
        column_field(
            allowed_types=(Float, Categorical), non_allowed_dtypes=("string", "")
        ),
        None,
        description="An axis.",
    )  # type: ignore


AXIS_COLUMNS = {
    "x": {"type": "Float", "dtype": "float64"},
    "coded": {"type": "Categorical", "dtype": "int64"},
    "species": {"type": "Categorical", "dtype": "string"},
    "unnamed": {"type": "Categorical", "dtype": None},
    "untyped": {"type": "Categorical"},
}


def test_the_json_schema_carries_the_refused_dtypes():
    properties = AxisSchema.model_json_schema()["properties"]

    assert properties["axis"][COLUMN_KEY]["non_allowed_dtypes"] == ["string", ""]


@pytest.mark.parametrize("column", ["x", "coded"])
def test_a_column_of_an_allowed_dtype_is_fine(column):
    assert column_problems(AxisSchema, {"axis": column}, AXIS_COLUMNS) == []


def test_a_column_of_a_refused_dtype_is_a_problem():
    problems = find_column_problems(AxisSchema, {"axis": "species"}, AXIS_COLUMNS)

    assert [(problem.field, problem.kind) for problem in problems] == [
        ("axis", "dtype")
    ]
    assert problems[0].message == (
        "The column 'species' of parameter 'axis' is stored as 'string', which "
        "the parameter does not take"
    )


@pytest.mark.parametrize("column", ["unnamed", "untyped"])
def test_a_column_without_a_dtype_reads_as_the_empty_dtype(column):
    problems = column_problems(AxisSchema, {"axis": column}, AXIS_COLUMNS)

    assert problems == [
        f"The column {column!r} of parameter 'axis' is stored as an unnamed "
        "dtype, which the parameter does not take"
    ]


def test_a_column_in_the_scope_is_a_problem_unless_the_field_allows_it():
    params = {"labels": "cluster", "color": "cluster"}

    assert column_problems(ColumnsSchema, params, COLUMNS, ["cluster"]) == [
        "The column 'cluster' of parameter 'labels' is also among the selected columns"
    ]
    assert column_problems(ColumnsSchema, params, COLUMNS, None) == []


def test_a_document_takes_no_column():
    problems = column_problems(
        ColumnsSchema, {"labels": "cluster", "color": "x"}, {}, is_document=True
    )

    assert problems == [
        "Parameter 'labels' takes a column, and documents have no columns",
        "Parameter 'color' takes a column, and documents have no columns",
    ]


def test_each_problem_names_its_field_and_kind():
    params = {"labels": "gone", "size": "name"}

    problems = find_column_problems(ColumnsSchema, params, COLUMNS)

    assert [(problem.field, problem.kind) for problem in problems] == [
        ("labels", "absent"),
        ("size", "type"),
    ]
    assert [problem.message for problem in problems] == column_problems(
        ColumnsSchema, params, COLUMNS
    )
    assert [
        problem.kind for problem in find_column_problems(ColumnsSchema, {}, COLUMNS)
    ] == ["unset"]
