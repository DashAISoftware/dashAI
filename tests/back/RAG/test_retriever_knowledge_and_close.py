"""Contracts for the knowledge collectors and the shared close of retrievers.

``collect_documents`` and ``collect_corpus`` are the only way a retriever exposes
what it holds: a leaf answers from its own stores and a composite merges its
children's answers into its own. ``RetrievalContext`` is built from them, and
``close`` releases every owned resource that exposes a ``close`` hook, logging a
failure with its context instead of stopping at it.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List
from unittest.mock import MagicMock

import pytest

from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.documents import Chunk
from DashAI.back.models.RAG.exceptions import RAGRetrieverError
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.composite.composite_retriever import (
    CompositeRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.retrieval_context import (
    RetrievalContext,
)
from DashAI.back.models.RAG.retrievers.cross_encoder.cross_encoder_retriever import (
    CrossEncoderRetriever,
)
from DashAI.back.models.RAG.retrievers.retrieval_result import RetrievalResult

_BASE_LOGGER = "DashAI.back.models.RAG.retrievers.base_retriever"

_TEST_DESCRIPTION = MultilingualString(
    en="Test retriever.",
    es="Recuperador de prueba.",
    pt="Recuperador de teste.",
    de="Testabrufer.",
    zh="测试检索器。",
)


def _chunk(doc_id: int, position: int) -> Chunk:
    """Build a chunk with a stable id."""
    return Chunk(
        id=doc_id * 100 + position,
        document_id=doc_id,
        document_position=position,
        text=f"d{doc_id}p{position}",
    )


def _chunk_map(chunks: List[Chunk]) -> Dict[int, Dict[int, Chunk]]:
    """Group chunks by document id and chunk id, as ``inject_infra`` expects."""
    corpus: Dict[int, Dict[int, Chunk]] = {}
    for chunk in chunks:
        corpus.setdefault(chunk.document_id, {})[chunk.id] = chunk
    return corpus


class _Leaf(BaseRetriever):
    """A unit retriever with injected stores and no retrieval of its own."""

    HONORS_TOP_K = False
    DESCRIPTION = _TEST_DESCRIPTION

    def __init__(self, chunks: List[Chunk], documents: Dict[int, Any]) -> None:
        super().__init__()
        self.inject_infra("", _chunk_map(chunks), None, documents)

    def retrieve(self, query: str, top_k: int | None = None) -> RetrievalResult:
        """Not used by these tests."""
        return RetrievalResult([], self.build_trace_node([]))


class _Parent(CompositeRetriever):
    """A composite that only holds children, so its collectors can be checked."""

    CHILD_PARENT = BaseRetriever
    HONORS_TOP_K = False
    DESCRIPTION = _TEST_DESCRIPTION

    def __init__(self, children: List[BaseRetriever]) -> None:
        super().__init__(children=children)

    def retrieve(self, query: str, top_k: int | None = None) -> RetrievalResult:
        """Not used by these tests."""
        return RetrievalResult([], self.build_trace_node([]))


class _Closable(_Leaf):
    """A leaf that records how many times it was closed."""

    def __init__(self, chunks: List[Chunk], documents: Dict[int, Any]) -> None:
        super().__init__(chunks, documents)
        self.closed = 0

    def close(self) -> None:
        """Record the close."""
        self.closed += 1


class _BrokenCloseable(_Leaf):
    """A leaf whose close fails."""

    def close(self) -> None:
        """Fail the way a model that cannot release itself does."""
        raise RuntimeError("cannot release")


def test_leaf_collectors_return_copies_of_its_own_stores():
    """A leaf answers from its injected documents and chunks, as copies."""
    document = MagicMock(file_name="a.txt")
    chunk = _chunk(1, 0)
    leaf = _Leaf([chunk], {1: document})

    documents = leaf.collect_documents()
    corpus = leaf.collect_corpus()

    assert documents == {1: document}
    assert corpus == {1: {chunk.id: chunk}}
    documents.clear()
    corpus.clear()
    assert leaf.documents == {1: document}
    assert leaf.chunks == {1: {chunk.id: chunk}}


def test_leaf_without_injection_has_no_chunk_store_and_corpus_raises():
    """Before injection the chunk store is absent, and reading it raises."""
    retriever = _Leaf([], {})
    retriever.chunks = None
    retriever.documents = {}

    assert retriever.collect_documents() == {}
    with pytest.raises(RAGRetrieverError, match="no chunk store"):
        retriever.collect_corpus()
    assert retriever.get_children() == []


def test_uninjected_retriever_reports_no_chunk_store():
    """A retriever built without infrastructure has a None chunk store."""
    retriever = BaseRetriever.__new__(_Leaf)
    BaseRetriever.__init__(retriever)

    assert retriever.chunks is None
    with pytest.raises(RAGRetrieverError, match="inject_infra"):
        retriever.collect_corpus()


def test_composite_merges_children_and_keeps_its_own_entries_on_collision():
    """A composite's own entries win over a child's entry with the same id."""
    own_document = MagicMock(file_name="own.txt")
    child_document = MagicMock(file_name="child.txt")
    own_chunk = _chunk(1, 0)
    child_only = _chunk(2, 0)
    child_same_key = Chunk(
        id=own_chunk.id,
        document_id=1,
        document_position=0,
        text="from the child",
    )
    child = _Leaf([child_same_key, child_only], {1: child_document, 2: child_document})
    parent = _Parent([child])
    parent.inject_infra("", _chunk_map([own_chunk]), None, {1: own_document})

    documents = parent.collect_documents()
    corpus = parent.collect_corpus()

    assert documents == {1: own_document, 2: child_document}
    assert corpus[1][own_chunk.id] is own_chunk
    assert corpus[2][child_only.id] is child_only


def test_retrieval_context_is_built_from_the_collectors():
    """The context exposes exactly what the retriever's collectors return."""
    document = MagicMock(file_name="corpus.txt")
    chunk = _chunk(3, 1)
    leaf = _Leaf([chunk], {3: document})
    parent = _Parent([leaf])
    parent.inject_infra("", {}, None, {})

    context = RetrievalContext.from_retriever(parent)

    assert dict(context.documents()) == {3: document}
    assert context.get_chunk(3, 1) is chunk
    assert context.document_payload() == [
        {"document_id": 3, "name": "corpus.txt", "chunks": 1, "pages": 0}
    ]


def test_close_closes_every_child_logs_the_failure_and_reraises_it(caplog):
    """A failing child is logged with its class, the others still close, and the
    first failure is raised once every child has been tried."""
    failing = _BrokenCloseable([], {})
    healthy = _Closable([], {})
    parent = _Parent([failing, healthy])

    with (
        caplog.at_level(logging.WARNING, logger=_BASE_LOGGER),
        pytest.raises(RuntimeError, match="cannot release"),
    ):
        parent.close()

    assert healthy.closed == 1
    messages = [record.getMessage() for record in caplog.records]
    assert any(
        "Error closing _BrokenCloseable of _Parent" in message for message in messages
    )


def test_close_skips_resources_without_a_close_hook():
    """A resource that exposes no ``close`` hook is skipped without a failure."""
    leaf = _Leaf([], {})
    parent = _Parent([leaf])
    parent.close()


def test_cross_encoder_display_strings_are_localized():
    """The abstract cross-encoder declares its names like every other retriever."""
    assert isinstance(CrossEncoderRetriever.DISPLAY_NAME, MultilingualString)
    assert isinstance(CrossEncoderRetriever.DESCRIPTION, MultilingualString)
    assert CrossEncoderRetriever.DISPLAY_NAME.en == "Cross-Encoder Retriever"
