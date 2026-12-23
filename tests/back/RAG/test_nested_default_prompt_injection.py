"""Default prompts nested inside composites get their template before validation.

A default prompt may leave its template blank (or send only its language); the
language template is injected from its metadata by the component-params pass,
for the top-level retriever and for every retriever nested below it. A custom
prompt with a blank template is rejected.
"""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from DashAI.back.core.schema_fields.defaults import resolve_component_defaults
from DashAI.back.dependencies.config_builder import get_initial_components
from DashAI.back.dependencies.database.models import Base
from DashAI.back.dependencies.registry import ComponentRegistry
from DashAI.back.models.RAG.RAG_defaults import default_function_calling_llm
from DashAI.back.services.RAG.session_validation_service import (
    SessionValidationService,
)


@pytest.fixture(scope="module", name="registry")
def fixture_registry():
    return ComponentRegistry(initial_components=get_initial_components())


def _nested_ref(prompt: dict, registry: ComponentRegistry) -> dict:
    """A parallel retriever whose second child is an agentic single retriever.

    Non-nested params come from the registry defaults so every required field
    is present; only the children and the prompt under test are spelled out.
    """
    bm25 = {
        "component": "BM25Retriever",
        "params": resolve_component_defaults("BM25Retriever", registry),
    }
    agentic = {
        "component": "AgenticSingleRetriever",
        "params": {
            **resolve_component_defaults("AgenticSingleRetriever", registry),
            "prompt": prompt,
            "llm_model": default_function_calling_llm(),
            "children": [bm25],
        },
    }
    return {
        "component": "ParallelRetriever",
        "params": {
            **resolve_component_defaults("ParallelRetriever", registry),
            "children": [bm25, agentic],
        },
    }


def _validate(retriever: dict, registry: ComponentRegistry) -> dict:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine)() as db:
        return SessionValidationService(db, registry).validate_update_payload(
            {"retriever_model": retriever}
        )["retriever_model"]


def test_nested_default_prompt_with_language_only_gets_its_template(registry):
    prompt = {
        "component": "DefaultAgenticRetrieverPrompt",
        "params": {"language": "en"},
    }

    validated = _validate(_nested_ref(prompt, registry), registry)

    nested = validated["params"]["children"][1]["params"]["prompt"]["params"]
    assert isinstance(nested["template"], str)
    assert nested["template"].strip()
    assert "{input}" in nested["template"]


def test_nested_default_prompt_with_blank_template_gets_its_template(registry):
    prompt = {
        "component": "DefaultAgenticRetrieverPrompt",
        "params": {"language": "en", "template": "   "},
    }

    validated = _validate(_nested_ref(prompt, registry), registry)

    nested = validated["params"]["children"][1]["params"]["prompt"]["params"]
    assert nested["template"].strip()


def test_nested_custom_prompt_with_blank_template_is_rejected(registry):
    prompt = {
        "component": "CustomAgenticRetrieverPrompt",
        "params": {"language": "en", "template": "   "},
    }

    with pytest.raises(ValueError, match="must not be blank"):
        _validate(_nested_ref(prompt, registry), registry)
