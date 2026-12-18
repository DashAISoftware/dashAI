"""Tests for ``build_component_fields``, the declaration-driven component builder.

The function builds only the component fields a schema declares, validates each
reference against its class schema, lets a caller exclude fields, and lets a
caller build a family itself. Fill-object behaviour is covered elsewhere.
"""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from DashAI.back.core.schema_fields import (
    BaseSchema,
    component_field,
    int_field,
    list_field,
    none_type,
    schema_field,
)
from DashAI.back.core.schema_fields.utils import (
    ComponentFamilyError,
    ComponentFieldError,
    ComponentNotRegisteredError,
    ComponentSchemaError,
    build_component,
    build_component_fields,
    resolve_component_family,
    validate_component,
    validate_component_class,
)


class _EmptySchema(BaseSchema):
    """Schema of the stub components, which declare no parameters."""


class _ContextSchema(BaseSchema):
    """Schema with one required parameter that rejects non-positive values."""

    context_window: schema_field(
        int_field(gt=0),
        placeholder=2048,
        description="Context window of the stub component.",
    )  # type: ignore


class _Family:
    """Base class the nested components of the tests derive from."""


class _Member(_Family):
    """Family member that records how it was constructed."""

    SCHEMA = _EmptySchema
    construction_count = 0

    def __init__(self, **kwargs: Any) -> None:
        type(self).construction_count += 1
        self.kwargs = kwargs


class _ValidatedMember(_Family):
    """Family member whose parameters are checked by its schema."""

    SCHEMA = _ContextSchema

    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs


class _SchemalessMember(_Family):
    """Family member that keeps the empty base ``SCHEMA`` instead of its own."""

    SCHEMA = BaseSchema
    construction_count = 0

    def __init__(self, **kwargs: Any) -> None:
        type(self).construction_count += 1
        self.kwargs = kwargs


class _Outsider:
    """Registered component that does not belong to the family."""

    SCHEMA = _EmptySchema
    construction_count = 0

    def __init__(self, **kwargs: Any) -> None:
        type(self).construction_count += 1
        self.kwargs = kwargs


class _MemberSchema(BaseSchema):
    """Schema with one required nested member and one plain parameter."""

    member: schema_field(
        component_field(parent=_Family.__name__),
        placeholder={"component": "_Member", "params": {}},
        description="Nested member.",
    )  # type: ignore

    count: schema_field(
        int_field(),
        placeholder=1,
        description="A plain parameter.",
    )  # type: ignore


class _OptionalMemberSchema(BaseSchema):
    """Schema with one optional nested member."""

    member: schema_field(
        none_type(component_field(parent=_Family.__name__)),
        placeholder={"component": "_Member", "params": {}},
        description="Optional nested member.",
    )  # type: ignore


class _ChildrenSchema(BaseSchema):
    """Schema whose ``children`` list is not a nested component of the caller."""

    children: schema_field(
        list_field(component_field(parent=_Family.__name__)),
        placeholder=[],
        description="Children, built by the caller.",
    )  # type: ignore


def _registry() -> dict[str, Any]:
    """Minimal registry mapping component names to the classes under test."""
    return {
        "_Member": {"class": _Member},
        "_ValidatedMember": {"class": _ValidatedMember},
        "_Outsider": {"class": _Outsider},
        "_SchemalessMember": {"class": _SchemalessMember},
    }


def _member_instance(component: str = "_Member", **params: Any) -> _MemberSchema:
    """Validate a member schema holding one component reference."""
    return _MemberSchema.model_validate(
        {
            "member": {"component": component, "params": params},
            "count": 3,
        }
    )


def test_declared_component_field_is_built_and_plain_values_are_dumped():
    _Member.construction_count = 0

    built = build_component_fields(_member_instance(), _registry())

    assert isinstance(built["member"], _Member)
    assert built["member"].kwargs == {}
    assert built["count"] == 3
    assert _Member.construction_count == 1


def test_optional_field_holding_none_stays_none():
    schema = _OptionalMemberSchema.model_validate({"member": None})

    assert build_component_fields(schema, _registry()) == {"member": None}


