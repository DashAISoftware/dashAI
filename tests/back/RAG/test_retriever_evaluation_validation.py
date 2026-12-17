"""Unit tests for the agentic retriever validation service.

Covers the nested ``llm_model`` and ``prompt`` references of the two
agentic composite retrievers: missing/invalid refs, wrong prompt
family, unregistered LLM, wrong param container types, blank custom
templates and the schema-driven default resolution.

The retriever component names are the fixed cross-workstream contract
strings; the outer classes are lightweight stubs, since the service only
inspects their ``EVALUATION_PROMPT_BASE`` marker.
"""

from __future__ import annotations

import pytest

from DashAI.back.core.schema_fields import BaseSchema
from DashAI.back.models.RAG.exceptions import RAGComponentNotFoundError
from DashAI.back.models.RAG.prompts.evaluation import (
    AgenticRerankerPrompt,
    AgenticRetrieverPrompt,
    CustomAgenticRerankerPrompt,
    CustomAgenticRetrieverPrompt,
    DefaultAgenticRerankerPrompt,
    DefaultAgenticRetrieverPrompt,
)
from DashAI.back.models.RAG.prompts.transformation import DefaultQueryRewritingPrompt
from DashAI.back.models.RAG.retrievers.composite.agentic_ensemble_retriever import (
    AgenticEnsembleRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.agentic_reranker_retriever import (
    AgenticRerankerRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.agentic_single_retriever import (
    AgenticSingleRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.parallel_retriever import (
    ParallelRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.sequential_retriever import (
    SequentialRetriever,
)
from DashAI.back.models.RAG.retrievers.sparse.bm25_retriever import BM25Retriever
from DashAI.back.models.text_to_text_generation_model import (
    TextToTextGenerationTaskModel,
)
from DashAI.back.services.RAG.retriever_evaluation_validation import (
    DEFAULT_AGENTIC_PROMPT_NAMES,
    DEFAULT_AGENTIC_RERANKER_PROMPT_NAMES,
    DEFAULT_AGENTIC_RETRIEVER_PROMPT_NAMES,
    RetrieverEvaluationValidationService,
)

# ===================================================================
# stubs / registry
# ===================================================================


class _EmptySchema(BaseSchema):
    """Empty schema for the stub LLM."""


class StubEvaluationLLM(TextToTextGenerationTaskModel):
    """Minimal registered function-calling LLM used in the fake registry."""

    SCHEMA = _EmptySchema
    SUPPORTS_FUNCTION_CALLING = True

    def __init__(self, **kwargs):
        self.parameters = {}

    def generate(self, prompt):
        return ["stub"]


class StubNonFunctionCallingLLM(TextToTextGenerationTaskModel):
    """Minimal registered LLM without function-calling support."""

    SCHEMA = _EmptySchema

    def __init__(self, **kwargs):
        self.parameters = {}

    def generate(self, prompt):
        return ["stub"]


class StubDepthRetriever(AgenticSingleRetriever):
    """Stand-in for ``AgenticSingleRetriever``; the class is never instantiated."""

    EVALUATION_PROMPT_BASE = AgenticRetrieverPrompt


class StubEnsembleRetriever(AgenticEnsembleRetriever):
    """Stand-in for ``AgenticEnsembleRetriever``; the class is never instantiated."""

    EVALUATION_PROMPT_BASE = AgenticRetrieverPrompt


class StubFilterRetriever(AgenticRerankerRetriever):
    """Stand-in for ``AgenticRerankerRetriever``; the class is never instantiated."""

    EVALUATION_PROMPT_BASE = AgenticRerankerPrompt


_RETRIEVER_SCHEMA = {
    "properties": {
        "llm_model": {
            "placeholder": {"component": "StubEvaluationLLM", "params": {}},
        },
        "prompt": {
            "placeholder": {
                "component": "DefaultAgenticRetrieverPrompt",
                "params": {},
            },
        },
        "top_k": {"placeholder": 5},
        "function_call_max_trials": {"placeholder": 3},
    }
}

_LLM_SCHEMA = {
    "properties": {
        "max_tokens": {"placeholder": 1024},
        "temperature": {"placeholder": 0.7},
        "context_window": {"placeholder": 8192},
    }
}

_DEFAULT_PROMPT_SCHEMA = {
    "properties": {
        "language": {"placeholder": "en"},
        "template": {"placeholder": ""},
    }
}

_CUSTOM_PROMPT_SCHEMA = {
    "properties": {
        "template": {"placeholder": ""},
    }
}

_FILTER_RETRIEVER_SCHEMA = {
    "properties": {
        "k1": {"placeholder": 10},
        "top_k": {"placeholder": 5},
        "function_call_max_trials": {"placeholder": 3},
        "prompt": {
            "placeholder": {
                "component": "DefaultAgenticRerankerPrompt",
                "params": {},
            },
        },
        "llm_model": {
            "placeholder": {"component": "StubEvaluationLLM", "params": {}},
        },
    }
}


class _FakeRegistry(dict):
    """Minimal registry mapping names to ``{"class", "schema"}`` dicts."""

    def __init__(self):
        super().__init__(
            {
                "AgenticSingleRetriever": {
                    "class": StubDepthRetriever,
                    "schema": _RETRIEVER_SCHEMA,
                },
                "AgenticEnsembleRetriever": {
                    "class": StubEnsembleRetriever,
                    "schema": _RETRIEVER_SCHEMA,
                },
                "AgenticRerankerRetriever": {
                    "class": StubFilterRetriever,
                    "schema": _FILTER_RETRIEVER_SCHEMA,
                },
                "StubEvaluationLLM": {
                    "class": StubEvaluationLLM,
                    "schema": _LLM_SCHEMA,
                },
                "StubNonFunctionCallingLLM": {
                    "class": StubNonFunctionCallingLLM,
                    "schema": _LLM_SCHEMA,
                },
                "DefaultAgenticRetrieverPrompt": {
                    "class": DefaultAgenticRetrieverPrompt,
                    "schema": _DEFAULT_PROMPT_SCHEMA,
                },
                "CustomAgenticRetrieverPrompt": {
                    "class": CustomAgenticRetrieverPrompt,
                    "schema": _CUSTOM_PROMPT_SCHEMA,
                },
                "DefaultAgenticRerankerPrompt": {
                    "class": DefaultAgenticRerankerPrompt,
                    "schema": _DEFAULT_PROMPT_SCHEMA,
                },
                "CustomAgenticRerankerPrompt": {
                    "class": CustomAgenticRerankerPrompt,
                    "schema": _CUSTOM_PROMPT_SCHEMA,
                },
                "DefaultQueryRewritingPrompt": {
                    "class": DefaultQueryRewritingPrompt,
                    "schema": {"properties": {"template": {"placeholder": ""}}},
                },
                "ParallelRetriever": {
                    "class": ParallelRetriever,
                    "schema": {"properties": {}},
                },
                "SequentialRetriever": {
                    "class": SequentialRetriever,
                    "schema": {"properties": {}},
                },
                "BM25Retriever": {
                    "class": BM25Retriever,
                    "schema": {"properties": {}},
                },
            }
        )


def _service() -> RetrieverEvaluationValidationService:
    """Build a validation service over the fake registry with a no-op validator."""
    return RetrieverEvaluationValidationService(
        _FakeRegistry(), lambda name, template: None
    )


def _ref(
    retriever: str = "AgenticSingleRetriever",
    prompt_component: str = "DefaultAgenticRetrieverPrompt",
    prompt_params: dict | None = None,
    llm_component: str = "StubEvaluationLLM",
    llm_params: object = None,
) -> dict:
    """Build a retriever reference with the fixed shape."""
    return {
        "component": retriever,
        "params": {
            "prompt": {
                "component": prompt_component,
                "params": {} if prompt_params is None else prompt_params,
            },
            "llm_model": {
                "component": llm_component,
                "params": {} if llm_params is None else llm_params,
            },
        },
    }


# ===================================================================
# constants
# ===================================================================


class TestLLMJudgedClassification:
    """The judged family is decided by the registered class, not by a name list."""

    def test_llm_judged_components_are_the_llm_composites(self):
        service = _service()

        assert service._is_llm_judged("AgenticSingleRetriever")
        assert service._is_llm_judged("AgenticEnsembleRetriever")
        assert service._is_llm_judged("AgenticRerankerRetriever")
        assert not service._is_llm_judged("StubEvaluationLLM")
        with pytest.raises(RAGComponentNotFoundError, match="NotRegistered"):
            service._is_llm_judged("NotRegistered")
        assert not service._is_llm_judged(None)

    def test_default_prompt_names(self):
        assert (
            frozenset({"DefaultAgenticRetrieverPrompt"})
            == DEFAULT_AGENTIC_RETRIEVER_PROMPT_NAMES
        )

    def test_reranker_prompt_names(self):
        assert (
            frozenset({"DefaultAgenticRerankerPrompt"})
            == DEFAULT_AGENTIC_RERANKER_PROMPT_NAMES
        )

    def test_combined_default_llm_prompt_names(self):
        assert DEFAULT_AGENTIC_PROMPT_NAMES == (
            DEFAULT_AGENTIC_RETRIEVER_PROMPT_NAMES
            | DEFAULT_AGENTIC_RERANKER_PROMPT_NAMES
        )

    def test_anchor_is_subclass_target(self):
        assert issubclass(DefaultAgenticRetrieverPrompt, AgenticRetrieverPrompt)


# ===================================================================
# validate
# ===================================================================


class TestValidate:
    """``validate`` accepts well-formed refs and rejects malformed ones."""

    @pytest.mark.parametrize(
        "retriever",
        ["AgenticSingleRetriever", "AgenticEnsembleRetriever"],
    )
    def test_valid_ref_accepted(self, retriever):
        _service().validate(_ref(retriever=retriever))

    def test_non_dict_ref_rejected(self):
        with pytest.raises(ValueError, match="must be a dict"):
            _service().validate("not a dict")

    def test_missing_component_rejected(self):
        with pytest.raises(ValueError, match="component"):
            _service().validate({"params": {}})

    def test_missing_params_rejected(self):
        with pytest.raises(ValueError, match="params"):
            _service().validate({"component": "AgenticSingleRetriever"})

    def test_unregistered_retriever_rejected(self):
        with pytest.raises(ValueError, match="not registered"):
            _service().validate(_ref(retriever="NotARetriever"))

    @pytest.mark.parametrize(
        "retriever",
        ["AgenticSingleRetriever", "AgenticEnsembleRetriever"],
    )
    def test_missing_prompt_rejected(self, retriever):
        ref = _ref(retriever=retriever)
        del ref["params"]["prompt"]
        with pytest.raises(ValueError, match="prompt"):
            _service().validate(ref)

    def test_invalid_prompt_ref_rejected(self):
        ref = _ref()
        ref["params"]["prompt"] = "not a ref"
        with pytest.raises(ValueError, match="prompt"):
            _service().validate(ref)

    def test_wrong_prompt_family_rejected(self):
        with pytest.raises(ValueError, match="AgenticRetrieverPrompt"):
            _service().validate(_ref(prompt_component="DefaultQueryRewritingPrompt"))

    def test_prompt_params_wrong_type_rejected(self):
        ref = _ref()
        ref["params"]["prompt"]["params"] = "not a dict"
        with pytest.raises(ValueError, match="must be a dict"):
            _service().validate(ref)

    @pytest.mark.parametrize(
        "retriever",
        ["AgenticSingleRetriever", "AgenticEnsembleRetriever"],
    )
    def test_missing_llm_rejected(self, retriever):
        ref = _ref(retriever=retriever)
        del ref["params"]["llm_model"]
        with pytest.raises(ValueError, match="llm_model"):
            _service().validate(ref)

    def test_unregistered_llm_rejected(self):
        with pytest.raises(ValueError, match="not registered"):
            _service().validate(_ref(llm_component="NonexistentLLM"))

    def test_non_function_calling_llm_rejected(self):
        with pytest.raises(ValueError, match="function calling"):
            _service().validate(_ref(llm_component="StubNonFunctionCallingLLM"))

    def test_llm_params_wrong_type_rejected(self):
        ref = _ref()
        ref["params"]["llm_model"]["params"] = "not a dict"
        with pytest.raises(ValueError, match="must be a dict"):
            _service().validate(ref)

    def test_blank_custom_template_rejected(self):
        with pytest.raises(ValueError, match="blank"):
            _service().validate(
                _ref(
                    prompt_component="CustomAgenticRetrieverPrompt",
                    prompt_params={"template": "   "},
                )
            )

    def test_missing_custom_template_rejected(self):
        with pytest.raises(ValueError, match="blank"):
            _service().validate(_ref(prompt_component="CustomAgenticRetrieverPrompt"))

    def test_default_prompt_blank_template_allowed(self):
        _service().validate(
            _ref(
                prompt_component="DefaultAgenticRetrieverPrompt",
                prompt_params={"template": ""},
            )
        )

    def test_reranker_retriever_accepts_reranker_prompt(self):
        _service().validate(
            _ref(
                retriever="AgenticRerankerRetriever",
                prompt_component="DefaultAgenticRerankerPrompt",
            )
        )

    def test_reranker_retriever_rejects_retriever_prompt(self):
        with pytest.raises(ValueError, match="AgenticRerankerPrompt"):
            _service().validate(_ref(retriever="AgenticRerankerRetriever"))

    def test_filter_custom_blank_template_rejected(self):
        with pytest.raises(ValueError, match="blank"):
            _service().validate(
                _ref(
                    retriever="AgenticRerankerRetriever",
                    prompt_component="CustomAgenticRerankerPrompt",
                    prompt_params={"template": "   "},
                )
            )

    def test_filter_default_blank_template_allowed(self):
        _service().validate(
            _ref(
                retriever="AgenticRerankerRetriever",
                prompt_component="DefaultAgenticRerankerPrompt",
                prompt_params={"template": ""},
            )
        )


# ===================================================================
# apply defaults
# ===================================================================


class TestApplyDefaults:
    """``apply_defaults`` resolves nested schema defaults without clobbering."""

    def test_fills_nested_defaults(self):
        ref = _ref()
        _service().apply_defaults(ref)
        params = ref["params"]
        assert params["top_k"] == 5
        assert params["llm_model"]["params"]["max_tokens"] == 1024
        assert params["llm_model"]["params"]["temperature"] == 0.1
        assert params["llm_model"]["params"]["context_window"] == 8192
        assert params["prompt"]["params"]["language"] == "en"

    def test_preserves_user_values(self):
        ref = _ref(
            prompt_component="CustomAgenticRetrieverPrompt",
            prompt_params={"template": "Q:{input} C:{chunks}"},
            llm_params={"temperature": 0.35},
        )
        _service().apply_defaults(ref)
        params = ref["params"]
        assert params["llm_model"]["params"]["temperature"] == 0.35
        assert params["llm_model"]["params"]["max_tokens"] == 1024
        assert params["prompt"]["params"]["template"] == "Q:{input} C:{chunks}"

    def test_explicit_non_default_values_are_preserved(self):
        ref = _ref(
            llm_params={"max_tokens": 500, "temperature": 0.3, "context_window": 4096}
        )
        _service().apply_defaults(ref)
        llm_params = ref["params"]["llm_model"]["params"]
        assert llm_params["max_tokens"] == 500
        assert llm_params["temperature"] == 0.3
        assert llm_params["context_window"] == 4096

    def test_absent_ref_is_noop(self):
        _service().apply_defaults({})

    def test_absent_llm_params_normalized_to_schema(self):
        ref = _ref()
        del ref["params"]["llm_model"]["params"]

        _service().apply_defaults(ref)

        llm_params = ref["params"]["llm_model"]["params"]
        assert llm_params["context_window"] == 8192
        assert llm_params["max_tokens"] == 1024
        assert llm_params["temperature"] == 0.1

    @pytest.mark.parametrize(
        "retriever",
        ["AgenticSingleRetriever", "AgenticEnsembleRetriever"],
    )
    def test_applies_for_both_retrievers(self, retriever):
        ref = _ref(retriever=retriever)
        _service().apply_defaults(ref)
        assert ref["params"]["top_k"] == 5
        assert ref["params"]["function_call_max_trials"] == 3

    def test_recursive_defaults_fill_nested_agentic_children(self):
        nested = _ref()
        parent = {
            "component": "ParallelRetriever",
            "params": {"merge_strategy": "round_robin", "children": [nested]},
        }

        _service().apply_defaults_recursive(parent)

        assert nested["params"]["function_call_max_trials"] == 3
        assert nested["params"]["top_k"] == 5
        assert nested["params"]["llm_model"]["params"]["max_tokens"] == 1024

    def test_reranker_retriever_fills_nested_defaults(self):
        ref = _ref(
            retriever="AgenticRerankerRetriever",
            prompt_component="DefaultAgenticRerankerPrompt",
        )

        _service().apply_defaults(ref)

        params = ref["params"]
        assert params["k1"] == 10
        assert params["top_k"] == 5
        assert params["function_call_max_trials"] == 3
        assert params["prompt"]["params"]["language"] == "en"
        assert params["llm_model"]["params"]["max_tokens"] == 1024

    def test_recursive_defaults_fill_nested_filter_children(self):
        nested = _ref(
            retriever="AgenticRerankerRetriever",
            prompt_component="DefaultAgenticRerankerPrompt",
        )
        parent = {
            "component": "ParallelRetriever",
            "params": {"merge_strategy": "round_robin", "children": [nested]},
        }

        _service().apply_defaults_recursive(parent)

        assert nested["params"]["k1"] == 10
        assert nested["params"]["function_call_max_trials"] == 3


class TestValidateRecursive:
    """Nested agentic retrievers are validated like top-level ones."""

    def test_recursive_validation_checks_a_nested_child(self):
        nested = _ref(prompt_component="DefaultQueryRewritingPrompt")
        parent = {
            "component": "SequentialRetriever",
            "params": {"children": [nested]},
        }

        with pytest.raises(ValueError, match="prompt"):
            _service().validate_recursive(parent)

    def test_recursive_validation_accepts_a_valid_nested_child(self):
        parent = {
            "component": "SequentialRetriever",
            "params": {"children": [_ref()]},
        }

        _service().validate_recursive(parent)

    def test_recursive_validation_ignores_plain_retrievers(self):
        parent = {
            "component": "ParallelRetriever",
            "params": {
                "merge_strategy": "round_robin",
                "children": [
                    {"component": "BM25Retriever", "params": {"top_k": 5}},
                ],
            },
        }

        _service().validate_recursive(parent)
