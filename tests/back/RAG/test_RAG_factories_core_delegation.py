"""Tests that the RAG factories build their components through the core function.

Each factory reports an unregistered name as ``RAGComponentNotFoundError``, a
class outside its family as the family error of its path, and validates the
params against the class schema before it constructs the class.
"""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from DashAI.back.core.schema_fields import (
    BaseSchema,
    int_field,
    schema_field,
)
from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.models.RAG.chunking_models.character_chunk_model import (
    CharacterChunkModel,
)
from DashAI.back.models.RAG.chunking_models.chunking_model_factory import (
    ChunkingModelFactory,
)
from DashAI.back.models.RAG.chunking_models.recursive_character_chunk_model import (
    RecursiveCharacterChunkModel,
)
from DashAI.back.models.RAG.chunking_models.token_chunk_model import TokenChunkModel
from DashAI.back.models.RAG.exceptions import (
    RAGComponentNotFoundError,
    RAGGenerationModelError,
    RAGReferenceValidationError,
    RAGTransformationConfigError,
)
from DashAI.back.models.RAG.llm_factory import LLMFactory
from DashAI.back.models.RAG.prompts import BasePrompt
from DashAI.back.models.RAG.prompts.prompt_factory import PromptFactory
from DashAI.back.models.RAG.prompts.transformation import (
    DefaultQueryDecompositionPrompt,
    DefaultQueryRewritingPrompt,
    default_query_decomposition_prompt,
    default_query_rewriting_prompt,
)
from DashAI.back.models.RAG.RAG_constants import RERANKER_KEY
from DashAI.back.models.RAG.transformation import (
    LLMQueryDecomposer,
    LLMQueryRewriter,
    TransformationFactory,
)
from DashAI.back.models.text_to_text_generation_model import (
    TextToTextGenerationTaskModel,
)

_MISSING = "_Missing"
_CHARACTER_PARAMS: dict[str, Any] = {"chunk_size": 500, "chunk_overlap": 50}


class _StubLLMSchema(BaseSchema):
    """Schema of the stub LLM, with one parameter that must be positive."""

    context_window: schema_field(
        int_field(gt=0),
        placeholder=2048,
        description="Context window of the stub LLM.",
    )  # type: ignore


class _StubPromptSchema(BaseSchema):
    """Schema of the stub prompt, which declares no parameters."""


class _StubPrompt(BasePrompt):
    """Prompt stub the prompt factory builds through the core function."""

    SCHEMA = _StubPromptSchema

    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs


class _StubLLM(TextToTextGenerationTaskModel):
    """Text-to-text stub the factories build through the core function."""

    SCHEMA = _StubLLMSchema

    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs

    def generate(self, prompt):
        return ["stub answer"]


def _registry() -> ComponentRegistry:
    """Registry holding the stub LLM and prompts, and a component of no family."""
    return ComponentRegistry([_StubLLM, _StubPrompt, DefaultQueryRewritingPrompt])


_LLM_PARAMS: dict[str, Any] = {"context_window": 2048}


def test_llm_factory_builds_a_registered_model():
    result = LLMFactory(_registry()).create("_StubLLM", _LLM_PARAMS)

    assert isinstance(result.model, _StubLLM)
    assert result.model.kwargs == _LLM_PARAMS


def test_llm_factory_reports_an_unregistered_name():
    with pytest.raises(RAGComponentNotFoundError, match=_MISSING):
        LLMFactory(_registry()).create(_MISSING, _LLM_PARAMS)


def test_llm_factory_rejects_a_component_outside_the_llm_family():
    with pytest.raises(
        RAGGenerationModelError,
        match="must be a TextToTextGenerationTaskModel",
    ):
        LLMFactory(_registry()).create("DefaultQueryRewritingPrompt", {})


def test_llm_factory_validates_params_before_constructing():
    with pytest.raises(ValidationError):
        LLMFactory(_registry()).create("_StubLLM", {"context_window": 0})


def test_prompt_factory_builds_a_registered_prompt():
    result = PromptFactory(_registry()).create("_StubPrompt", {})

    assert isinstance(result.model, _StubPrompt)


def test_prompt_factory_reports_an_unregistered_name():
    with pytest.raises(RAGComponentNotFoundError, match=_MISSING):
        PromptFactory(_registry()).create(_MISSING, {})


def test_prompt_factory_rejects_a_component_outside_the_prompt_family():
    with pytest.raises(RAGReferenceValidationError, match="must be a BasePrompt"):
        PromptFactory(_registry()).create("_StubLLM", _LLM_PARAMS)


@pytest.mark.parametrize(
    "chunking_class",
    [CharacterChunkModel, RecursiveCharacterChunkModel, TokenChunkModel],
)
def test_every_chunking_model_declares_its_own_schema(chunking_class):
    assert issubclass(chunking_class.SCHEMA, BaseSchema)
    assert chunking_class.SCHEMA is not BaseSchema


