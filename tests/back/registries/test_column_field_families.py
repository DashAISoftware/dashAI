"""Only the component families that admit column fields may declare them.

A family says so once, on its base class, with ``COLUMN_FIELDS_ALLOWED``: the
explorers admit them, the models and the converters do not, and a family that
says nothing does not either. The registry checks it when it registers a
component, and refuses the component with the family's reason.
"""

import logging
from typing import Optional, Union

import pytest

from DashAI.back.config_object import ConfigObject
from DashAI.back.converters.base_converter import BaseConverter, BaseConverterSchema
from DashAI.back.core.schema_fields import (
    BaseSchema,
    column_field,
    int_field,
    schema_column_paths,
    schema_field,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.registry.component_registry import (
    ColumnFieldNotAllowedError,
    ComponentRegistry,
)
from DashAI.back.exploration.base_explorer import BaseExplorer, BaseExplorerSchema
from DashAI.back.initial_components import get_initial_components
from DashAI.back.models.base_model import BaseModel
from DashAI.back.plugins.utils import (
    plugin_refusals,
    register_plugin_components,
)

#: The loggers whose errors these tests read.
REGISTRY_LOGGERS = (
    "DashAI.back.dependencies.registry.component_registry",
    "DashAI.back.initial_components",
    "DashAI.back.plugins.utils",
)


@pytest.fixture
def registry_errors(caplog, monkeypatch):
    """Capture the registry's errors, even if an earlier test disabled its loggers.

    The Alembic migration tests run ``fileConfig``, which disables every
    logger that already exists, so the registry loggers are re-enabled here.
    """
    for name in REGISTRY_LOGGERS:
        monkeypatch.setattr(logging.getLogger(name), "disabled", False)
    with caplog.at_level(logging.ERROR):
        yield caplog


def _column(required: bool = True):
    return schema_field(
        column_field(required=required),
        None,
        description=MultilingualString(en="A column."),
        alias=MultilingualString(en="Column"),
    )


class _ExplorerSchema(BaseExplorerSchema):
    label_column: _column()  # type: ignore


class _ColumnExplorer(BaseExplorer):
    SCHEMA = _ExplorerSchema


class _ModelSchema(BaseSchema):
    target_col: _column()  # type: ignore


class _ColumnModel(BaseModel):
    SCHEMA = _ModelSchema


class _PlainModelSchema(BaseSchema):
    depth: schema_field(
        int_field(ge=1),
        3,
        description=MultilingualString(en="Depth."),
        alias=MultilingualString(en="Depth"),
    )  # type: ignore


class _PlainModel(BaseModel):
    SCHEMA = _PlainModelSchema


class _NestedModelSchema(BaseSchema):
    choice: schema_field(
        Union[int_field(ge=1), column_field(required=False)],
        None,
        description=MultilingualString(en="A number or a column."),
        alias=MultilingualString(en="Choice"),
    )  # type: ignore


class _NestedColumnModel(BaseModel):
    SCHEMA = _NestedModelSchema


class _ConverterSchema(BaseConverterSchema):
    key_column: _column()  # type: ignore


class _ColumnConverter(BaseConverter):
    SCHEMA = _ConverterSchema


class BaseQuietFamily(ConfigObject):
    """A family that says nothing about column fields."""

    TYPE = "QuietFamily"


class _QuietSchema(BaseSchema):
    some_column: _column(required=False)  # type: ignore


class _QuietComponent(BaseQuietFamily):
    SCHEMA = _QuietSchema


class _SelfAllowedModel(BaseModel):
    """A model that tries to admit column fields on its own."""

    SCHEMA = _ModelSchema
    COLUMN_FIELDS_ALLOWED = True


class _AllowingMixin:
    COLUMN_FIELDS_ALLOWED = True


class _MixinAllowedModel(_AllowingMixin, BaseModel):
    SCHEMA = _PlainModelSchema


def test_an_explorer_with_a_column_field_registers():
    registry = ComponentRegistry()

    registry.register_component(_ColumnExplorer)

    assert "_ColumnExplorer" in registry


def test_a_model_without_column_fields_registers():
    registry = ComponentRegistry()

    registry.register_component(_PlainModel)

    assert "_PlainModel" in registry


def test_a_model_with_a_column_field_is_refused_with_the_roles_reason():
    registry = ComponentRegistry()

    with pytest.raises(ColumnFieldNotAllowedError) as raised:
        registry.register_component(_ColumnModel)

    message = str(raised.value)
    assert "_ColumnModel (Model)" in message
    assert "'target_col'" in message
    assert "the columns are chosen with the task's roles" in message
    assert "_ColumnModel" not in registry


def test_a_column_field_nested_in_a_union_is_found():
    registry = ComponentRegistry()

    with pytest.raises(ColumnFieldNotAllowedError, match="'choice'"):
        registry.register_component(_NestedColumnModel)


def test_a_converter_with_a_column_field_is_refused():
    registry = ComponentRegistry()

    with pytest.raises(ColumnFieldNotAllowedError) as raised:
        registry.register_component(_ColumnConverter)

    message = str(raised.value)
    assert "_ColumnConverter (Converter)" in message
    assert "'key_column'" in message
    assert "Converters do not take column fields yet" in message
    assert "_ColumnConverter" not in registry


def test_a_family_that_says_nothing_does_not_admit_column_fields():
    registry = ComponentRegistry()

    with pytest.raises(ColumnFieldNotAllowedError) as raised:
        registry.register_component(_QuietComponent)

    assert "Components of type QuietFamily do not take column fields" in str(
        raised.value
    )


@pytest.mark.parametrize(
    ("component", "declarer"),
    [(_SelfAllowedModel, "_SelfAllowedModel"), (_MixinAllowedModel, "_AllowingMixin")],
)
def test_a_component_cannot_admit_column_fields_for_itself(component, declarer):
    registry = ComponentRegistry()

    with pytest.raises(ColumnFieldNotAllowedError) as raised:
        registry.register_component(component)

    message = str(raised.value)
    assert "declared by the family (BaseModel), not by a component" in message
    assert declarer in message
    assert component.__name__ not in registry


def test_the_initial_components_skip_a_refused_one_and_log_it(registry_errors):
    registry = ComponentRegistry(
        initial_components=[_PlainModel, _ColumnModel, _ColumnExplorer]
    )

    assert "_PlainModel" in registry
    assert "_ColumnExplorer" in registry
    assert "_ColumnModel" not in registry
    assert "the columns are chosen with the task's roles" in registry_errors.text


def test_every_initial_component_is_registered(registry_errors):
    components = get_initial_components()

    registry = ComponentRegistry(initial_components=components)

    registered = sum(len(family) for family in registry.registry.values())
    assert "Component not registered" not in registry_errors.text
    assert registered == len({component.__name__ for component in components})


#: Two plugins: one brings a model that takes a column, and a plain model.
DISTRIBUTIONS = {
    _PlainModel: "dashai-two-models",
    _ColumnModel: "dashai-two-models",
    _ColumnExplorer: "dashai-explorer",
}


@pytest.fixture
def two_plugins(monkeypatch):
    monkeypatch.setattr(
        "DashAI.back.plugins.utils._plugin_distributions", lambda: DISTRIBUTIONS
    )


def test_a_plugin_is_registered_whole_or_not_at_all(registry_errors, two_plugins):
    registry = ComponentRegistry()

    refused = dict(
        register_plugin_components(
            [_PlainModel, _ColumnModel, _ColumnExplorer], registry
        )
    )

    assert set(refused) == {_PlainModel, _ColumnModel}
    assert "the columns are chosen with the task's roles" in refused[_ColumnModel]
    assert refused[_PlainModel] == (
        "_PlainModel is not registered either: it belongs to the plugin "
        "dashai-two-models, and a plugin is registered whole or not at all."
    )
    assert "_PlainModel" not in registry
    assert "_ColumnModel" not in registry
    assert "_ColumnExplorer" in registry
    assert "Plugin component not registered" in registry_errors.text


def test_without_a_distribution_a_plugin_is_its_top_level_package(
    registry_errors, monkeypatch
):
    monkeypatch.setattr("DashAI.back.plugins.utils._plugin_distributions", dict)

    refusals = plugin_refusals([_PlainModel, _ColumnModel])

    # Both classes live in the tests package.
    assert set(refusals) == {_PlainModel, _ColumnModel}
    assert "plugin tests," in refusals[_PlainModel]


def test_the_initial_components_leave_out_a_refused_plugin_whole(
    registry_errors, two_plugins, monkeypatch
):
    monkeypatch.setattr(
        "DashAI.back.initial_components.get_available_plugins",
        lambda: [_PlainModel, _ColumnModel, _ColumnExplorer],
    )

    components = get_initial_components()

    assert _PlainModel not in components
    assert _ColumnModel not in components
    assert _ColumnExplorer in components
    assert "the columns are chosen with the task's roles" in registry_errors.text
    assert "_PlainModel is not registered either" in registry_errors.text


def _schema_with(prop: dict, defs: Optional[dict] = None) -> dict:
    schema = {"properties": {"p": prop, "plain": {"type": "integer"}}}
    if defs is not None:
        schema["$defs"] = defs
    return schema


@pytest.mark.parametrize(
    "schema",
    [
        _schema_with({"type": "string", "x-dashai-column": {}}),
        _schema_with({"anyOf": [{"type": "integer"}, {"x-dashai-column": {}}]}),
        _schema_with({"type": "array", "items": {"x-dashai-column": {}}}),
        _schema_with(
            {"$ref": "#/$defs/Inner"},
            {"Inner": {"properties": {"c": {"x-dashai-column": {}}}}},
        ),
        _schema_with(
            {
                "conditionalSchemas": {
                    "a": {"properties": {"c": {"x-dashai-column": {}}}}
                }
            }
        ),
    ],
)
def test_schema_column_paths_finds_a_column_field_anywhere_in_a_parameter(schema):
    assert schema_column_paths(schema) == ["p"]


def test_schema_column_paths_survives_a_reference_cycle():
    schema = _schema_with(
        {"$ref": "#/$defs/Node"},
        {"Node": {"properties": {"next": {"$ref": "#/$defs/Node"}}}},
    )

    assert schema_column_paths(schema) == []
