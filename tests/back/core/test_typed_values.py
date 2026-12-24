"""A value takes the type its schema field declares, and only the type."""

import pytest
from pydantic import AfterValidator, BeforeValidator, StringConstraints
from pydantic_core import core_schema
from typing_extensions import Annotated

from DashAI.back.core.schema_fields import (
    BaseSchema,
    bool_field,
    enum_field,
    float_field,
    int_field,
    list_field,
    none_type,
    schema_field,
    search_space,
    union_type,
)
from DashAI.back.core.schema_fields.typed_values import typed_value


def _never(value):
    raise AssertionError("the conversion ran a function of the field")


class _Percentage(float):
    """A type that carries its own transformation."""

    @classmethod
    def __get_pydantic_core_schema__(cls, source, handler):
        return core_schema.no_info_after_validator_function(
            lambda value: value / 100, core_schema.float_schema()
        )


class _TransformingSchema(BaseSchema):
    """Fields as a plugin may declare them."""

    after: schema_field(  # type: ignore
        Annotated[float_field(ge=0.0, le=100.0), AfterValidator(_never)],
        100.0,
        description="",
    )
    before: schema_field(  # type: ignore
        Annotated[float_field(), BeforeValidator(_never)], 100.0, description=""
    )
    either: schema_field(  # type: ignore
        none_type(
            union_type(
                Annotated[float_field(), AfterValidator(_never)], enum_field(["all"])
            )
        ),
        100.0,
        description="",
    )
    listed: schema_field(  # type: ignore
        list_field(none_type(Annotated[float_field(), AfterValidator(_never)])),
        [100.0],
        description="",
    )
    own_type: schema_field(_Percentage, 100.0, description="")  # type: ignore
    text: schema_field(  # type: ignore
        Annotated[str, StringConstraints(to_lower=True)], "a", description=""
    )


class _Schema(BaseSchema):
    decimal: schema_field(float_field(ge=0.0), 1.0, description="")  # type: ignore
    whole: schema_field(int_field(ge=2), 2, description="")  # type: ignore
    either: schema_field(  # type: ignore
        union_type(int_field(ge=1), float_field(gt=0.0, le=1.0)), 1, description=""
    )
    decimals: schema_field(  # type: ignore
        list_field(float_field(), min_items=1), [1.0], description=""
    )
    searched: search_space(  # type: ignore
        none_type(union_type(float_field(gt=0.0, le=1.0), enum_field(["sqrt"]))),
        fixed=1.0,
        description="",
    )
    flag: schema_field(bool_field(), True, description="")  # type: ignore


@pytest.mark.parametrize(
    ("name", "value", "expected"),
    [
        ("after", 50, 50.0),
        ("after", 500, 500),
        ("before", 50, 50.0),
        ("either", 50, 50.0),
        ("either", "all", "all"),
        ("listed", [50, None], [50.0, None]),
        ("own_type", 50, 50),
        ("own_type", "50", "50"),
        ("text", "ABC", "ABC"),
    ],
)
def test_the_functions_of_a_field_do_not_change_its_value(name, value, expected):
    assert repr(typed_value(_TransformingSchema, name, value)) == repr(expected)


@pytest.mark.parametrize(
    ("name", "value", "expected"),
    [
        ("decimal", 1, 1.0),
        ("decimal", None, None),
        ("decimal", -1, -1),
        ("whole", 3.0, 3),
        ("whole", 0.5, 0.5),
        ("whole", 1, 1),
        # Nothing tells a count from a fraction: the type sent is kept.
        ("either", 1, 1),
        ("either", 1.0, 1.0),
        ("decimals", [1, 2.5], [1.0, 2.5]),
        ("searched", 1, 1.0),
        ("searched", "sqrt", "sqrt"),
        ("searched", "log2", "log2"),
        # Text that reads as the declared type is converted too.
        ("decimal", "0.5", 0.5),
        ("whole", "3", 3),
        ("whole", "3.5", "3.5"),
        ("searched", "0.5", 0.5),
        ("flag", "false", False),
        ("flag", "maybe", "maybe"),
        (
            "searched",
            {"optimize": False, "fixed_value": 1},
            {"optimize": False, "fixed_value": 1.0},
        ),
        ("undeclared", 1, 1),
    ],
)
def test_a_value_takes_the_declared_type(name, value, expected):
    assert repr(typed_value(_Schema, name, value)) == repr(expected)


def test_a_search_envelope_is_typed_value_by_value_without_changing_it():
    envelope = {
        "optimize": True,
        "fixed_value": 1,
        # Out of the field's range: kept, and the rest is typed all the same.
        "lower_bound": 0,
        "upper_bound": 1,
        "choices": [None, 1, "sqrt"],
    }
    given = {"properties": dict(envelope)}

    typed = typed_value(_Schema, "searched", given)

    assert repr(typed["properties"]) == repr(
        {
            "optimize": True,
            "fixed_value": 1.0,
            "lower_bound": 0,
            "upper_bound": 1.0,
            "choices": [None, 1.0, "sqrt"],
        }
    )
    assert repr(given["properties"]) == repr(envelope)
