"""Construction contracts of the retriever factory.

Covers the single composite construction path (validate once, then assemble),
infrastructure injection and persistence enforcement on the factory path, the
per-child persistence resolver, and the early errors for classes that declare
no schema or persistence family.
"""

import copy
from typing import Any

import pytest
from pydantic import ValidationError

from DashAI.back.core.schema_fields import (
    BaseSchema,
    component_field,
    none_type,
    schema_field,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.models.RAG.exceptions import (
    RAGComponentNotFoundError,
    RAGReferenceValidationError,
    RAGRetrieverError,
    RAGRetrieverMissingParameterError,
)
from DashAI.back.models.RAG.prompts.evaluation import AgenticRetrieverPrompt
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.composite.composite_retriever import (
    CompositeRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.parallel_retriever import (
    ParallelRetriever,
)
from DashAI.back.models.RAG.retrievers.persistence import (
    CompositePersistence,
    DensePersistence,
    SparsePersistence,
)
from DashAI.back.models.RAG.retrievers.retrieval_result import RetrievalResult
from DashAI.back.models.RAG.retrievers.retriever_factory import (
    RetrieverFactory,
)
from DashAI.back.models.RAG.retrievers.sparse.bm25_retriever import BM25Retriever
from DashAI.back.models.RAG.retrievers.unit_retriever import UnitRetriever

RAG_PATH = "C:/tmp/rag"

#: Complete converter params: a nested component is validated against its schema.
BOW_PARAMS: dict[str, Any] = {
    "max_features": None,
    "lowercase": True,
    "strip_accents": None,
    "analyzer": "word",
    "stop_words": None,
    "custom_stop_words": None,
    "lower_bound_ngrams": 1,
    "upper_bound_ngrams": 1,
    "min_df": 0.0,
    "max_df": 1.0,
}

BM25_PARAMS: dict[str, Any] = {
    "vectorizer": {
        "component": "BagOfWordsConverter",
        "params": dict(BOW_PARAMS),
    },
    "k1": 1.5,
    "b": 0.75,
    "delta": 0.0,
    "similarity_function": {"component": "CosineSimilarity", "params": {}},
    "top_k": 5,
}


class _EmptySchema(BaseSchema):
    """Schema of the stub retrievers below, which declare no parameters."""


class _LeafComposite(CompositeRetriever):
    """Childless composite with its own empty schema."""

    CHILD_PARENT = BaseRetriever

    HONORS_TOP_K = True

    SCHEMA = _EmptySchema

    DESCRIPTION = MultilingualString(
        en="Test retriever.",
        es="Recuperador de prueba.",
        pt="Recuperador de teste.",
        de="Testabrufer.",
        zh="测试检索器。",
    )

    def retrieve(self, query: str, top_k: int | None = None) -> RetrievalResult:
        """Return nothing; only construction is under test."""
        return RetrievalResult([], self.build_trace_node([]))

    def score_chunks(self, chunk_ids: list[int], query: str) -> list:
        """Return no scores."""
        return []

    @property
    def retrieval_top_k(self) -> int:
        """Return a fixed top-k."""
        return 1


class _SchemalessComposite(CompositeRetriever):
    """Composite that forgot to declare its own SCHEMA."""

    CHILD_PARENT = BaseRetriever
    HONORS_TOP_K = True

    DESCRIPTION = MultilingualString(
        en="Test retriever.",
        es="Recuperador de prueba.",
        pt="Recuperador de teste.",
        de="Testabrufer.",
        zh="测试检索器。",
    )

    def retrieve(self, query: str, top_k: int | None = None) -> RetrievalResult:
        """Return nothing; only construction is under test."""
        return RetrievalResult([], self.build_trace_node([]))

    def score_chunks(self, chunk_ids: list[int], query: str) -> list:
        """Return no scores."""
        return []

    @property
    def retrieval_top_k(self) -> int:
        """Return a fixed top-k."""
        return 1


class _PromptSchema(BaseSchema):
    """Schema of a composite whose ``prompt`` belongs to the evaluation family."""

    prompt: schema_field(
        component_field(parent=AgenticRetrieverPrompt.__name__),
        placeholder={},
        description="",
    )  # type: ignore


class _OptionalPromptSchema(BaseSchema):
    """Schema of a composite whose ``prompt`` is an optional component field."""

    prompt: schema_field(
        none_type(component_field(parent=AgenticRetrieverPrompt.__name__)),
        placeholder={},
        description="",
    )  # type: ignore


class _UnknownFamilySchema(BaseSchema):
    """Schema of a composite whose nested field declares a family nobody registers."""

    judge: schema_field(
        component_field(parent="NoSuchFamily"),
        placeholder={},
        description="",
    )  # type: ignore


class _PromptComposite(_LeafComposite):
    """Composite whose schema declares a ``prompt`` component field."""

    SCHEMA = _PromptSchema


class _OptionalPromptComposite(_LeafComposite):
    """Composite whose schema declares an optional ``prompt`` component field."""

    SCHEMA = _OptionalPromptSchema


class _UnknownFamilyComposite(_LeafComposite):
    """Composite whose schema declares a nested field of an unknown family."""

    SCHEMA = _UnknownFamilySchema


class _UnitWithoutPersistence(UnitRetriever):
    """Unit retriever that does not declare its persistence family."""

    HONORS_TOP_K = True

    SCHEMA = _EmptySchema

    DESCRIPTION = MultilingualString(
        en="Test retriever.",
        es="Recuperador de prueba.",
        pt="Recuperador de teste.",
        de="Testabrufer.",
        zh="测试检索器。",
    )

    def retrieve(self, query: str, top_k: int | None = None) -> RetrievalResult:
        """Return nothing; only construction is under test."""
        return RetrievalResult([], self.build_trace_node([]))

    def score_chunks(self, chunk_ids: list[int], query: str) -> list:
        """Return no scores."""
        return []


class _UnitWithoutSchema(UnitRetriever):
    """Unit retriever that forgot to declare its own SCHEMA."""

    HONORS_TOP_K = True

    PERSISTENCE_TYPE = SparsePersistence

    DESCRIPTION = MultilingualString(
        en="Test retriever.",
        es="Recuperador de prueba.",
        pt="Recuperador de teste.",
        de="Testabrufer.",
        zh="测试检索器。",
    )

    def retrieve(self, query: str, top_k: int | None = None) -> RetrievalResult:
        """Return nothing; only construction is under test."""
        return RetrievalResult([], self.build_trace_node([]))

    def score_chunks(self, chunk_ids: list[int], query: str) -> list:
        """Return no scores."""
        return []


def _registry() -> ComponentRegistry:
    """Build a registry with the stubs and the real BM25 child and its parts."""
    from DashAI.back.converters.scikit_learn.bag_of_words import BagOfWordsConverter
    from DashAI.back.models.RAG.retrievers.similarity import CosineSimilarity

    registry = ComponentRegistry()
    for component in (
        _LeafComposite,
        _SchemalessComposite,
        _UnitWithoutPersistence,
        _UnitWithoutSchema,
        _PromptComposite,
        ParallelRetriever,
        BM25Retriever,
        BagOfWordsConverter,
        CosineSimilarity,
    ):
        registry.register_component(component)
    return registry


def _bm25_child() -> dict[str, Any]:
    """Return a nested reference to a real BM25 unit retriever."""
    return {"component": "BM25Retriever", "params": copy.deepcopy(BM25_PARAMS)}


# ---------------------------------------------------------------------------
# composite construction path
# ---------------------------------------------------------------------------


def test_factory_injects_infra_into_a_composite():
    factory = RetrieverFactory(_registry(), RAG_PATH, {})
    persistence = CompositePersistence()

    model = factory.create_composite(
        _LeafComposite, {"children": []}, persistence
    ).model

    assert model.env_RAG_path == RAG_PATH
    assert model.chunks == {}
    assert model.persistence is persistence


def test_create_composite_does_not_mutate_the_caller_params():
    factory = RetrieverFactory(
        _registry(),
        RAG_PATH,
        {},
        persistence_resolver=lambda model_class, params: SparsePersistence(None),
    )
    params = {
        "children": [_bm25_child(), _bm25_child()],
        "merge_strategy": "round_robin",
    }
    before = copy.deepcopy(params)

    factory.create_composite(ParallelRetriever, params)

    assert params == before


def test_composite_without_children_key_fails_loudly():
    factory = RetrieverFactory(_registry(), RAG_PATH, {})

    with pytest.raises(RAGReferenceValidationError, match="children"):
        factory.create_composite(_LeafComposite, {})


def test_composite_rejects_persistence_of_another_family_on_the_factory_path():
    factory = RetrieverFactory(_registry(), RAG_PATH, {})

    with pytest.raises(TypeError, match="CompositePersistence"):
        factory.create_composite(
            _LeafComposite,
            {"children": []},
            SparsePersistence(model_dir=None),  # type: ignore[arg-type]
        )


def test_validate_then_assemble_builds_the_same_composite_as_create():
    factory = RetrieverFactory(_registry(), RAG_PATH, {})
    params = {
        "children": [_bm25_child(), _bm25_child()],
        "merge_strategy": "interleave",
    }

    validated = factory.validate_composite(ParallelRetriever, params)
    child_results = [
        factory.create(
            "BM25Retriever",
            copy.deepcopy(BM25_PARAMS),
            SparsePersistence(model_dir=None),
        ).model
        for _ in range(2)
    ]
    assembled = factory.assemble_composite(ParallelRetriever, validated, child_results)

    assert isinstance(assembled.model, ParallelRetriever)
    assert len(assembled.model.get_children()) == 2
    assert assembled.model.env_RAG_path == RAG_PATH


# ---------------------------------------------------------------------------
# per-child persistence resolver
# ---------------------------------------------------------------------------


def test_unit_child_receives_persistence_from_the_resolver():
    seen: list[tuple[type, dict]] = []

    def resolver(model_class: type, params: dict) -> SparsePersistence:
        seen.append((model_class, params))
        return SparsePersistence(model_dir=None)

    factory = RetrieverFactory(_registry(), RAG_PATH, {}, persistence_resolver=resolver)
    params = {
        "children": [_bm25_child(), _bm25_child()],
        "merge_strategy": "round_robin",
    }

    model = factory.create_composite(ParallelRetriever, params).model

    assert [cls for cls, _ in seen] == [BM25Retriever, BM25Retriever]
    children = model.get_children()
    assert all(isinstance(child, BM25Retriever) for child in children)
    assert all(isinstance(child.persistence, SparsePersistence) for child in children)


def test_unit_child_without_a_resolver_fails_loudly():
    factory = RetrieverFactory(_registry(), RAG_PATH, {})
    params = {
        "children": [_bm25_child(), _bm25_child()],
        "merge_strategy": "round_robin",
    }

    with pytest.raises(RAGRetrieverMissingParameterError, match="SparsePersistence"):
        factory.create_composite(ParallelRetriever, params)


def test_resolver_returning_the_wrong_family_is_rejected_for_a_child():
    def resolver(model_class: type, params: dict) -> DensePersistence:
        return DensePersistence(matrix_dirs={}, embedding_model_id=None)

    factory = RetrieverFactory(_registry(), RAG_PATH, {}, persistence_resolver=resolver)
    params = {
        "children": [_bm25_child(), _bm25_child()],
        "merge_strategy": "round_robin",
    }

    with pytest.raises(RAGRetrieverMissingParameterError, match="SparsePersistence"):
        factory.create_composite(ParallelRetriever, params)


def test_composite_child_with_wrong_persistence_is_rejected():
    def resolver(model_class: type, params: dict) -> SparsePersistence:
        return SparsePersistence(model_dir=None)

    factory = RetrieverFactory(_registry(), RAG_PATH, {}, persistence_resolver=resolver)
    params = {
        "children": [
            {"component": "_LeafComposite", "params": {"children": []}},
            {"component": "_LeafComposite", "params": {"children": []}},
        ],
        "merge_strategy": "round_robin",
    }

    with pytest.raises(TypeError, match="CompositePersistence"):
        factory.create_composite(ParallelRetriever, params)


# ---------------------------------------------------------------------------
# schema presence
# ---------------------------------------------------------------------------


def test_composite_without_its_own_schema_is_rejected():
    factory = RetrieverFactory(_registry(), RAG_PATH, {})

    with pytest.raises(
        RAGReferenceValidationError, match="does not declare its own SCHEMA"
    ):
        factory.validate_composite(_SchemalessComposite, {"children": []})


def test_unit_without_its_own_schema_is_rejected():
    factory = RetrieverFactory(_registry(), RAG_PATH, {})

    with pytest.raises(
        RAGReferenceValidationError, match="does not declare its own SCHEMA"
    ):
        factory.create_unit(_UnitWithoutSchema, {}, SparsePersistence(model_dir=None))


# ---------------------------------------------------------------------------
# early errors for undeclared schema or persistence family
# ---------------------------------------------------------------------------


def test_unit_without_persistence_type_raises_a_retriever_error():
    factory = RetrieverFactory(_registry(), RAG_PATH, {})

    with pytest.raises(RAGRetrieverError, match="PERSISTENCE_TYPE"):
        factory.create_unit(
            _UnitWithoutPersistence, {}, SparsePersistence(model_dir=None)
        )


def _assemble(model_class: type[CompositeRetriever], params: dict[str, Any]):
    """Validate a composite configuration and assemble it without children."""
    factory = RetrieverFactory(_registry(), RAG_PATH, {})
    validated = factory.validate_composite(model_class, params)
    return factory.assemble_composite(model_class, validated, [])


def test_missing_required_nested_field_is_rejected_by_the_schema():
    with pytest.raises(ValidationError, match=r"prompt\s+Field required"):
        _assemble(_PromptComposite, {"children": []})


@pytest.mark.parametrize(
    ("malformed", "message"),
    [
        ({"params": {}}, r"prompt\.component\s+Field required"),
        (
            "DefaultAgenticRetrieverPrompt",
            r"prompt\s+Input should be a valid dictionary",
        ),
    ],
    ids=["without-component", "not-a-reference"],
)
def test_malformed_nested_reference_fails_loudly(malformed, message):
    with pytest.raises(ValidationError, match=message):
        _assemble(_PromptComposite, {"children": [], "prompt": malformed})


def test_optional_nested_field_set_to_none_is_skipped():
    model = _assemble(_OptionalPromptComposite, {"children": [], "prompt": None}).model

    assert model.params["prompt"] is None


def test_nested_reference_to_an_unregistered_component_is_reported():
    prompt_ref = {"component": "_MissingPrompt", "params": {}}

    with pytest.raises(RAGComponentNotFoundError, match="_MissingPrompt"):
        _assemble(_PromptComposite, {"children": [], "prompt": prompt_ref})


def test_nested_component_of_an_undeclared_family_is_rejected():
    judge = {"component": "CosineSimilarity", "params": {}}

    with pytest.raises(RAGRetrieverError, match="NoSuchFamily"):
        _assemble(_UnknownFamilyComposite, {"children": [], "judge": judge})
