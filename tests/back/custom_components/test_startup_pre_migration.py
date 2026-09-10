"""Startup hooks must tolerate a database that has not been migrated yet.

The Huey consumer builds its own container and rehydrates custom components
on startup. It races the FastAPI process that owns migrations, so on a fresh
install the `custom_component` table may not exist yet. That is an ordinary
startup state, not a failure.
"""

import pytest
from kink import di
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from DashAI.back.custom_components.startup import (
    _loaded_state,
    reconcile_custom_components,
    rehydrate_custom_components,
)
from DashAI.back.dependencies.registry.component_registry import ComponentRegistry


@pytest.fixture
def unmigrated_di():
    """Point the container at an empty database with no tables at all."""
    saved = {
        key: di[key] for key in ("session_factory", "component_registry") if key in di
    }
    engine = create_engine("sqlite://")
    di["session_factory"] = sessionmaker(bind=engine)
    di["component_registry"] = ComponentRegistry(initial_components=[])
    _loaded_state.clear()

    yield

    _loaded_state.clear()
    for key, value in saved.items():
        di[key] = value
    engine.dispose()


def test_rehydrate_is_a_noop_when_the_table_is_missing(unmigrated_di):
    rehydrate_custom_components()

    assert _loaded_state == {}


def test_reconcile_is_a_noop_when_the_table_is_missing(unmigrated_di):
    reconcile_custom_components()

    assert _loaded_state == {}
