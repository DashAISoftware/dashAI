"""``none_type(none_label=)`` and ``labeled`` branches of ``union_type``."""

import pytest
from pydantic import ValidationError

from DashAI.back.core.schema_fields import (
    NONE_LABEL_KEY,
    BaseSchema,
    enum_field,
    float_field,
    int_field,
    labeled,
    literal_field,
    none_type,
    schema_field,
    union_type,
)
from DashAI.back.core.schema_fields.base_schema import replace_defs_in_schema
from DashAI.back.core.utils import MultilingualString, localize

COUNT = MultilingualString(en="Number of components", es="Número de componentes")
FRACTION = MultilingualString(en="Fraction of the variance", es="Fracción")
ALL = MultilingualString(en="All the components", es="Todas las componentes")


class _Schema(BaseSchema):
    n_components: schema_field(
        none_type(
            union_type(
                labeled(int_field(ge=1), COUNT),
                labeled(float_field(gt=0.0, lt=1.0), FRACTION),
                enum_field(["mle"], labels={"mle": "Guessed"}),
            ),
            none_label=ALL,
        ),
        placeholder=2,
        description="How many components.",
    )  # type: ignore
    depth: schema_field(
        none_type(int_field(ge=1), none_label="No limit"),
        placeholder=None,
        description="Depth.",
    )  # type: ignore
    plain: schema_field(
        none_type(int_field(ge=1)),
        placeholder=None,
        description="Unlabelled.",
    )  # type: ignore


def _schema():
    return replace_defs_in_schema(_Schema.model_json_schema())


def test_the_none_label_lands_on_the_field_and_stays_multilingual():
    properties = _schema()["properties"]
    assert properties["n_components"][NONE_LABEL_KEY] is ALL
    # A plain string is wrapped, so every label localizes the same way.
    assert properties["depth"][NONE_LABEL_KEY].en == "No limit"


def test_without_a_none_label_the_schema_is_unchanged():
    assert NONE_LABEL_KEY not in _schema()["properties"]["plain"]


def test_each_labelled_branch_carries_its_title():
    branches = _schema()["properties"]["n_components"]["anyOf"]
    assert [b.get("type") for b in branches] == [
        "integer",
        "number",
        "string",
        "null",
    ]
    assert branches[0]["title"] is COUNT
    assert branches[0]["minimum"] == 1
    assert branches[1]["title"] is FRACTION
    assert branches[1]["exclusiveMaximum"] == 1.0
    assert "title" not in branches[2]
    assert branches[2]["enum"] == ["mle"]


def test_localize_turns_the_labels_into_the_readers_language():
    field = localize(_schema(), "es")["properties"]["n_components"]
    assert field[NONE_LABEL_KEY] == "Todas las componentes"
    assert field["anyOf"][0]["title"] == "Número de componentes"


@pytest.mark.parametrize("value", [None, 3, 0.5, "mle"])
def test_validation_is_unchanged(value):
    assert _Schema(n_components=value, depth=None, plain=None).n_components == value


@pytest.mark.parametrize("value", [0, 1.5, "auto"])
def test_values_no_branch_accepts_are_still_refused(value):
    with pytest.raises(ValidationError):
        _Schema(n_components=value, depth=None, plain=None)


def test_a_union_needs_two_members():
    with pytest.raises(TypeError):
        union_type(int_field())


class _Whitening(BaseSchema):
    whiten: schema_field(
        union_type(
            enum_field(["unit-variance"], labels={"unit-variance": "Unit"}),
            labeled(literal_field(False), "No whitening"),
        ),
        placeholder="unit-variance",
        description="How to whiten.",
    )  # type: ignore


def test_a_literal_branch_is_one_named_value():
    branch = replace_defs_in_schema(_Whitening.model_json_schema())["properties"][
        "whiten"
    ]["anyOf"][1]
    assert branch["const"] is False
    assert branch["title"].en == "No whitening"
    assert _Whitening(whiten=False).whiten is False


@pytest.mark.parametrize("value", [True, None, "other"])
def test_a_literal_branch_refuses_every_other_value(value):
    with pytest.raises(ValidationError):
        _Whitening(whiten=value)
