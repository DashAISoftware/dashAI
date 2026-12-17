"""RAG helper models run on the selected device or the shared enum default."""

import pytest

from DashAI.back.core.schema_fields.defaults import resolve_component_defaults
from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.initial_components import get_initial_components
from DashAI.back.models import utils as device_enums
from DashAI.back.models.hugging_face import gguf_text_generation_base
from DashAI.back.models.RAG.RAG_constants import RAG_LLM_MODEL_KEY
from DashAI.back.models.RAG.RAG_defaults import (
    DEFAULT_TOP_K,
    default_function_calling_llm,
    default_hybrid_retriever,
    default_query_reranker,
    default_semantic_retriever,
    merge_rag_helper_llm_params,
)
from DashAI.back.models.RAG.retrievers.composite.agentic_single_retriever import (
    AgenticSingleRetriever,
)
from DashAI.back.models.RAG.transformation.rewriting import LLMQueryRewriter
from DashAI.back.services.RAG.nested_component_validation import (
    NestedComponentValidator,
)
from DashAI.back.services.RAG.retriever_presets import (
    HYBRID_PRESET_KEY,
    SEMANTIC_PRESET_KEY,
    get_retriever_presets,
    match_preset_key,
)

FAKE_LLAMA_GPUS = ["GPU 0: Fake Llama GPU", "GPU 1: Fake Llama GPU", "CPU"]
FAKE_TORCH_GPUS = ["GPU 0: Fake Torch GPU", "CPU"]
LLM = "FakeHelperLLM"


@pytest.fixture
def fake_gpu_registry(monkeypatch):
    monkeypatch.setattr(gguf_text_generation_base, "LLAMA_DEVICE_ENUM", FAKE_LLAMA_GPUS)
    monkeypatch.setattr(
        gguf_text_generation_base, "LLAMA_DEVICE_PLACEHOLDER", FAKE_LLAMA_GPUS[0]
    )
    schema = gguf_text_generation_base.gguf_text_generation_schema(
        max_context_window=32_768
    )
    return {LLM: {"schema": schema.model_json_schema()}}


def _embedding_device(ref):
    params = ref["params"]
    if "embedding_model" in params:
        return params["embedding_model"]["params"]["device"]
    return [
        child["params"]["embedding_model"]["params"]["device"]
        for child in params["children"]
        if "embedding_model" in child["params"]
    ][0]


def _helper_builders(registry):
    validator = NestedComponentValidator(registry)

    def merge(ref):
        ref["params"] = merge_rag_helper_llm_params(
            resolve_component_defaults(ref["component"], registry), ref["params"]
        )

    def transformation_llm(ref):
        validator.apply_nested_defaults(
            LLMQueryRewriter, {RAG_LLM_MODEL_KEY: ref}, "'query_transformation'"
        )

    def evaluation_llm(ref):
        validator.apply_nested_defaults(
            AgenticSingleRetriever, {RAG_LLM_MODEL_KEY: ref}, "'retriever_model'"
        )

    return {
        "merge_rag_helper_llm_params": merge,
        "query_transformation": transformation_llm,
        "retriever_evaluation": evaluation_llm,
    }


def test_function_calling_llm_pins_no_device():
    assert "device" not in default_function_calling_llm()["params"]


def test_unselected_helper_llm_device_is_the_llama_enum_default(fake_gpu_registry):
    for name, build in _helper_builders(fake_gpu_registry).items():
        ref = {"component": LLM, "params": {}}

        build(ref)

        assert ref["params"]["device"] == "GPU 0: Fake Llama GPU", name
        assert ref["params"]["temperature"] == 0.1, name


@pytest.mark.parametrize("selected", FAKE_LLAMA_GPUS)
def test_selected_helper_llm_device_passes_through(fake_gpu_registry, selected):
    for name, build in _helper_builders(fake_gpu_registry).items():
        ref = {"component": LLM, "params": {"device": selected}}

        build(ref)

        assert ref["params"]["device"] == selected, name


@pytest.mark.parametrize(
    "factory",
    [default_semantic_retriever, default_hybrid_retriever, default_query_reranker],
)
def test_embedding_recipes_use_the_torch_enum_default(monkeypatch, factory):
    monkeypatch.setattr(device_enums, "DEVICE_ENUM", FAKE_TORCH_GPUS)
    monkeypatch.setattr(device_enums, "DEVICE_PLACEHOLDER", FAKE_TORCH_GPUS[0])

    assert _embedding_device(factory()) == "GPU 0: Fake Torch GPU"


@pytest.mark.parametrize("machine_default", FAKE_TORCH_GPUS)
@pytest.mark.parametrize("preset_key", [SEMANTIC_PRESET_KEY, HYBRID_PRESET_KEY])
def test_fresh_preset_matches_on_the_machine_default(
    monkeypatch, machine_default, preset_key
):
    monkeypatch.setattr(device_enums, "DEVICE_PLACEHOLDER", machine_default)
    registry = ComponentRegistry(get_initial_components())
    preset = next(
        preset
        for preset in get_retriever_presets(DEFAULT_TOP_K, registry)
        if preset["key"] == preset_key
    )

    assert _embedding_device(preset) == machine_default
    assert (
        match_preset_key(preset["component"], preset["params"], registry) == preset_key
    )
