"""Tests for the retriever schema-summary contract."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Dict

from DashAI.back.converters.hugging_face.text_embedding import (
    ParaphraseMultilingualMiniLML12V2Embedding,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.composite.parallel_retriever import (
    ParallelRetriever,
)
from DashAI.back.models.RAG.retrievers.dense.dense_embedding_retriever import (
    DenseEmbeddingRetriever,
)
from DashAI.back.models.RAG.retrievers.retrieval_result import RetrievalResult
from DashAI.back.models.RAG.retrievers.similarity import CosineSimilarity
from DashAI.back.models.RAG.retrievers.sparse.bm25_retriever import BM25Retriever
from DashAI.back.models.RAG.retrievers.sparse.tfidf_retriever import TFIDFRetriever
from tests.back.RAG.vector_database_refs import in_memory_database


def test_base_retriever_declares_no_schema_summary_parameters():
    """The abstract base exposes no schema-summary metadata."""
    assert BaseRetriever.get_schema_summary_parameters() == {}
    assert "schema_summary_parameters" not in BaseRetriever.get_metadata()


def test_bm25_metadata_exposes_schema_summary_parameters():
    """BM25 publishes the k1/b/similarity/top-k display labels and paths."""
    assert BM25Retriever.get_metadata()["schema_summary_parameters"] == {
        "k1": "k1",
        "b": "b",
        "similarity_function": "similarity_function",
        "top_k": "top_k",
    }


def test_dense_embedding_metadata_exposes_nested_parameter_path():
    """The dense embedding retriever points at the nested embedding model."""
    assert DenseEmbeddingRetriever.get_metadata()["schema_summary_parameters"] == {
        "embedding_model": "embedding_model",
        "vector_database": "vector_database",
        "similarity_metric": "vector_database.similarity_metric",
        "top_k": "top_k",
    }


class _Unit(BaseRetriever):
    """Minimal unit retriever with a top-k summary parameter."""

    HONORS_TOP_K = True

    @classmethod
    def _get_main_parameters(cls) -> Dict[str, str]:
        return {"top_k": "top_k"}

    DESCRIPTION = MultilingualString(
        en="Test retriever.",
        es="Recuperador de prueba.",
        pt="Recuperador de teste.",
        de="Testabrufer.",
        zh="测试检索器。",
    )

    def retrieve(self, query, top_k: int | None = None) -> RetrievalResult:
        return RetrievalResult([], self.build_trace_node([]))

    def score_chunks(self, chunk_ids, query):
        return []

    @property
    def retrieval_top_k(self) -> int:
        return 5


def test_unit_summary_resolves_params_and_omits_children():
    """A unit summary resolves its path and has no ``children`` key."""
    retriever = _Unit(top_k=5)
    retriever.set_trace_params({"top_k": 5})

    summary = retriever.get_schema_summary()

    assert summary == {"class": "_Unit", "params": {"top_k": 5}}
    assert json.dumps(summary)


def test_nested_component_path_is_resolved():
    """A dotted path descends into component-ref ``params``."""

    class _Nested(BaseRetriever):
        HONORS_TOP_K = True

        @classmethod
        def _get_main_parameters(cls) -> Dict[str, str]:
            return {"embedding_model": "embedding_model.batch_size"}

        DESCRIPTION = MultilingualString(
            en="Test retriever.",
            es="Recuperador de prueba.",
            pt="Recuperador de teste.",
            de="Testabrufer.",
            zh="测试检索器。",
        )

        def retrieve(self, query, top_k: int | None = None):
            return RetrievalResult([], self.build_trace_node([]))

        def score_chunks(self, chunk_ids, query):
            return []

    retriever = _Nested(
        embedding_model={
            "component": "ParaphraseMultilingualMiniLML12V2Embedding",
            "params": {"batch_size": 16},
        }
    )

    retriever.set_trace_params(
        {
            "embedding_model": {
                "component": "ParaphraseMultilingualMiniLML12V2Embedding",
                "params": {"batch_size": 16},
            }
        }
    )
    assert retriever.get_schema_summary()["params"] == {"embedding_model": 16}


def test_nested_path_resolves_from_factory_trace_params():
    """A factory snapshot resolves nested component-ref parameters."""

    class _FactoryNested(BaseRetriever):
        HONORS_TOP_K = True

        @classmethod
        def _get_main_parameters(cls) -> Dict[str, str]:
            return {"embedding_model": "embedding_model.batch_size"}

        DESCRIPTION = MultilingualString(
            en="Test retriever.",
            es="Recuperador de prueba.",
            pt="Recuperador de teste.",
            de="Testabrufer.",
            zh="测试检索器。",
        )

        def retrieve(self, query, top_k: int | None = None):
            return RetrievalResult([], self.build_trace_node([]))

        def score_chunks(self, chunk_ids, query):
            return []

    retriever = _FactoryNested()
    retriever.set_trace_params(
        {
            "embedding_model": {
                "component": "ParaphraseMultilingualMiniLML12V2Embedding",
                "params": {"batch_size": 64},
            }
        }
    )

    assert retriever.get_schema_summary()["params"] == {"embedding_model": 64}


def test_component_ref_path_renders_the_nested_class_name():
    """A path ending on a component reference summarizes its class name.

    This mirrors the ``{component_param}`` placeholder contract of the
    representation and the frontend's ``resolveParamValue``.
    """

    class _Ref(BaseRetriever):
        HONORS_TOP_K = True

        @classmethod
        def _get_main_parameters(cls) -> Dict[str, str]:
            return {"embedding_model": "embedding_model"}

        DESCRIPTION = MultilingualString(
            en="Test retriever.",
            es="Recuperador de prueba.",
            pt="Recuperador de teste.",
            de="Testabrufer.",
            zh="测试检索器。",
        )

        def retrieve(self, query, top_k: int | None = None):
            return RetrievalResult([], self.build_trace_node([]))

        def score_chunks(self, chunk_ids, query):
            return []

    retriever = _Ref(
        embedding_model={
            "component": "BagOfWordsConverter",
            "params": {"max_features": None},
        }
    )

    retriever.set_trace_params(
        {
            "embedding_model": {
                "component": "BagOfWordsConverter",
                "params": {"max_features": None},
            }
        }
    )
    assert retriever.get_schema_summary()["params"] == {
        "embedding_model": "BagOfWordsConverter"
    }


def test_unresolvable_path_is_omitted():
    """A path that cannot be resolved is omitted instead of emitted as None."""

    class _Missing(BaseRetriever):
        HONORS_TOP_K = True

        @classmethod
        def _get_main_parameters(cls) -> Dict[str, str]:
            return {"missing": "does.not.exist", "top_k": "top_k"}

        DESCRIPTION = MultilingualString(
            en="Test retriever.",
            es="Recuperador de prueba.",
            pt="Recuperador de teste.",
            de="Testabrufer.",
            zh="测试检索器。",
        )

        def retrieve(self, query, top_k: int | None = None):
            return RetrievalResult([], self.build_trace_node([]))

        def score_chunks(self, chunk_ids, query):
            return []

    retriever = _Missing(top_k=3)
    retriever.set_trace_params({"top_k": 3})
    summary = retriever.get_schema_summary()

    assert summary["params"] == {"top_k": 3}


def test_direct_bm25_summary_includes_similarity_and_top_k():
    """Directly constructed BM25 resolves weighting, similarity and top-k."""
    retriever = BM25Retriever(
        vectorizer=SimpleNamespace(vectorizer=object()),
        k1=1.5,
        b=0.75,
        delta=0.0,
        similarity_function=CosineSimilarity(),
        top_k=5,
    )

    retriever.set_trace_params(
        {
            "k1": 1.5,
            "b": 0.75,
            "similarity_function": {"component": "CosineSimilarity", "params": {}},
            "top_k": 5,
        }
    )
    summary = retriever.get_schema_summary()

    assert summary["params"] == {
        "k1": 1.5,
        "b": 0.75,
        "similarity_function": "CosineSimilarity",
        "top_k": 5,
    }


def test_direct_tfidf_summary_resolves_similarity_and_top_k():
    """Directly constructed TF-IDF resolves both summary paths."""
    vectorizer = SimpleNamespace(model=object())
    retriever = TFIDFRetriever(
        vectorizer=vectorizer,
        similarity_function=CosineSimilarity(),
        top_k=7,
    )

    retriever.set_trace_params(
        {
            "similarity_function": {"component": "CosineSimilarity", "params": {}},
            "top_k": 7,
        }
    )
    summary = retriever.get_schema_summary()

    assert summary["params"] == {"similarity_function": "CosineSimilarity", "top_k": 7}


def test_direct_dense_embedding_summary_resolves_nested_and_top_k():
    """Directly constructed dense embedding resolves the nested model path.

    The embedding converter *is* the model, so the summary shows its class name
    rather than a parameter of an obsolete ``model_name`` field.
    """
    retriever = DenseEmbeddingRetriever(
        embedding_model=ParaphraseMultilingualMiniLML12V2Embedding(),
        vector_database=in_memory_database(),
        top_k=3,
    )

    retriever.set_trace_params(
        {
            "embedding_model": {
                "component": "ParaphraseMultilingualMiniLML12V2Embedding",
                "params": {},
            },
            "vector_database": {
                "component": "InMemoryVectorDatabase",
                "params": {
                    "similarity_metric": {"component": "CosineSimilarity", "params": {}}
                },
            },
            "top_k": 3,
        }
    )
    summary = retriever.get_schema_summary()

    assert summary["params"] == {
        "embedding_model": "ParaphraseMultilingualMiniLML12V2Embedding",
        "vector_database": "InMemoryVectorDatabase",
        "similarity_metric": "CosineSimilarity",
        "top_k": 3,
    }


def test_composite_summary_recurses_and_serializes_enums():
    """A composite nests child summaries and converts enum values."""
    parallel = ParallelRetriever(
        children=[_Unit(top_k=1), _Unit(top_k=2)], merge_strategy="round_robin"
    )
    parallel.set_trace_params({"merge_strategy": "round_robin"})
    for child, top_k in zip(parallel.get_children(), (1, 2), strict=True):
        child.set_trace_params({"top_k": top_k})

    summary = parallel.get_schema_summary()

    assert summary["class"] == "ParallelRetriever"
    assert summary["params"] == {"merge_strategy": "round_robin"}
    assert [child["class"] for child in summary["children"]] == ["_Unit", "_Unit"]
    assert summary["children"][1]["params"] == {"top_k": 2}
    assert json.dumps(summary)


def test_direct_construction_without_a_snapshot_has_an_empty_summary():
    """Without the factory there is no snapshot, so no parameter resolves."""
    retriever = _Unit(top_k=5)

    assert retriever.get_schema_summary() == {"class": "_Unit", "params": {}}
    assert retriever.render_representation() is None