def test_chunking_factory_builds_a_registered_model():
    registry = ComponentRegistry([CharacterChunkModel])

    model = ChunkingModelFactory(registry).create(
        "CharacterChunkModel", _CHARACTER_PARAMS
    )

    assert isinstance(model, CharacterChunkModel)


def test_chunking_factory_reports_an_unregistered_name():
    registry = ComponentRegistry([CharacterChunkModel])

    with pytest.raises(RAGComponentNotFoundError, match=_MISSING):
        ChunkingModelFactory(registry).create(_MISSING, _CHARACTER_PARAMS)


def test_chunking_factory_rejects_a_component_outside_the_chunking_family():
    with pytest.raises(
        RAGReferenceValidationError, match="must be a BaseChunkingModel"
    ):
        ChunkingModelFactory(_registry()).create("DefaultQueryRewritingPrompt", {})


def test_chunking_factory_validates_params_a_missing_key_fails_as_validation():
    """A missing key is a schema failure now, not a KeyError in the subclass."""
    registry = ComponentRegistry([CharacterChunkModel])

    with pytest.raises(ValidationError):
        ChunkingModelFactory(registry).create(
            "CharacterChunkModel", {"chunk_size": 500}
        )


def test_chunking_factory_validates_params_against_the_schema_bounds():
    registry = ComponentRegistry([CharacterChunkModel])

    with pytest.raises(ValidationError):
        ChunkingModelFactory(registry).create(
            "CharacterChunkModel", {"chunk_size": 1, "chunk_overlap": 1}
        )


def test_transformation_factory_reports_an_unregistered_name():
    with pytest.raises(RAGComponentNotFoundError, match=_MISSING):
        TransformationFactory(_registry()).create(_MISSING, {})


def test_transformation_factory_rejects_a_component_outside_the_family():
    registry = ComponentRegistry([CharacterChunkModel])

    with pytest.raises(
        RAGTransformationConfigError, match="must be a BaseQueryTransformation"
    ):
        TransformationFactory(registry).create("CharacterChunkModel", _CHARACTER_PARAMS)


def test_transformation_factory_rejects_a_nested_prompt_outside_its_family():
    registry = ComponentRegistry(
        [LLMQueryRewriter, DefaultQueryRewritingPrompt, _StubLLM]
    )
    params = {
        "prompt": {"component": "_StubLLM", "params": _LLM_PARAMS},
        "llm_model": {"component": "_StubLLM", "params": _LLM_PARAMS},
        "history_window": 2,
    }

    with pytest.raises(
        RAGTransformationConfigError, match="must be a QueryRewritingPrompt"
    ):
        TransformationFactory(registry).create("LLMQueryRewriter", params)


def test_transformation_factory_requires_the_nested_prompt_template():
    """An omitted template is an incomplete payload, not the language default."""
    registry = ComponentRegistry(
        [LLMQueryRewriter, DefaultQueryRewritingPrompt, _StubLLM]
    )
    params = {
        "prompt": {
            "component": "DefaultQueryRewritingPrompt",
            "params": {"language": "en"},
        },
        "llm_model": {"component": "_StubLLM", "params": _LLM_PARAMS},
        "history_window": 2,
    }

    with pytest.raises(ValidationError, match="template"):
        TransformationFactory(registry).create("LLMQueryRewriter", params)


def test_transformer_with_a_reranker_receives_none_and_never_builds_it():
    """The reranker is attached by the index setup; the factory must not build it."""
    registry = ComponentRegistry(
        [LLMQueryDecomposer, DefaultQueryDecompositionPrompt, _StubLLM]
    )
    params = {
        "prompt": {
            "component": "DefaultQueryDecompositionPrompt",
            "params": {
                "language": "en",
                "template": default_query_decomposition_prompt.TEMPLATES["en"],
            },
        },
        "llm_model": {"component": "_StubLLM", "params": _LLM_PARAMS},
        "history_window": 2,
        RERANKER_KEY: {"component": "_UnregisteredScorer", "params": {}},
    }

    model = TransformationFactory(registry).create("LLMQueryDecomposer", params).model

    assert frozenset({RERANKER_KEY}) == LLMQueryDecomposer.DEFERRED_COMPONENT_FIELDS
    assert model.reranker is None


def test_transformer_without_a_reranker_is_built_unaffected():
    """A transformer that declares no reranker gets no deferred field at all."""
    registry = ComponentRegistry(
        [LLMQueryRewriter, DefaultQueryRewritingPrompt, _StubLLM]
    )
    params = {
        "prompt": {
            "component": "DefaultQueryRewritingPrompt",
            "params": {
                "language": "en",
                "template": default_query_rewriting_prompt.TEMPLATES["en"],
            },
        },
        "llm_model": {"component": "_StubLLM", "params": _LLM_PARAMS},
        "history_window": 2,
    }

    model = TransformationFactory(registry).create("LLMQueryRewriter", params).model

    assert frozenset() == LLMQueryRewriter.DEFERRED_COMPONENT_FIELDS
    assert model.reranker is None
    assert model.history_window == 2
