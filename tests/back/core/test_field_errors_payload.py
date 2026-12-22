"""Per field payload built from a schema validation failure.

``field_errors_payload`` turns pydantic's errors into entries a client can
word in its own language: the field, a machine readable reason and its limit.
"""

import pytest
from pydantic import ValidationError

from DashAI.back.core.schema_fields import (
    BaseSchema,
    Check,
    F,
    enum_field,
    field_errors_payload,
    float_field,
    int_field,
    list_field,
    none_type,
    schema_field,
)
from DashAI.back.core.utils import MultilingualString, localize

RULE_MESSAGE = MultilingualString(
    en="Low must be below high.", es="Bajo debe ser menor que alto."
)


class LimitsSchema(BaseSchema):
    """Fields covering every reason the payload names."""

    steps: schema_field(int_field(ge=1, le=10), placeholder=1, description="steps")  # type: ignore
    width: schema_field(int_field(multiple_of=8), placeholder=8, description="w")  # type: ignore
    scale: schema_field(float_field(gt=0, lt=1), placeholder=0.5, description="s")  # type: ignore
    seed: schema_field(none_type(int_field()), placeholder=None, description="seed")  # type: ignore
    mode: schema_field(
        enum_field(["fast", "slow"]), placeholder="fast", description="mode"
    )  # type: ignore
    sizes: schema_field(
        list_field(int_field(), min_items=1, max_items=2),
        placeholder=[1],
        description="sizes",
    )  # type: ignore


class RuleSchema(BaseSchema):
    """Two fields tied by a cross field rule."""

    low: schema_field(int_field(), placeholder=1, description="low")  # type: ignore
    high: schema_field(int_field(), placeholder=2, description="high")  # type: ignore

    rules = [
        Check(
            F("low") < F("high"),
            id="low_below_high",
            targets=["low", "high"],
            message=RULE_MESSAGE,
        )
    ]


VALID = {
    "steps": 1,
    "width": 8,
    "scale": 0.5,
    "seed": None,
    "mode": "fast",
    "sizes": [1],
}


def _payload(schema_cls: type, values: dict) -> list:
    """Validate the values and return the payload of the failure.

    Parameters
    ----------
    schema_cls : type
        The schema.
    values : dict
        The values, expected to fail.

    Returns
    -------
    list
        The payload entries.
    """
    with pytest.raises(ValidationError) as raised:
        schema_cls.model_validate(values)
    return field_errors_payload(raised.value, schema_cls)


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"width": 13}, {"field": "width", "reason": "multiple_of", "limit": 8}),
        ({"steps": 0}, {"field": "steps", "reason": "ge", "limit": 1}),
        ({"steps": 11}, {"field": "steps", "reason": "le", "limit": 10}),
        ({"scale": 0}, {"field": "scale", "reason": "gt", "limit": 0}),
        ({"scale": 1}, {"field": "scale", "reason": "lt", "limit": 1}),
        ({"sizes": []}, {"field": "sizes", "reason": "min_items", "limit": 1}),
        (
            {"sizes": [1, 2, 3]},
            {"field": "sizes", "reason": "max_items", "limit": 2},
        ),
        ({"steps": 1.5}, {"field": "steps", "reason": "type", "limit": "integer"}),
        ({"scale": "x"}, {"field": "scale", "reason": "type", "limit": "number"}),
        ({"steps": None}, {"field": "steps", "reason": "required", "limit": None}),
        ({"seed": ""}, {"field": "seed", "reason": "required", "limit": None}),
        (
            {"mode": "warp"},
            {"field": "mode", "reason": "enum", "limit": ["fast", "slow"]},
        ),
    ],
)
def test_each_failure_names_its_field_reason_and_limit(changes, expected):
    assert _payload(LimitsSchema, {**VALID, **changes}) == [expected]


def test_a_missing_field_is_required():
    values = {key: value for key, value in VALID.items() if key != "steps"}

    assert _payload(LimitsSchema, values) == [
        {"field": "steps", "reason": "required", "limit": None}
    ]


def test_every_failing_field_is_listed():
    payload = _payload(LimitsSchema, {**VALID, "width": 13, "steps": 0})

    assert {entry["field"] for entry in payload} == {"width", "steps"}


def test_a_broken_rule_carries_its_localizable_message():
    payload = _payload(RuleSchema, {"low": 3, "high": 2})

    assert len(payload) == 1
    assert payload[0]["field"] == "low"
    assert payload[0]["reason"] == "rule"
    assert payload[0]["rule"]["rule_id"] == "low_below_high"
    assert payload[0]["rule"]["targets"] == ["low", "high"]
    localized = localize(payload, "es")
    assert localized[0]["rule"]["message"] == "Bajo debe ser menor que alto."


def test_without_the_schema_an_enum_failure_is_invalid():
    with pytest.raises(ValidationError) as raised:
        LimitsSchema.model_validate({**VALID, "mode": "warp"})

    assert field_errors_payload(raised.value) == [
        {"field": "mode", "reason": "invalid", "limit": None}
    ]
