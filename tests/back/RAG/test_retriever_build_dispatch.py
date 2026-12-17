"""Retriever families choose their own factory path and persistence type."""

import pytest

from DashAI.back.models.RAG.exceptions import RAGRetrieverMissingParameterError
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.composite.composite_retriever import (
    CompositeRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.parallel_retriever import (
    ParallelRetriever,
)
from DashAI.back.models.RAG.retrievers.dense.dense_embedding_retriever import (
    DenseEmbeddingRetriever,
)
from DashAI.back.models.RAG.retrievers.persistence import (
    CompositePersistence,
    DensePersistence,
    SparsePersistence,
)
from DashAI.back.models.RAG.retrievers.retriever_factory import RetrieverFactory
from DashAI.back.models.RAG.retrievers.sparse.bm25_retriever import BM25Retriever
from DashAI.back.models.RAG.retrievers.sparse.sparse_retriever import SparseRetriever


class _RecordingFactory:
    """Factory double that records which construction path a class asks for."""

    def __init__(self):
        self.calls = []

    def create_composite(self, model_class, params, persistence):
        self.calls.append(("composite", model_class, params, persistence))
        return "composite-result"

    def create_unit(self, model_class, params, persistence):
        self.calls.append(("unit", model_class, params, persistence))
        return "unit-result"


def test_a_composite_asks_the_factory_for_the_composite_path_with_its_persistence():
    factory = _RecordingFactory()
    params = {"children": []}
    persistence = CompositePersistence()

    result = ParallelRetriever.build_with(factory, params, persistence)

    assert result == "composite-result"
    assert factory.calls == [("composite", ParallelRetriever, params, persistence)]


def test_a_unit_asks_the_factory_for_the_unit_path_with_its_persistence():
    factory = _RecordingFactory()
    persistence = SparsePersistence(model_dir=None)

    result = BM25Retriever.build_with(factory, {}, persistence)

    assert result == "unit-result"
    assert factory.calls == [("unit", BM25Retriever, {}, persistence)]


def test_a_retriever_outside_every_family_cannot_be_built():
    class _Orphan(BaseRetriever):
        pass

    with pytest.raises(NotImplementedError):
        _Orphan.build_with(_RecordingFactory(), {}, None)


def test_each_family_declares_its_persistence_type():
    assert DenseEmbeddingRetriever.PERSISTENCE_TYPE is DensePersistence
    assert SparseRetriever.PERSISTENCE_TYPE is SparsePersistence
    assert CompositeRetriever.PERSISTENCE_TYPE is CompositePersistence


def test_the_factory_rejects_a_unit_built_with_the_wrong_persistence():
    factory = RetrieverFactory({}, "unused", {})

    with pytest.raises(RAGRetrieverMissingParameterError, match="SparsePersistence"):
        factory.create_unit(BM25Retriever, {}, DensePersistence({}, None))


@pytest.mark.parametrize("persistence", [None, CompositePersistence()])
def test_a_composite_accepts_no_persistence_or_its_own(persistence):
    composite = ParallelRetriever(children=[], merge_strategy="round_robin")

    composite.inject_infra(".", {}, persistence)

    assert composite.persistence is persistence


@pytest.mark.parametrize(
    "persistence", [SparsePersistence(model_dir=None), DensePersistence({}, None), "x"]
)
def test_a_composite_rejects_the_persistence_of_another_family(persistence):
    composite = ParallelRetriever(children=[], merge_strategy="round_robin")

    with pytest.raises(TypeError, match="CompositePersistence"):
        composite.inject_infra(".", {}, persistence)


class _RecordingSetupService:
    """Setup service double that records which setup path a class asks for."""

    def __init__(self):
        self.calls = []

    def setup_composite(self, model_class, params):
        self.calls.append(("composite", model_class, params))
        return "composite-result"

    def setup_unit(self, model_class, params):
        self.calls.append(("unit", model_class, params))
        return "unit-result"


def test_a_composite_asks_the_service_for_the_composite_setup_path():
    service = _RecordingSetupService()
    params = {"children": []}

    result = ParallelRetriever.setup_with(service, params)

    assert result == "composite-result"
    assert service.calls == [("composite", ParallelRetriever, params)]


def test_a_unit_asks_the_service_for_the_unit_setup_path():
    service = _RecordingSetupService()

    result = BM25Retriever.setup_with(service, {"top_k": 5})

    assert result == "unit-result"
    assert service.calls == [("unit", BM25Retriever, {"top_k": 5})]


def test_a_retriever_outside_every_family_cannot_be_set_up():
    class _Orphan(BaseRetriever):
        pass

    with pytest.raises(NotImplementedError):
        _Orphan.setup_with(_RecordingSetupService(), {})
