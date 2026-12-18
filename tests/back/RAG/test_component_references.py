"""Contracts of the shared RAG reference helpers and the loud-failure rules.

These tests cover the one lookup of a referenced component
(``resolve_component_class`` and its validation wrapper ``resolve_subclass``),
the one params-tree walker (``map_params``), the one translation of the core's
component errors (``core_errors_as``), the one lenient integer parser
(``coerce_int``), and the retriever lifecycle hooks that must refuse instead of
silently doing nothing.
"""

import pytest

from DashAI.back.config_object import ConfigObject
from DashAI.back.core.schema_fields import BaseSchema
from DashAI.back.core.schema_fields.utils import (
    ComponentFamilyError,
    ComponentFieldError,
    ComponentNotRegisteredError,
    ComponentSchemaError,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.chunking_models.chunking_model_factory import (
    _CHUNKING_ERRORS,
)
from DashAI.back.models.RAG.component_references import (
    CoreErrorTypes,
    core_errors_as,
    map_params,
    resolve_component_class,
    resolve_rag_component_class,
    resolve_subclass,
    validate_rag_component_class,
)
from DashAI.back.models.RAG.exceptions import (
    RAGComponentNotFoundError,
    RAGReferenceValidationError,
    RAGRetrieverEmptyChildrenError,
    RAGRetrieverEvaluationError,
    RAGTransformationConfigError,
)
from DashAI.back.models.RAG.llm_factory import _LLM_ERRORS
from DashAI.back.models.RAG.prompts.prompt_factory import _PROMPT_ERRORS
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.composite.sequential_retriever import (
    SequentialRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.structured_output import coerce_int
from DashAI.back.models.RAG.retrievers.retrieval_result import RetrievalResult
from DashAI.back.models.RAG.retrievers.retriever_factory import _RETRIEVER_ERRORS
from DashAI.back.models.RAG.retrievers.vector_database.base_vector_database import (
    _METRIC_ERRORS,
)
from DashAI.back.models.RAG.transformation.transformation_factory import (
    _TRANSFORMATION_ERRORS,
)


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


# ── coerce_int: lenient parsing of decoded LLM output ──────────────────


def test_coerce_int_returns_a_valid_integer_within_the_minimum():
    assert coerce_int(3, 1) == 3


@pytest.mark.parametrize("value", [True, 3.0, "٣", 0])
def test_coerce_int_yields_none_for_non_integers_and_out_of_range_values(value):
    assert coerce_int(value, 1) is None


def test_coerce_int_parses_an_ascii_digit_string_by_default():
    assert coerce_int("3", 1) == 3


def test_coerce_int_rejects_a_digit_string_when_strings_are_not_allowed():
    assert coerce_int("3", 1, allow_digit_string=False) is None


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


def test_coerce_int_treats_an_oversized_digit_string_as_malformed():
    # Beyond the interpreter's integer-string limit ``int()`` raises; model
    # output that long is malformed like any other, so the result is ``None``.
    assert coerce_int("9" * 5000, 1) is None


# ── Core error translation ─────────────────────────────────────────────

_CORE_ERRORS = CoreErrorTypes(
    not_registered=RAGComponentNotFoundError,
    family=RAGRetrieverEvaluationError,
    field=RAGReferenceValidationError,
)


def test_core_errors_as_passes_a_clean_block_through():
    with core_errors_as(_CORE_ERRORS):
        pass


def test_core_errors_as_maps_an_unregistered_name_and_keeps_the_cause():
    with (
        pytest.raises(RAGComponentNotFoundError, match="missing") as raised,
        core_errors_as(_CORE_ERRORS),
    ):
        raise ComponentNotRegisteredError("Component 'missing' is not registered.")

    assert isinstance(raised.value.__cause__, ComponentNotRegisteredError)


def test_core_errors_as_maps_a_wrong_family_to_the_family_type():
    with (
        pytest.raises(RAGRetrieverEvaluationError, match="must be a Base"),
        core_errors_as(_CORE_ERRORS),
    ):
        raise ComponentFamilyError("Component 'x' must be a Base.")


def test_core_errors_as_maps_other_field_errors_to_the_field_type():
    with (
        pytest.raises(RAGReferenceValidationError, match="reference"),
        core_errors_as(_CORE_ERRORS),
    ):
        raise ComponentFieldError("'vectorizer' must be a component reference.")


def test_core_errors_as_lets_an_unmapped_field_error_propagate_unchanged():
    errors = CoreErrorTypes(
        not_registered=RAGComponentNotFoundError,
        family=RAGRetrieverEvaluationError,
        field=None,
    )

    with (
        pytest.raises(ComponentFieldError) as raised,
        core_errors_as(errors),
    ):
        raise ComponentFieldError("'vectorizer' must be a component reference.")

    assert type(raised.value) is ComponentFieldError


def test_resolve_rag_component_class_returns_a_class_of_the_family():
    resolved = resolve_rag_component_class(
        _registry(),
        "Bare",
        family="BaseRetriever",
        where="the test",
        errors=_CORE_ERRORS,
    )

    assert resolved is _BareRetriever


def test_resolve_rag_component_class_maps_an_unregistered_name():
    with pytest.raises(RAGComponentNotFoundError, match="missing"):
        resolve_rag_component_class(
            _registry(),
            "missing",
            family="BaseRetriever",
            where="the test",
            errors=_CORE_ERRORS,
        )


def test_resolve_rag_component_class_maps_a_class_outside_the_family():
    with pytest.raises(RAGRetrieverEvaluationError, match="BaseRetriever"):
        resolve_rag_component_class(
            _registry(),
            "Other",
            family="BaseRetriever",
            where="the test",
            errors=_CORE_ERRORS,
        )


# ── Class-based schema validation, for every family's factory ──────────


class _DeclaredSchema(BaseSchema):
    """Schema a test class declares as its own."""


class _SchemalessComponent(ConfigObject):
    """A registered class that keeps the empty base ``SCHEMA``."""


@pytest.mark.parametrize(
    ("errors", "expected"),
    [
        (_LLM_ERRORS, ComponentSchemaError),
        (_PROMPT_ERRORS, ComponentSchemaError),
        (_CHUNKING_ERRORS, ComponentSchemaError),
        (_METRIC_ERRORS, ComponentSchemaError),
        (_TRANSFORMATION_ERRORS, RAGTransformationConfigError),
        (_RETRIEVER_ERRORS, RAGReferenceValidationError),
    ],
    ids=["llm", "prompt", "chunking", "metric", "transformation", "retriever"],
)
def test_each_family_factory_rejects_a_class_without_its_own_schema(errors, expected):
    with pytest.raises(expected, match="does not declare its own SCHEMA") as raised:
        validate_rag_component_class(
            _SchemalessComponent, {}, where="the test", errors=errors
        )

    assert type(raised.value) is expected


def test_validate_rag_component_class_returns_the_schema_of_a_declaring_class():
    class _Declaring(ConfigObject):
        """A class that declares its own schema."""

        SCHEMA = _DeclaredSchema

    validated = validate_rag_component_class(
        _Declaring, {}, where="the test", errors=_RETRIEVER_ERRORS
    )

    assert isinstance(validated, _DeclaredSchema)
