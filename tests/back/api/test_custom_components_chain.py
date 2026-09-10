"""Custom components that extend other custom components.

The picker only offers abstract bases, so a chained component records
`base_class` as its abstract base (BaseModel) while its real superclass is
another custom component. Anything that reasons about parentage therefore
has to look at the loaded class, not the stored `base_class` string.
"""

import pytest
from kink import di

from DashAI.back.custom_components.loader import unload_user_module
from DashAI.back.custom_components.startup import (
    _loaded_state,
    rehydrate_custom_components,
)
from DashAI.back.dependencies.database.models import CustomComponent

PARENT_SOURCE = """
from DashAI.back.models.base_model import BaseModel


class ChainParent(BaseModel):
    DISPLAY_NAME = "Chain Parent"

    def save(self, filename):
        pass

    def load(self, filename):
        return self

    def train(self, x_train, y_train, x_validation=None, y_validation=None):
        return self

    def predict(self, x_data):
        return []
"""

CHILD_SOURCE = """
from dashai_custom_ChainParent import ChainParent


class ChainChild(ChainParent):
    DISPLAY_NAME = "Chain Child"
"""

NAMES = ("ChainParent", "ChainChild")


def _purge():
    registry = di["component_registry"]
    _loaded_state.clear()
    for name in NAMES:
        unload_user_module(name)
        if name in registry:
            registry.unregister_component(registry[name]["class"])
    with di["session_factory"]() as db:
        for row in db.query(CustomComponent).all():
            db.delete(row)
        db.commit()


@pytest.fixture(autouse=True)
def clean_state(client):
    _purge()
    yield
    _purge()


def _insert(class_name, source, base_class):
    with di["session_factory"]() as db:
        row = CustomComponent(
            class_name=class_name,
            base_type="Model",
            base_class=base_class,
            source_code=source,
            description=None,
            is_override=False,
        )
        db.add(row)
        db.commit()


def test_rehydrate_loads_a_child_stored_before_its_parent(client):
    _insert("ChainChild", CHILD_SOURCE, "BaseModel")
    _insert("ChainParent", PARENT_SOURCE, "BaseModel")

    rehydrate_custom_components()

    registry = di["component_registry"]
    assert "ChainParent" in registry
    assert "ChainChild" in registry


def _create(client, class_name, source, base_class):
    return client.post(
        "/api/v1/custom-component/",
        json={
            "class_name": class_name,
            "base_class": base_class,
            "source_code": source,
        },
    )


def test_deleting_a_parent_with_children_is_rejected(client):
    parent = _create(client, "ChainParent", PARENT_SOURCE, "BaseModel")
    assert parent.status_code == 201, parent.text
    child = _create(client, "ChainChild", CHILD_SOURCE, "BaseModel")
    assert child.status_code == 201, child.text

    resp = client.delete(f"/api/v1/custom-component/{parent.json()['id']}")

    assert resp.status_code == 409
    assert "ChainChild" in resp.json()["detail"]


def test_deleting_a_child_first_then_the_parent_succeeds(client):
    parent = _create(client, "ChainParent", PARENT_SOURCE, "BaseModel")
    child = _create(client, "ChainChild", CHILD_SOURCE, "BaseModel")

    assert (
        client.delete(f"/api/v1/custom-component/{child.json()['id']}").status_code
        == 204
    )
    assert (
        client.delete(f"/api/v1/custom-component/{parent.json()['id']}").status_code
        == 204
    )
