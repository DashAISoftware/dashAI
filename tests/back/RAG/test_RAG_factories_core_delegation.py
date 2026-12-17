"""Tests that the RAG factories build their components through the core function.

Each factory reports an unregistered name as ``RAGComponentNotFoundError``, a
class outside its family as the family error of its path, and validates the
params against the class schema before it constructs the class.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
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
    RAGRetrieverEvaluationError,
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
from DashAI.back.models.RAG.retrievers.persistence import SparsePersistence
from DashAI.back.models.RAG.retrievers.retriever_factory import RetrieverFactory
from DashAI.back.models.RAG.retrievers.similarity import CosineSimilarity
from DashAI.back.models.RAG.retrievers.sparse.tfidf_retriever import TFIDFRetriever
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
_RAG_PATH = "rag"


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


class _SizedPromptSchema(BaseSchema):
    """Schema of a prompt stub with one parameter that must be positive."""

    size: schema_field(
        int_field(gt=0),
        placeholder=1,
        description="Size of the stub prompt.",
    )  # type: ignore


class _SizedPrompt(BasePrompt):
    """Prompt stub whose schema rejects a non-positive size."""

    SCHEMA = _SizedPromptSchema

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


def _retriever_create(
    registry: ComponentRegistry,
) -> Callable[[str, dict[str, Any]], Any]:
    """Create through the retriever factory, with the sparse persistence it needs."""
    factory = RetrieverFactory(registry, _RAG_PATH, {})
    return lambda name, params: factory.create(
        name, params, SparsePersistence(model_dir=None)
    )


@dataclass(frozen=True)
class _FlowCase:
    """One factory, the classes its checks run on, and the error of each check.

    Attributes
    ----------
    make_create : Callable
        Builds the factory's ``create(name, params)`` from a registry.
    target : type
        The class the factory builds, registered under its own name.
    wrong_family : type
        A registered class that is not of the factory's family.
    registered : tuple of type
        Every class the registry holds for the case.
    family_error : type
        The error the factory raises for a class outside its family.
    invalid_params : dict
        Params of *target* that its schema rejects.
    """

    make_create: Callable[[ComponentRegistry], Callable[[str, dict[str, Any]], Any]]
    target: type
    wrong_family: type
    registered: tuple[type, ...]
    family_error: type[Exception]
    invalid_params: dict[str, Any]


_FLOW_CASES: dict[str, _FlowCase] = {
    "llm": _FlowCase(
        make_create=lambda registry: LLMFactory(registry).create,
        target=_StubLLM,
        wrong_family=DefaultQueryRewritingPrompt,
        registered=(_StubLLM, DefaultQueryRewritingPrompt),
        family_error=RAGGenerationModelError,
        invalid_params={"context_window": 0},
    ),
    "prompt": _FlowCase(
        make_create=lambda registry: PromptFactory(registry).create,
        target=_SizedPrompt,
        wrong_family=_StubLLM,
        registered=(_SizedPrompt, _StubLLM),
        family_error=RAGReferenceValidationError,
        invalid_params={"size": 0},
    ),
    "chunking": _FlowCase(
        make_create=lambda registry: ChunkingModelFactory(registry).create,
        target=CharacterChunkModel,
        wrong_family=DefaultQueryRewritingPrompt,
        registered=(CharacterChunkModel, DefaultQueryRewritingPrompt),
        family_error=RAGReferenceValidationError,
        invalid_params={"chunk_size": 1, "chunk_overlap": 1},
    ),
    "transformation": _FlowCase(
        make_create=lambda registry: TransformationFactory(registry).create,
        target=LLMQueryRewriter,
        wrong_family=CharacterChunkModel,
        registered=(LLMQueryRewriter, CharacterChunkModel),
        family_error=RAGTransformationConfigError,
        invalid_params={"function_call_max_trials": 0},
    ),
    "retriever": _FlowCase(
        make_create=_retriever_create,
        target=TFIDFRetriever,
        wrong_family=CharacterChunkModel,
        registered=(TFIDFRetriever, CharacterChunkModel),
        family_error=RAGRetrieverEvaluationError,
        invalid_params={"top_k": 0},
    ),
}


def _recording_init(constructed: list[str]) -> Callable[..., None]:
    """Return an ``__init__`` that records the class built instead of building it."""

    def record(self: Any, **kwargs: Any) -> None:
        constructed.append(type(self).__name__)

    return record


@pytest.mark.parametrize("case_name", list(_FLOW_CASES))
def test_every_rag_factory_checks_name_then_family_then_schema_before_building(
    case_name, monkeypatch
):
    """The shared flow: an unknown name, a wrong family and an invalid schema.

    The family is checked before the params, so a wrong-family class is refused
    even with params its schema would reject, and nothing is constructed on
    any of the three failures.
    """
    case = _FLOW_CASES[case_name]
    constructed: list[str] = []
    for klass in (case.target, case.wrong_family):
        monkeypatch.setattr(klass, "__init__", _recording_init(constructed))
    create = case.make_create(ComponentRegistry(list(case.registered)))

    with pytest.raises(RAGComponentNotFoundError, match=_MISSING):
        create(_MISSING, {})
    with pytest.raises(case.family_error):
        create(case.wrong_family.__name__, case.invalid_params)
    with pytest.raises(ValidationError):
        create(case.target.__name__, case.invalid_params)

    assert constructed == []


def test_create_unit_refuses_a_nested_component_outside_its_family(monkeypatch):
    """A unit retriever checks its nested components like a composite does."""
    constructed: list[str] = []
    monkeypatch.setattr(TFIDFRetriever, "__init__", _recording_init(constructed))
    registry = ComponentRegistry([TFIDFRetriever, CosineSimilarity])
    params = {
        "vectorizer": {"component": "CosineSimilarity", "params": {}},
        "similarity_function": {"component": "CosineSimilarity", "params": {}},
        "top_k": 5,
    }

    with pytest.raises(RAGRetrieverEvaluationError, match="must be a TFIDFConverter"):
        RetrieverFactory(registry, _RAG_PATH, {}).create_unit(
            TFIDFRetriever, params, SparsePersistence(model_dir=None)
        )

    assert constructed == []
