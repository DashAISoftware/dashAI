"""A value takes the type its schema field declares, and only the type."""

import pytest

from DashAI.back.core.schema_fields import (
    BaseSchema,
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
