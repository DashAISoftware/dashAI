"""Contracts of the chunk scorer subtype and of composite child parents.

A scorer is a retriever subtype (:class:`ChunkScorer`). Composite children are
checked against the parent class each composite declares, so a child that
cannot provide what its parent needs is rejected when the tree is validated.
"""

import inspect
from typing import Any, Dict, List, Tuple

import pytest

from DashAI.back.core.schema_fields.component_field import declared_component_parent
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.documents import Chunk
from DashAI.back.models.RAG.exceptions import (
    RAGReferenceValidationError,
)
from DashAI.back.models.RAG.RAG_defaults import (
    default_hybrid_retriever,
    default_semantic_retriever,
)
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.capabilities import (
    ChunkScorer,
    ChunkVectorScorer,
)
from DashAI.back.models.RAG.retrievers.composite.agentic_ensemble_retriever import (
    AgenticEnsembleRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.agentic_reranker_retriever import (
    AgenticRerankerRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.agentic_single_retriever import (
    AgenticSingleRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.composite_retriever import (
    CompositeRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.mmr_reranker_retriever import (
    MMRRerankerRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.parallel_retriever import (
    ParallelRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.sequential_retriever import (
    SequentialRetriever,
)
from DashAI.back.models.RAG.retrievers.cross_encoder import (
    SentenceTransformerCrossEncoderRetriever,
)
from DashAI.back.models.RAG.retrievers.dense.dense_embedding_retriever import (
    DenseEmbeddingRetriever,
)
from DashAI.back.models.RAG.retrievers.retrieval_result import RetrievalResult
from DashAI.back.models.RAG.retrievers.retriever_factory import RetrieverFactory
from DashAI.back.models.RAG.retrievers.sparse.bm25_retriever import BM25Retriever
from DashAI.back.models.RAG.retrievers.sparse.tfidf_retriever import TFIDFRetriever

REGISTERED = [
    AgenticEnsembleRetriever,
    AgenticRerankerRetriever,
    AgenticSingleRetriever,
    BM25Retriever,
    DenseEmbeddingRetriever,
    MMRRerankerRetriever,
    ParallelRetriever,
    SentenceTransformerCrossEncoderRetriever,
    SequentialRetriever,
    TFIDFRetriever,
]
REGISTRY: Dict[str, Dict[str, Any]] = {
    klass.__name__: {"class": klass} for klass in REGISTERED
}

DENSE = {"component": "DenseEmbeddingRetriever", "params": {}}
BM25 = {"component": "BM25Retriever", "params": {}}
TFIDF = {"component": "TFIDFRetriever", "params": {}}
PARALLEL = {
    "component": "ParallelRetriever",
    "params": {"children": [dict(BM25), dict(BM25)]},
}


def _composite(component: str, *children: Dict[str, Any]) -> Dict[str, Any]:
    return {"component": component, "params": {"children": list(children)}}


class _Leaf(BaseRetriever):
    """A retriever that returns one chunk and its trace node."""

    HONORS_TOP_K = True

    DESCRIPTION = MultilingualString(
        en="Test retriever.",
        es="Recuperador de prueba.",
        pt="Recuperador de teste.",
        de="Testabrufer.",
        zh="测试检索器。",
    )

    def retrieve(self, query: str, top_k: int | None = None):
        chunk = Chunk(id=1, document_id=1, document_position=0, text="t")
        return RetrievalResult([chunk], self.build_trace_node([chunk]))


class TestChunkScorerIsARetrieverSubtype:
    def test_chunk_scorer_derives_from_the_retriever_base(self):
        assert issubclass(ChunkScorer, BaseRetriever)

    def test_scoring_contract_is_abstract_on_the_capability(self):
        assert {"score_chunks", "retrieval_top_k"} <= ChunkScorer.__abstractmethods__

    def test_base_retriever_declares_no_scoring(self):
        assert not hasattr(BaseRetriever, "score_chunks")
        assert not hasattr(CompositeRetriever, "score_chunks")

    def test_parallel_and_ensemble_are_not_scorers(self):
        for klass in (ParallelRetriever, AgenticEnsembleRetriever):
            assert not issubclass(klass, ChunkScorer)
            assert not hasattr(klass, "score_chunks")

    def test_scorer_composites_keep_the_scorer_capability(self):
        for klass in (
            SequentialRetriever,
            MMRRerankerRetriever,
            AgenticRerankerRetriever,
            SentenceTransformerCrossEncoderRetriever,
            DenseEmbeddingRetriever,
            BM25Retriever,
        ):
            assert issubclass(klass, ChunkScorer), klass.__name__

    def test_agentic_single_is_not_a_scorer(self):
        assert not issubclass(AgenticSingleRetriever, ChunkScorer)
        assert not hasattr(AgenticSingleRetriever, "score_chunks")

    def test_retrieve_declares_top_k_on_the_base(self):
        import inspect

        parameter = inspect.signature(BaseRetriever.retrieve).parameters["top_k"]
        assert parameter.default is None

    def test_chunk_vectors_are_abstract_on_the_vector_scorer(self):
        assert issubclass(ChunkVectorScorer, ChunkScorer)
        assert "get_chunk_vectors" in ChunkVectorScorer.__abstractmethods__

    def test_dense_keyword_and_cross_encoder_retrievers_provide_chunk_vectors(self):
        for klass in (
            DenseEmbeddingRetriever,
            BM25Retriever,
            TFIDFRetriever,
            SentenceTransformerCrossEncoderRetriever,
        ):
            assert issubclass(klass, ChunkVectorScorer), klass.__name__

    def test_fusing_and_agentic_composites_provide_no_chunk_vectors(self):
        for klass in (
            ParallelRetriever,
            SequentialRetriever,
            MMRRerankerRetriever,
            AgenticSingleRetriever,
            AgenticRerankerRetriever,
            AgenticEnsembleRetriever,
        ):
            assert not issubclass(klass, ChunkVectorScorer), klass.__name__
            assert not hasattr(klass, "get_chunk_vectors"), klass.__name__


class TestRetrieve:
    def test_returns_a_retrieval_result(self):
        result = _Leaf().retrieve("query")

        assert isinstance(result, RetrievalResult)
        assert [chunk.id for chunk in result.chunks] == [1]
        assert result.trace["name"] == "_Leaf"

    def test_forwards_keyword_arguments_to_retrieve(self):
        seen: List[Tuple[str, Any]] = []

        class _Recording(_Leaf):
            HONORS_TOP_K = True

            def retrieve(self, query, top_k=None):
                seen.append((query, top_k))
                return RetrievalResult([], self.build_trace_node([]))

        _Recording().retrieve("query", top_k=3)

        assert seen == [("query", 3)]


class TestChildParentsAtValidation:
    def test_sequential_accepts_any_first_child_then_scorers(self):
        BaseRetriever.validate_tree(
            _composite("SequentialRetriever", PARALLEL, DENSE), REGISTRY
        )

    def test_sequential_rejects_a_non_scorer_after_the_first_child(self):
        with pytest.raises(RAGReferenceValidationError, match="ChunkScorer"):
            BaseRetriever.validate_tree(
                _composite("SequentialRetriever", DENSE, PARALLEL), REGISTRY
            )

    @pytest.mark.parametrize(
        "child",
        [
            DENSE,
            BM25,
            TFIDF,
            _composite("SentenceTransformerCrossEncoderRetriever", BM25),
        ],
        ids=["dense", "bm25", "tfidf", "cross_encoder"],
    )
    def test_mmr_accepts_a_child_with_chunk_vectors(self, child):
        BaseRetriever.validate_tree(_composite("MMRRerankerRetriever", child), REGISTRY)

    def test_mmr_rejects_a_child_without_chunk_vectors(self):
        with pytest.raises(RAGReferenceValidationError, match="ChunkVectorScorer"):
            BaseRetriever.validate_tree(
                _composite("MMRRerankerRetriever", PARALLEL), REGISTRY
            )
        with pytest.raises(RAGReferenceValidationError, match="ChunkVectorScorer"):
            BaseRetriever.validate_tree(
                _composite(
                    "MMRRerankerRetriever",
                    _composite("SequentialRetriever", DENSE, BM25),
                ),
                REGISTRY,
            )

    def test_agentic_single_accepts_any_retriever_child(self):
        BaseRetriever.validate_tree(
            _composite("AgenticSingleRetriever", DENSE), REGISTRY
        )
        BaseRetriever.validate_tree(
            _composite("AgenticSingleRetriever", PARALLEL), REGISTRY
        )
        BaseRetriever.validate_tree(
            _composite("AgenticSingleRetriever", default_hybrid_retriever()),
            REGISTRY,
        )

    def test_agentic_single_is_refused_where_a_scorer_is_required(self):
        agentic_single = _composite("AgenticSingleRetriever", DENSE)
        with pytest.raises(RAGReferenceValidationError, match="ChunkScorer"):
            BaseRetriever.validate_tree(
                _composite("AgenticRerankerRetriever", agentic_single), REGISTRY
            )
        with pytest.raises(RAGReferenceValidationError, match="ChunkScorer"):
            BaseRetriever.validate_tree(
                _composite("SequentialRetriever", DENSE, agentic_single),
                REGISTRY,
            )
        with pytest.raises(RAGReferenceValidationError, match="ChunkVectorScorer"):
            BaseRetriever.validate_tree(
                _composite("MMRRerankerRetriever", agentic_single), REGISTRY
            )

    def test_agentic_reranker_requires_a_scorer_child(self):
        with pytest.raises(RAGReferenceValidationError, match="ChunkScorer"):
            BaseRetriever.validate_tree(
                _composite("AgenticRerankerRetriever", PARALLEL), REGISTRY
            )

    def test_nested_misplaced_child_is_found_at_its_own_level(self):
        nested = _composite(
            "SequentialRetriever", DENSE, _composite("MMRRerankerRetriever", PARALLEL)
        )
        with pytest.raises(RAGReferenceValidationError, match="MMRRerankerRetriever"):
            BaseRetriever.validate_tree(nested, REGISTRY)

    def test_missing_params_or_children_are_rejected(self):
        with pytest.raises(RAGReferenceValidationError, match="component reference"):
            BaseRetriever.validate_tree({"component": "SequentialRetriever"}, REGISTRY)
        with pytest.raises(RAGReferenceValidationError, match="children"):
            BaseRetriever.validate_tree(
                {"component": "SequentialRetriever", "params": {}}, REGISTRY
            )

    def test_a_composite_with_non_list_children_is_rejected(self):
        with pytest.raises(RAGReferenceValidationError, match="children"):
            BaseRetriever.validate_tree(
                {"component": "SequentialRetriever", "params": {"children": "x"}},
                REGISTRY,
            )

    def test_a_child_without_a_component_name_is_rejected(self):
        with pytest.raises(RAGReferenceValidationError, match="component"):
            BaseRetriever.validate_tree(
                _composite("SequentialRetriever", DENSE, {"params": {}}), REGISTRY
            )

    def test_an_unregistered_child_is_reported(self):
        with pytest.raises(RAGReferenceValidationError):
            BaseRetriever.validate_tree(
                _composite(
                    "SequentialRetriever",
                    DENSE,
                    {"component": "Missing", "params": {}},
                ),
                REGISTRY,
            )


class TestFactoryRefusesMisplacedChildren:
    def test_validate_composite_rejects_a_non_scorer_in_the_cascade(self):
        factory = RetrieverFactory(
            registry=REGISTRY, RAG_path="", chunks={}, documents=None
        )

        with pytest.raises(RAGReferenceValidationError, match="ChunkScorer"):
            factory.validate_composite(
                SequentialRetriever,
                {"children": [dict(DENSE), dict(PARALLEL)]},
            )


class TestChildParentDeclarations:
    def test_schema_parents_are_read_from_the_component_fields(self):
        assert (
            declared_component_parent(
                MMRRerankerRetriever.SCHEMA.model_fields["children"].annotation
            )
            == "ChunkVectorScorer"
        )
        assert (
            declared_component_parent(
                AgenticSingleRetriever.SCHEMA.model_fields["children"].annotation
            )
            == "BaseRetriever"
        )

    def test_sequential_positions_have_their_own_parent(self):
        assert SequentialRetriever.child_parent(0) is BaseRetriever
        assert SequentialRetriever.child_parent(1) is ChunkScorer

    def test_sequential_schema_shows_base_retriever_for_every_position(self):
        assert (
            declared_component_parent(
                SequentialRetriever.SCHEMA.model_fields["children"].annotation
            )
            == SequentialRetriever.FIRST_CHILD_PARENT.__name__
        )

    def test_schema_parent_names_match_the_class_declaration(self):
        for klass in (
            ParallelRetriever,
            MMRRerankerRetriever,
            AgenticSingleRetriever,
            AgenticRerankerRetriever,
            AgenticEnsembleRetriever,
            SentenceTransformerCrossEncoderRetriever,
        ):
            schema_parent = declared_component_parent(
                klass.SCHEMA.model_fields["children"].annotation
            )
            assert schema_parent == klass.CHILD_PARENT.__name__, klass.__name__

    def test_retrieve_takes_only_top_k_as_an_override(self):
        for klass in (
            DenseEmbeddingRetriever,
            BM25Retriever,
            ParallelRetriever,
            SequentialRetriever,
            MMRRerankerRetriever,
            AgenticSingleRetriever,
            AgenticRerankerRetriever,
            AgenticEnsembleRetriever,
            SentenceTransformerCrossEncoderRetriever,
        ):
            parameters = list(inspect.signature(klass.retrieve).parameters)
            assert parameters == ["self", "query", "top_k"], klass.__name__

    def test_a_field_without_a_component_is_refused(self):
        with pytest.raises(ValueError, match="exactly one component field"):
            declared_component_parent(int)

    def test_the_default_children_of_the_agentic_composites(self):
        single = AgenticSingleRetriever.get_schema()["properties"]["children"]
        reranker = AgenticRerankerRetriever.get_schema()["properties"]["children"]
        assert single["placeholder"] == [default_hybrid_retriever()]
        assert reranker["placeholder"] == [default_semantic_retriever()]
