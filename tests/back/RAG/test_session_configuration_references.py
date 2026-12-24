"""Component references in a session's configuration are read strictly.

An empty reference (``{}`` or ``{"component": "", "params": {}}``) names nothing
and describes as a custom configuration. A reference that names no component,
or whose component is not a string, is malformed and raises ValueError rather
than being read as an empty component.
"""

import pytest

from DashAI.back.dependencies.config_builder import get_initial_components
from DashAI.back.dependencies.registry import ComponentRegistry
from DashAI.back.services.RAG.session_configuration_service import (
    SessionConfigurationService,
)


@pytest.fixture(scope="module", name="service")
def fixture_service() -> SessionConfigurationService:
    """Return a service with no database and the full initial registry.

    Describing a retriever matches it against the preset recipes, which need
    their components registered, so an empty registry is not a valid fixture.
    """
    registry = ComponentRegistry(initial_components=get_initial_components())
    return SessionConfigurationService(db=None, registry=registry)


def test_an_empty_retriever_reference_describes_as_custom(service):
    section = service._describe_retriever({})

    assert section["preset_key"] is None
    assert section["component"] == ""


def test_an_empty_component_with_empty_params_describes_as_custom(service):
    section = service._describe_retriever({"component": "", "params": {}})

    assert section["preset_key"] is None


def test_an_empty_chunking_reference_describes_without_a_summary(service):
    section = service._describe_chunking({"component": "", "params": {}})

    assert section["preset_key"] is None
    assert "summary" not in section


@pytest.mark.parametrize(
    "reference",
    [{"params": {"top_k": 3}}, {"component": None, "params": {}}, {"component": 7}],
    ids=["missing-component", "null-component", "numeric-component"],
)
def test_a_malformed_retriever_reference_raises(service, reference):
    with pytest.raises(ValueError, match="component"):
        service._describe_retriever(reference)


def test_a_malformed_chunking_reference_raises(service):
    with pytest.raises(ValueError, match="component"):
        service._describe_chunking({"params": {"chunk_size": 10}})


def test_a_malformed_generation_reference_raises(service):
    with pytest.raises(ValueError, match="component"):
        service._describe_generation({"params": {}})


def test_a_malformed_transformation_reference_raises(service):
    with pytest.raises(ValueError, match="component"):
        service._describe_transformation({"params": {}})


def test_an_absent_transformation_reference_is_disabled(service):
    section = service._describe_transformation({})

    assert section["enabled"] is False


def test_a_retriever_contract_error_is_not_swallowed(service):
    """A malformed ``children`` list reaches the caller from preset matching."""
    reference = {"component": "ParallelRetriever", "params": {"children": "nope"}}

    with pytest.raises(ValueError, match="children"):
        service._describe_retriever(reference)
