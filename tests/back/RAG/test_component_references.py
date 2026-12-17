"""Contracts of the shared RAG reference helpers and the loud-failure rules.

These tests cover the one lookup of a referenced component
(``resolve_component_class`` and its validation wrapper ``resolve_subclass``),
the one params-tree walker (``map_params``), the one integer and boolean guard
(``require_int`` / ``require_bool``), and the retriever lifecycle hooks that
must refuse instead of silently doing nothing.
"""

import pytest

from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.component_references import (
    map_params,
    resolve_component_class,
    resolve_subclass,
)
from DashAI.back.models.RAG.exceptions import (
    RAGComponentNotFoundError,
    RAGReferenceValidationError,
    RAGRetrieverEmptyChildrenError,
)
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.composite.sequential_retriever import (
    SequentialRetriever,
)
from DashAI.back.models.RAG.retrievers.retrieval_result import RetrievalResult
from DashAI.back.models.RAG.utils import require_bool, require_int


class _BareRetriever(BaseRetriever):
    """A retriever that declares no persistence and holds no state."""

    HONORS_TOP_K = False
    DESCRIPTION = MultilingualString(
        en="Bare test retriever.",
        es="Recuperador de prueba.",
        pt="Recuperador de teste.",
        de="Test-Retriever.",
        zh="测试检索器。",
    )

    def retrieve(self, query, top_k=None):
        return RetrievalResult([], self.build_trace_node([]))


class _OtherClass:
    """A registered class that does not derive from the required base."""


def _registry():
    return {
        "Bare": {"class": _BareRetriever},
        "Other": {"class": _OtherClass},
    }


# ── resolve_component_class / resolve_subclass ─────────────────────────


def test_resolve_component_class_returns_the_registered_class():
    assert resolve_component_class(_registry(), "Bare") is _BareRetriever


def test_resolve_component_class_raises_for_an_unregistered_name():
    with pytest.raises(RAGComponentNotFoundError):
        resolve_component_class(_registry(), "Missing")


def test_resolve_subclass_reports_an_unregistered_name_as_a_validation_error():
    with pytest.raises(RAGReferenceValidationError, match="is not registered"):
        resolve_subclass(_registry(), "Missing", BaseRetriever, "here")


def test_resolve_subclass_rejects_a_class_outside_the_required_base():
    with pytest.raises(RAGReferenceValidationError, match="must be a BaseRetriever"):
        resolve_subclass(_registry(), "Other", BaseRetriever, "here")


def test_resolve_subclass_returns_a_class_under_the_base():
    assert resolve_subclass(_registry(), "Bare", BaseRetriever, "here") is (
        _BareRetriever
    )


# ── map_params ─────────────────────────────────────────────────────────


def test_map_params_copies_mappings_and_lists_and_keeps_leaves():
    value = {"a": [1, {"b": 2}], "c": (3,)}

    result = map_params(value)

    assert result == value
    assert result is not value
    assert result["a"] is not value["a"]
    assert result["a"][1] is not value["a"][1]
    # Tuples are leaves for the walker, so they are returned as they are.
    assert result["c"] is value["c"]


def test_map_params_hands_references_to_on_ref_and_not_to_on_mapping():
    reference = {"component": "Bare", "params": {"k": 1}}
    refs_seen = []
    mappings_seen = []

    def on_ref(ref, recurse):
        refs_seen.append(ref["component"])
        return "REF"

    def on_mapping(mapping, recurse):
        mappings_seen.append(dict(mapping))
        return {key: recurse(item) for key, item in mapping.items()}

    result = map_params(
        {"x": reference, "y": {"z": 1}},
        on_mapping=on_mapping,
        on_ref=on_ref,
    )

    assert result == {"x": "REF", "y": {"z": 1}}
    assert refs_seen == ["Bare"]
    # The outer mapping and {"z": 1} are plain mappings; the reference is not.
    assert mappings_seen == [{"x": reference, "y": {"z": 1}}, {"z": 1}]


def test_map_params_treats_a_reference_as_a_mapping_without_on_ref():
    reference = {"component": "Bare", "params": {"k": 1}}

    result = map_params(reference)

    assert result == reference
    assert result is not reference


# ── require_int / require_bool ─────────────────────────────────────────


def test_require_int_accepts_an_integer_within_bounds():
    assert require_int(3, "window", minimum=1, maximum=5) == 3


@pytest.mark.parametrize("value", [True, 2.0, "3", None])
def test_require_int_rejects_a_non_integer_without_coercing_it(value):
    with pytest.raises(ValueError, match="'window' must be an integer"):
        require_int(value, "window", minimum=1, maximum=5)


@pytest.mark.parametrize("value", [0, 6])
def test_require_int_rejects_a_value_outside_the_bounds(value):
    with pytest.raises(ValueError, match="'window' must be an integer between 1 and 5"):
        require_int(value, "window", minimum=1, maximum=5)


def test_require_int_without_maximum_only_checks_the_minimum():
    assert require_int(10**6, "top_k", minimum=1) == 10**6
    with pytest.raises(ValueError, match="'top_k' must be an integer >= 1"):
        require_int(0, "top_k", minimum=1)


def test_require_int_raises_the_requested_error_type():
    with pytest.raises(RAGReferenceValidationError):
        require_int("x", "top_k", minimum=1, error=RAGReferenceValidationError)


@pytest.mark.parametrize("value", [0, 1, "false", None])
def test_require_bool_rejects_anything_but_a_real_bool(value):
    with pytest.raises(ValueError, match="'switch' must be a boolean"):
        require_bool(value, "switch")


def test_require_bool_returns_a_real_bool_unchanged():
    assert require_bool(False, "switch") is False


# ── Lifecycle hooks: refuse instead of silently doing nothing ──────────


def test_a_retriever_without_state_refuses_init_model_save_and_load():
    retriever = _BareRetriever()

    with pytest.raises(NotImplementedError, match="init_model"):
        retriever.init_model()
    with pytest.raises(NotImplementedError, match="save"):
        retriever.save()
    with pytest.raises(NotImplementedError, match="load"):
        retriever.load()


def test_a_composite_declares_its_lifecycle_hooks_as_explicit_no_ops():
    composite = SequentialRetriever(children=[])

    assert composite.init_model() is None
    assert composite.save() is None
    assert composite.load() is None


# ── SequentialRetriever without children ───────────────────────────────


def test_sequential_retriever_without_children_refuses_retrieval_top_k():
    with pytest.raises(RAGRetrieverEmptyChildrenError):
        _ = SequentialRetriever(children=[]).retrieval_top_k


def test_sequential_retriever_without_children_refuses_score_chunks():
    with pytest.raises(RAGRetrieverEmptyChildrenError):
        SequentialRetriever(children=[]).score_chunks([1], "query")