def test_required_field_holding_none_fails_loudly():
    schema = _MemberSchema.model_construct(member=None, count=1)

    with pytest.raises(ComponentFieldError, match="'member' is required"):
        build_component_fields(schema, _registry())


def test_unregistered_component_is_reported_by_name():
    with pytest.raises(ComponentNotRegisteredError, match="_Missing"):
        build_component_fields(_member_instance("_Missing"), _registry())


def test_params_are_validated_against_the_component_schema():
    schema = _member_instance("_ValidatedMember", context_window=0)

    with pytest.raises(ValidationError):
        build_component_fields(schema, _registry())


def test_registered_component_outside_the_declared_family_is_rejected():
    _Outsider.construction_count = 0

    with pytest.raises(ComponentFamilyError, match="must be a _Family"):
        build_component_fields(_member_instance("_Outsider"), _registry())

    assert _Outsider.construction_count == 0


def test_excluded_field_is_left_out_of_the_result():
    schema = _ChildrenSchema.model_validate(
        {"children": [{"component": "_Member", "params": {}}]}
    )

    built = build_component_fields(schema, _registry(), exclude=frozenset({"children"}))

    assert built == {}


def test_list_field_that_is_not_excluded_is_rejected_rather_than_guessed():
    schema = _ChildrenSchema.model_validate(
        {"children": [{"component": "_Member", "params": {}}]}
    )

    with pytest.raises(ComponentFieldError, match="'children' of _ChildrenSchema"):
        build_component_fields(schema, _registry())


def test_family_builder_replaces_the_default_construction():
    _Member.construction_count = 0
    received: list[tuple[str, dict[str, Any]]] = []

    def build(component: str, params: dict[str, Any]) -> _Member:
        received.append((component, params))
        return _Member(source="injected")

    built = build_component_fields(
        _member_instance("_Member", tag="x"),
        _registry(),
        builders={_Family.__name__: build},
    )

    assert received == [("_Member", {"tag": "x"})]
    assert built["member"].kwargs == {"source": "injected"}
    assert _Member.construction_count == 1


def test_family_builder_result_must_belong_to_the_declared_family():
    def build(component: str, params: dict[str, Any]) -> _Outsider:
        return _Outsider()

    with pytest.raises(ComponentFamilyError, match="must be a _Family"):
        build_component_fields(
            _member_instance(), _registry(), builders={_Family.__name__: build}
        )


def test_build_component_constructs_a_registered_component_from_its_params():
    _Member.construction_count = 0

    built = build_component(
        _registry(), "_Member", {}, family=_Family.__name__, where="the test"
    )

    assert isinstance(built, _Member)
    assert _Member.construction_count == 1


def test_build_component_reports_an_unregistered_name_with_its_location():
    with pytest.raises(
        ComponentNotRegisteredError, match="_Missing' for the test is not registered"
    ):
        build_component(
            _registry(), "_Missing", {}, family=_Family.__name__, where="the test"
        )


def test_build_component_rejects_a_wrong_family_before_construction():
    _Outsider.construction_count = 0

    with pytest.raises(ComponentFamilyError, match="must be a _Family"):
        build_component(
            _registry(), "_Outsider", {}, family=_Family.__name__, where="the test"
        )

    assert _Outsider.construction_count == 0


def test_build_component_validates_params_before_construction():
    _ValidatedMember.construction_count = 0

    with pytest.raises(ValidationError):
        build_component(
            _registry(),
            "_ValidatedMember",
            {"context_window": 0},
            family=_Family.__name__,
            where="the test",
        )


def test_build_component_hands_validated_params_to_the_builder_only():
    _Member.construction_count = 0
    received: list[tuple[str, dict[str, Any]]] = []

    def build(component: str, params: dict[str, Any]) -> _Member:
        received.append((component, params))
        return _Member(source="builder")

    built = build_component(
        _registry(),
        "_Member",
        {"tag": "x"},
        family=_Family.__name__,
        where="the test",
        builder=build,
    )

    assert received == [("_Member", {"tag": "x"})]
    assert built.kwargs == {"source": "builder"}
    assert _Member.construction_count == 1


