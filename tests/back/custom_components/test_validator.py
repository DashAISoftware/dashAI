from DashAI.back.custom_components.validator import validate_source
from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.models.base_model import BaseModel

COMPLETE_MODEL_SOURCE = """
from DashAI.back.models.base_model import BaseModel


class MyCustomModel(BaseModel):
    DISPLAY_NAME = "My Custom Model"

    def save(self, filename):
        pass

    def load(self, filename):
        return self

    def train(self, x_train, y_train, x_validation=None, y_validation=None):
        return self

    def predict(self, x_data):
        return []
"""


MISSING_METHOD_SOURCE = """
from DashAI.back.models.base_model import BaseModel


class IncompleteModel(BaseModel):
    def save(self, filename):
        pass

    def load(self, filename):
        return self

    def predict(self, x_data):
        return []
"""


WRONG_BASE_SOURCE = """
class Wrong:
    pass
"""


def test_valid_source_passes():
    result = validate_source(
        source=COMPLETE_MODEL_SOURCE,
        class_name="MyCustomModel",
        parent_class_name="BaseModel",
        registry=model_registry(),
    )
    assert result.ok is True
    assert result.cls.__name__ == "MyCustomModel"


def test_missing_abstract_method_fails():
    result = validate_source(
        source=MISSING_METHOD_SOURCE,
        class_name="IncompleteModel",
        parent_class_name="BaseModel",
        registry=model_registry(),
    )
    assert result.ok is False
    assert any("train" in e for e in result.errors)


def test_wrong_base_class_fails():
    result = validate_source(
        source=WRONG_BASE_SOURCE,
        class_name="Wrong",
        parent_class_name="BaseModel",
        registry=model_registry(),
    )
    assert result.ok is False


def test_class_name_mismatch_fails():
    result = validate_source(
        source=COMPLETE_MODEL_SOURCE,
        class_name="Mismatch",
        parent_class_name="BaseModel",
        registry=model_registry(),
    )
    assert result.ok is False


def test_syntax_error_fails():
    result = validate_source(
        source="class Broken(:\n    pass",
        class_name="Broken",
        parent_class_name="BaseModel",
        registry=model_registry(),
    )
    assert result.ok is False
    assert any("SyntaxError" in e for e in result.errors)


EXTENDS_CONCRETE_SOURCE = """
from tests.back.custom_components.test_validator import _RegisteredModel


class DerivedModel(_RegisteredModel):
    DISPLAY_NAME = "Derived"
"""


class _RegisteredModel(BaseModel):
    DISPLAY_NAME = "Registered"

    def save(self, filename):
        pass

    def load(self, filename):
        return self

    def train(self, x_train, y_train, x_validation=None, y_validation=None):
        return self

    def predict(self, x_data):
        return []


def test_subclass_of_registered_concrete_component_passes():
    registry = ComponentRegistry(initial_components=[_RegisteredModel])

    result = validate_source(
        source=EXTENDS_CONCRETE_SOURCE,
        class_name="DerivedModel",
        parent_class_name="_RegisteredModel",
        registry=registry,
    )

    assert result.ok is True
    assert issubclass(result.cls, _RegisteredModel)


def test_parent_not_in_registry_fails():
    registry = ComponentRegistry(initial_components=[_RegisteredModel])

    result = validate_source(
        source=EXTENDS_CONCRETE_SOURCE,
        class_name="DerivedModel",
        parent_class_name="NotRegistered",
        registry=registry,
    )

    assert result.ok is False
    assert any("not supported" in e for e in result.errors)


def model_registry():
    """Registry holding one model, so `BaseModel` is discoverable as a parent."""
    return ComponentRegistry(initial_components=[_RegisteredModel])
