"""Nested references reach a construction complete, or fail with a clear error.

A nested component reference that omits a param its schema requires is never
completed silently by a construction path: the factory validates the nested
params against the component's schema and reports the missing keys. The default
presets carry complete nested params, so they build.

The vector database resolves its own similarity metric; that metric goes through
the same family check and schema validation before it is built.
"""

import copy
from collections.abc import Iterator
from typing import Any

import pytest
from kink import di
from kink.errors.service_error import ServiceError
from pydantic import ValidationError

from DashAI.back.converters.scikit_learn.bag_of_words import BagOfWordsConverter
from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.models.RAG.RAG_defaults import default_keyword_retriever
from DashAI.back.models.RAG.retrievers.persistence import SparsePersistence
from DashAI.back.models.RAG.retrievers.retriever_factory import RetrieverFactory
from DashAI.back.models.RAG.retrievers.similarity import CosineSimilarity
from DashAI.back.models.RAG.retrievers.sparse.bm25_retriever import BM25Retriever
from DashAI.back.models.RAG.retrievers.vector_database import InMemoryVectorDatabase

_RAG_PATH = "rag"
_BM25_REGISTRY = (BM25Retriever, BagOfWordsConverter, CosineSimilarity)


def _create_bm25(params: dict[str, Any]) -> Any:
    """Create a BM25 retriever through the factory, the path a setup takes."""
    factory = RetrieverFactory(ComponentRegistry(list(_BM25_REGISTRY)), _RAG_PATH, {})
    return factory.create(
        BM25Retriever.__name__, params, SparsePersistence(model_dir=None)
    ).model


def test_the_default_keyword_recipe_builds_with_complete_nested_params():
    """The presets complete every nested reference, so their recipe builds as is."""
    recipe = default_keyword_retriever(top_k=5)

    model = _create_bm25(copy.deepcopy(recipe["params"]))

    assert isinstance(model, BM25Retriever)


def test_a_partial_nested_converter_is_refused_with_its_missing_keys():
    """A converter params dict missing schema keys fails, and names the keys."""
    partial = copy.deepcopy(default_keyword_retriever(top_k=5)["params"])
    partial["vectorizer"]["params"] = {"max_features": None}

    with pytest.raises(ValidationError, match="lowercase"):
        _create_bm25(partial)


@pytest.fixture
def component_registry_in_di() -> Iterator[None]:
    """Expose a registry to the database, which resolves its metric through kink."""
    try:
        previous = di["component_registry"]
    except ServiceError:
        previous = None
    di["component_registry"] = ComponentRegistry(
        [InMemoryVectorDatabase, CosineSimilarity, BagOfWordsConverter]
    )
    try:
        yield
    finally:
        if previous is None:
            del di._services["component_registry"]
        else:
            di["component_registry"] = previous


def test_a_database_refuses_a_metric_outside_its_family_before_building(
    component_registry_in_di, monkeypatch
):
    """A non-metric reference is a TypeError and is never constructed."""
    constructed: list[str] = []

    def record(self: Any, **kwargs: Any) -> None:
        constructed.append(type(self).__name__)

    monkeypatch.setattr(BagOfWordsConverter, "__init__", record)

    with pytest.raises(TypeError, match="must be a InMemoryVectorDBCompatibleMetric"):
        InMemoryVectorDatabase(
            similarity_metric={"component": "BagOfWordsConverter", "params": {}}
        )

    assert constructed == []
