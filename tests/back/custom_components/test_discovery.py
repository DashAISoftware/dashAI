"""Unit tests for registry-driven discovery of extendable parent classes."""

import pytest

from DashAI.back.custom_components.introspection import (
    EXCLUDED_TYPES,
    describe_parent,
    get_extendable_components,
    resolve_parent_class,
)
from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.job.base_job import BaseJob
from DashAI.back.metrics.base_metric import BaseMetric
from DashAI.back.models.base_model import BaseModel
from DashAI.back.statistical_tests.base_statistical_test import (
    BaseStatisticalTest,
)


class _DemoModel(BaseModel):
    DISPLAY_NAME = "Demo"

    def save(self, filename):
        pass

    def load(self, filename):
        return self

    def train(self, x_train, y_train, x_validation=None, y_validation=None):
        return self

    def predict(self, x_data):
        return []


class _DemoMetric(BaseMetric):
    @staticmethod
    def score(true_labels, probs_pred_labels):
        return 0.0


class _DemoJob(BaseJob):
    def run(self):
        return None

    def set_status_as_delivered(self):
        pass


@pytest.fixture
def registry():
    return ComponentRegistry(
        initial_components=[_DemoModel, _DemoMetric, _DemoJob],
    )


def _by_name(rows):
    return {row["name"]: row for row in rows}


def test_discovery_offers_only_abstract_bases(registry):
    rows = get_extendable_components(registry)

    assert all(row["is_abstract"] for row in rows)
    assert "_DemoModel" not in _by_name(rows)


def test_discovery_derives_a_base_from_every_registered_type(registry):
    rows = _by_name(get_extendable_components(registry))

    assert rows["BaseModel"]["is_abstract"] is True
    assert rows["BaseModel"]["type"] == "Model"
    assert rows["BaseMetric"]["is_abstract"] is True


def test_discovery_excludes_job_and_task_types(registry):
    rows = _by_name(get_extendable_components(registry))

    assert "_DemoJob" not in rows
    assert "BaseJob" not in rows
    assert frozenset({"Job", "Task", "GenerativeTask"}) == EXCLUDED_TYPES


def test_discovery_reports_import_path_of_each_parent(registry):
    rows = _by_name(get_extendable_components(registry))

    assert rows["BaseModel"]["import_path"] == "DashAI.back.models.base_model"


def test_discovery_classifies_core_origin(registry):
    rows = _by_name(get_extendable_components(registry))

    assert rows["BaseModel"]["origin"] == "core"


def test_resolve_parent_returns_registered_concrete_class(registry):
    assert resolve_parent_class("_DemoModel", registry) is _DemoModel


def test_resolve_parent_returns_abstract_base(registry):
    assert resolve_parent_class("BaseModel", registry) is BaseModel


def test_resolve_parent_rejects_excluded_type(registry):
    with pytest.raises(ValueError, match="cannot be extended"):
        resolve_parent_class("_DemoJob", registry)


def test_resolve_parent_rejects_unknown_name(registry):
    with pytest.raises(ValueError, match="not supported"):
        resolve_parent_class("NotARealClass", registry)


def test_describe_abstract_parent_stubs_every_abstract_method(registry):
    info = describe_parent("BaseModel", registry)

    assert info["is_abstract"] is True
    assert {"save", "load", "train"} <= {m["name"] for m in info["abstract_methods"]}
    assert "class MyModel(BaseModel):" in info["skeleton"]
    assert "def save" in info["skeleton"]


def test_describe_parent_imports_the_parent_from_its_own_module(registry):
    info = describe_parent("_DemoModel", registry)

    expected = f"from {_DemoModel.__module__} import _DemoModel"
    assert expected in info["skeleton"]


def test_describe_concrete_parent_leaves_the_body_empty(registry):
    info = describe_parent("_DemoModel", registry)

    assert info["is_abstract"] is False
    assert info["abstract_methods"] == []
    assert "def " not in info["skeleton"]


def test_describe_concrete_parent_lists_inherited_overridable_methods(registry):
    info = describe_parent("_DemoModel", registry)

    methods = {m["name"]: m for m in info["overridable_methods"]}
    assert {"save", "load", "train", "predict"} <= set(methods)
    assert methods["save"]["defined_in"] == "_DemoModel"


def test_overridable_method_stub_delegates_to_super(registry):
    info = describe_parent("_DemoModel", registry)

    predict = next(m for m in info["overridable_methods"] if m["name"] == "predict")
    assert "def predict(self, x_data):" in predict["stub"]
    assert "return super().predict(x_data)" in predict["stub"]


def test_overridable_methods_exclude_dunder_and_config_object_plumbing(registry):
    info = describe_parent("_DemoModel", registry)

    names = {m["name"] for m in info["overridable_methods"]}
    assert not any(name.startswith("_") for name in names)
    assert "get_schema" not in names
    assert "validate_and_transform" not in names


def test_abstract_methods_carry_signature_and_docstring(registry):
    info = describe_parent("BaseModel", registry)

    for method in info["abstract_methods"]:
        assert method["signature"].startswith("(")
        assert isinstance(method["docstring"], str)


def test_describe_parent_lists_ui_class_attributes(registry):
    info = describe_parent("BaseModel", registry)

    names = {attr["name"] for attr in info["class_attributes"]}
    assert {"DISPLAY_NAME", "DESCRIPTION"} <= names


class _DemoTest(BaseStatisticalTest):
    def run(self, scores, alpha=0.05, **kwargs):
        return None

    @classmethod
    def get_metadata(cls):
        return {}


@pytest.fixture
def test_registry():
    return ComponentRegistry(initial_components=[_DemoTest])


def test_skeleton_keeps_the_classmethod_decorator(test_registry):
    info = describe_parent("BaseStatisticalTest", test_registry)

    assert "    @classmethod\n    def get_metadata" in info["skeleton"]


def test_skeleton_does_not_raise_from_methods_called_at_registration(test_registry):
    info = describe_parent("BaseStatisticalTest", test_registry)

    metadata_stub = info["skeleton"].split("def get_metadata")[1]
    assert "return {}" in metadata_stub.split("def ")[0]