def test_build_component_rejects_a_builder_result_outside_the_family():
    def build(component: str, params: dict[str, Any]) -> _Outsider:
        return _Outsider()

    with pytest.raises(ComponentFamilyError, match="must be a _Family"):
        build_component(
            _registry(),
            "_Member",
            {},
            family=_Family.__name__,
            where="the test",
            builder=build,
        )


def test_validate_component_returns_the_class_and_the_validated_schema():
    _ValidatedMember.construction_count = 0

    component_class, validated = validate_component(
        _registry(),
        "_ValidatedMember",
        {"context_window": 3},
        family=_Family.__name__,
        where="the test",
    )

    assert component_class is _ValidatedMember
    assert isinstance(validated, _ContextSchema)
    assert validated.context_window == 3
    assert _ValidatedMember.construction_count == 0


def test_validate_component_reports_an_unregistered_name_with_its_location():
    with pytest.raises(
        ComponentNotRegisteredError, match="_Missing' for the test is not registered"
    ):
        validate_component(
            _registry(), "_Missing", {}, family=_Family.__name__, where="the test"
        )


def test_validate_component_rejects_a_wrong_family_before_validating():
    _Outsider.construction_count = 0

    with pytest.raises(ComponentFamilyError, match="must be a _Family"):
        validate_component(
            _registry(), "_Outsider", {}, family=_Family.__name__, where="the test"
        )

    assert _Outsider.construction_count == 0


def test_validate_component_rejects_invalid_params_without_constructing():
    _ValidatedMember.construction_count = 0

    with pytest.raises(ValidationError):
        validate_component(
            _registry(),
            "_ValidatedMember",
            {"context_window": 0},
            family=_Family.__name__,
            where="the test",
        )

    assert _ValidatedMember.construction_count == 0


def test_resolve_component_family_returns_the_registered_class():
    assert (
        resolve_component_family(
            _registry(), "_Member", family=_Family.__name__, where="the test"
        )
        is _Member
    )


def test_resolve_component_family_checks_the_family_without_constructing():
    _Outsider.construction_count = 0

    with pytest.raises(ComponentFamilyError, match="must be a _Family"):
        resolve_component_family(
            _registry(), "_Outsider", family=_Family.__name__, where="the test"
        )

    assert _Outsider.construction_count == 0


def test_validate_component_class_returns_the_schema_of_a_declaring_class():
    validated = validate_component_class(
        _ValidatedMember, {"context_window": 3}, where="the test"
    )

    assert isinstance(validated, _ContextSchema)
    assert validated.context_window == 3


def test_validate_component_class_rejects_a_class_without_its_own_schema():
    with pytest.raises(
        ComponentSchemaError, match="_SchemalessMember for the test does not declare"
    ):
        validate_component_class(_SchemalessMember, {}, where="the test")


def test_validate_component_rejects_a_class_without_its_own_schema():
    _SchemalessMember.construction_count = 0

    with pytest.raises(ComponentSchemaError, match="does not declare its own SCHEMA"):
        validate_component(
            _registry(),
            "_SchemalessMember",
            {},
            family=_Family.__name__,
            where="the test",
        )

    assert _SchemalessMember.construction_count == 0


def test_build_component_rejects_a_class_without_its_own_schema():
    _SchemalessMember.construction_count = 0

    with pytest.raises(ComponentSchemaError, match="does not declare its own SCHEMA"):
        build_component(
            _registry(),
            "_SchemalessMember",
            {},
            family=_Family.__name__,
            where="the test",
        )

    assert _SchemalessMember.construction_count == 0


def test_build_component_fields_rejects_a_nested_class_without_its_own_schema():
    _SchemalessMember.construction_count = 0

    with pytest.raises(ComponentSchemaError, match="'member' of _MemberSchema"):
        build_component_fields(_member_instance("_SchemalessMember"), _registry())

    assert _SchemalessMember.construction_count == 0


def test_schema_error_is_a_component_field_error():
    assert issubclass(ComponentSchemaError, ComponentFieldError)
