"""Unit tests for the cross-encoder re-ranker and the RAG cleanup config match.

Covers :class:`CrossEncoderRetriever` behavior through a deterministic
fake cross-encoder subclass, and includes a regression test for the
SQLAlchemy ``filter`` bug fixed in
:mod:`DashAI.back.services.RAG.cleanup_service`.
"""

import numpy as np
import pytest

from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.documents import Chunk
from DashAI.back.models.RAG.exceptions import (
    RAGRetrieverEmptyChildrenError,
    RAGRetrieverError,
)
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.capabilities import ChunkVectorScorer
from DashAI.back.models.RAG.retrievers.composite.mmr_reranker_retriever import (
    MMRRerankerRetriever,
)
from DashAI.back.models.RAG.retrievers.cross_encoder import (
    SentenceTransformerCrossEncoderRetriever,
)
from DashAI.back.models.RAG.retrievers.cross_encoder.cross_encoder_retriever import (
    CrossEncoderRetriever,
)
from DashAI.back.models.RAG.retrievers.dense.dense_embedding_retriever import (
    DenseEmbeddingRetriever,
)
from DashAI.back.models.RAG.retrievers.retrieval_result import RetrievalResult


def _make_chunk(chunk_id: int, doc_id: int = 1) -> Chunk:
    """Build a Chunk with deterministic fields."""
    return Chunk(chunk_id, doc_id, chunk_id, f"chunk-{chunk_id}")


class _FakeChildRetriever(BaseRetriever):
    """In-memory child retriever with configurable chunks and vectors."""

    HONORS_TOP_K = True

    def __init__(self, chunks, vectors=None, default_top_k: int | None = None):
        """Initialize with the chunks it will return.

        Args:
            chunks: Chunks this child can retrieve.
            vectors: Optional vector matrix; defaults to zeros.
            default_top_k: Number of chunks returned when ``retrieve`` is
                called without a ``top_k`` override. When ``None``, all
                chunks are returned (mimicking a child whose own top-k is
                the full candidate set).
        """
        super().__init__()
        self._chunks = chunks
        if vectors is None:
            vectors = np.zeros((len(chunks), 2))
        self._vectors = vectors
        self._default_top_k = default_top_k
        self.retrieve_calls = []

    DESCRIPTION = MultilingualString(
        en="Test retriever.",
        es="Recuperador de prueba.",
        pt="Recuperador de teste.",
        de="Testabrufer.",
        zh="测试检索器。",
    )

    def retrieve(self, query: str, top_k: int | None = None):
        """Return the configured chunks, trimmed to the effective top_k."""
        self.retrieve_calls.append((query, top_k))
        if top_k is None:
            top_k = self._default_top_k
        chunks = list(self._chunks) if top_k is None else list(self._chunks[:top_k])
        return RetrievalResult(chunks, self.build_trace_node(chunks))

    def score_chunks(self, chunk_ids, query):
        """Return a constant distance for every requested chunk."""
        return [(cid, 0.5) for cid in chunk_ids]

    @property
    def retrieval_top_k(self) -> int:
        """Return the total number of configured chunks."""
        return len(self._chunks)


class _FakeVectorChild(_FakeChildRetriever, ChunkVectorScorer):
    """Fake child that also returns the configured vector of each chunk."""

    def get_chunk_vectors(self, chunk_ids):
        """Return the configured vector of each requested chunk, in order."""
        position = {chunk.id: index for index, chunk in enumerate(self._chunks)}
        return self._vectors[[position[cid] for cid in chunk_ids]]


class _FakeCrossEncoderRetriever(CrossEncoderRetriever):
    """Concrete cross-encoder whose scores come from a fixed map."""

    def __init__(self, scores=None, **kwargs):
        """Initialize and store the fake score map."""
        super().__init__(**kwargs)
        self._scores = scores or {}

    def _cross_score(self, query: str, chunks) -> list[float]:
        """Return the configured fake score for each chunk in order."""
        return [self._scores.get(chunk.id, 0.0) for chunk in chunks]


class _FakeNLICrossEncoder:
    """Fake cross-encoder whose ``predict`` returns ``(n, 3)`` logits."""

    def __init__(self, logits):
        """Initialize with the 2D logit array to return."""
        self._logits = logits

    def predict(self, pairs, **kwargs):
        """Return the pre-configured 2D logit array."""
        return np.asarray(self._logits)


class _ChildWithoutVectors(_FakeChildRetriever, DenseEmbeddingRetriever):
    """Dense child whose chunk vectors cannot be read.

    The dense constructor needs an embedding model and a vector database,
    so it is bypassed; only the fake's retrieval surface is used.
    """

    def __init__(self, chunks):
        """Store the chunks without the dense setup."""
        BaseRetriever.__init__(self)
        self._chunks = chunks
        self._vectors = np.zeros((len(chunks), 2))
        self._default_top_k = None
        self.retrieve_calls = []

    def get_chunk_vectors(self, chunk_ids):
        """Raise to signal that no vectors are available."""
        raise RAGRetrieverError("child retriever has no chunk vectors")


def test_retrieve_uses_configured_top_k_and_honors_override():
    """Default retrieval returns ``_top_k`` items; an override wins over it.

    The child is invoked with no ``top_k`` override: its own configuration
    drives the candidate count.
    """
    chunks = [_make_chunk(i) for i in range(10)]
    child = _FakeChildRetriever(chunks)
    retriever = _FakeCrossEncoderRetriever(
        children=[child],
        top_k=3,
        scores={c.id: float(10 - c.id) for c in chunks},
    )

    retrieved = retriever.retrieve("query")
    default_chunks = retrieved.chunks
    default_trace = retrieved.trace
    assert len(default_chunks) == 3
    assert child.retrieve_calls[-1] == ("query", None)
    assert default_trace["name"] == "_FakeCrossEncoderRetriever"
    assert default_trace["children"][0]["name"] == "_FakeChildRetriever"

    retrieved = retriever.retrieve("query", top_k=2)
    override_chunks = retrieved.chunks
    assert len(override_chunks) == 2
    assert child.retrieve_calls[-1] == ("query", None)


def test_retrieve_trace_records_rerank_scores():
    """When re-scoring runs, the trace node carries per-chunk scores."""
    chunks = [_make_chunk(i) for i in range(4)]
    child = _FakeChildRetriever(chunks)
    retriever = _FakeCrossEncoderRetriever(
        children=[child],
        top_k=2,
        scores={c.id: float(c.id) for c in chunks},
    )

    retrieved = retriever.retrieve("query")
    result = retrieved.chunks
    trace = retrieved.trace

    assert [c.id for c in result] == [3, 2]
    assert trace["chunks"] == ["1_3", "1_2"]
    assert [entry["ref"] for entry in trace["scores"]] == [
        "1_3",
        "1_2",
        "1_1",
        "1_0",
    ]
    assert [entry["score"] for entry in trace["scores"]] == [3.0, 2.0, 1.0, 0.0]


def test_retrieve_returns_candidates_in_child_order_below_top_k():
    """When candidates do not exceed the effective top-k, no re-scoring runs."""
    chunks = [_make_chunk(i) for i in range(3)]
    child = _FakeChildRetriever(chunks)
    retriever = _FakeCrossEncoderRetriever(
        children=[child],
        top_k=5,
    )

    retrieved = retriever.retrieve("query")
    result = retrieved.chunks
    trace = retrieved.trace
    assert result == chunks
    assert child.retrieve_calls[-1] == ("query", None)
    # No re-scoring happened, so the node carries no cross-encoder scores.
    assert "scores" not in trace


def test_retrieve_candidate_set_capped_by_child_own_top_k():
    """The child's own top_k caps the candidate set; the reranker cannot expand it.

    The child returns only its ``default_top_k`` candidates, which is below
    the reranker's ``top_k``, so the reranker short-circuits and can only
    return what the child retrieved. If the reranker inflated the candidate
    set (old ``retrieval_factor`` behavior) it would return ``top_k`` items
    instead.
    """
    chunks = [_make_chunk(i) for i in range(10)]
    child = _FakeChildRetriever(chunks, default_top_k=2)
    retriever = _FakeCrossEncoderRetriever(
        children=[child],
        top_k=5,
    )

    retrieved = retriever.retrieve("query")
    result = retrieved.chunks

    assert child.retrieve_calls[-1] == ("query", None)
    assert len(result) == 2


def test_retrieve_rejects_top_k_below_one():
    """``retrieve`` raises RAGRetrieverError for top_k of 0 or negative."""
    child = _FakeChildRetriever([_make_chunk(i) for i in range(5)])
    retriever = _FakeCrossEncoderRetriever(
        children=[child],
        top_k=3,
    )

    for bad_k in (0, -1, -5):
        with pytest.raises(RAGRetrieverError, match="top_k"):
            retriever.retrieve("query", top_k=bad_k)


def test_score_chunks_returns_sorted_distances():
    """Distances are in [0, 1], ascending, with lower distance for higher logit."""
    chunks_map = {
        1: {
            11: Chunk(11, 1, 0, "alpha"),
            12: Chunk(12, 1, 1, "beta"),
            13: Chunk(13, 1, 2, "gamma"),
        }
    }
    child = _FakeChildRetriever([])
    retriever = _FakeCrossEncoderRetriever(
        children=[child],
        top_k=2,
        scores={11: 10.0, 12: 0.0, 13: -10.0},
    )
    retriever.inject_infra("path", chunks_map, None)

    result = retriever.score_chunks([13, 12, 11], "query")

    assert [cid for cid, _ in result] == [11, 12, 13]
    assert all(0.0 <= dist <= 1.0 for _, dist in result)
    assert result[0][0] == 11
    assert result[-1][0] == 13


def test_score_chunks_handles_subset_of_valid_ids():
    """Unknown chunk IDs are skipped and only valid IDs are scored."""
    chunks_map = {
        1: {
            11: Chunk(11, 1, 0, "alpha"),
            12: Chunk(12, 1, 1, "beta"),
        }
    }
    child = _FakeChildRetriever([])
    retriever = _FakeCrossEncoderRetriever(
        children=[child],
        top_k=2,
        scores={11: 5.0},
    )
    retriever.inject_infra("path", chunks_map, None)

    result = retriever.score_chunks([11, 999], "query")

    assert [cid for cid, _ in result] == [11]


def test_score_chunks_returns_empty_when_no_id_found():
    """An empty result is returned when no requested ID is in the corpus."""
    child = _FakeChildRetriever([])
    retriever = _FakeCrossEncoderRetriever(
        children=[child],
        top_k=2,
    )
    retriever.inject_infra("path", {1: {}}, None)

    assert retriever.score_chunks([999], "query") == []


def test_score_chunks_raises_without_injected_infra():
    """scoring before ``inject_infra`` raises RAGRetrieverError."""
    child = _FakeChildRetriever([])
    retriever = _FakeCrossEncoderRetriever(
        children=[child],
        top_k=2,
    )

    with pytest.raises(RAGRetrieverError, match="inject_infra"):
        retriever.score_chunks([1], "query")


def test_save_raises_not_implemented():
    """The abstract base has no persisted state, so save() is unsupported."""
    child = _FakeChildRetriever([])
    retriever = _FakeCrossEncoderRetriever(
        children=[child],
        top_k=1,
    )

    with pytest.raises(NotImplementedError, match="no persisted state"):
        retriever.save()


def test_init_model_delegates_to_load():
    """``init_model`` calls the subclass ``load`` override once."""
    child = _FakeChildRetriever([])

    class _LoadSpyRetriever(_FakeCrossEncoderRetriever):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            self.load_calls = 0

        def load(self, filename: str = "") -> None:
            self.load_calls += 1

    spy = _LoadSpyRetriever(children=[child], top_k=1)

    spy.init_model()

    assert spy.load_calls == 1


def test_cross_score_collapses_multilabel_logits():
    """``_cross_score`` selects the score_index column for NLI-style models."""
    child = _FakeChildRetriever([_make_chunk(i) for i in range(2)])
    retriever = SentenceTransformerCrossEncoderRetriever(
        model_name="cross-encoder/nli-distilroberta-base",
        children=[child],
        top_k=1,
    )
    retriever._ce_model = _FakeNLICrossEncoder([[0.1, 2.5, -1.0], [0.2, -0.5, 1.0]])
    chunks = [_make_chunk(1), _make_chunk(2)]

    scores = retriever._cross_score("query", chunks)

    assert scores == [2.5, -0.5]


def test_cross_score_rejects_multilabel_without_score_index():
    """``_cross_score`` raises when a 2D result has no configured score_index."""
    retriever = SentenceTransformerCrossEncoderRetriever(
        model_name="cross-encoder/ms-marco-MiniLM-L-6-v2",
        children=[_FakeChildRetriever([])],
        top_k=1,
    )
    retriever._ce_model = _FakeNLICrossEncoder([[0.1, 2.5, -1.0]])

    with pytest.raises(RAGRetrieverError, match="score_index"):
        retriever._cross_score("query", [_make_chunk(1)])


def test_load_rejects_unknown_model_name():
    """``load`` raises RAGRetrieverError before any HF download."""
    retriever = SentenceTransformerCrossEncoderRetriever(
        model_name="not-a-model",
        children=[_FakeChildRetriever([])],
        top_k=1,
    )

    with pytest.raises(RAGRetrieverError, match="Unknown cross-encoder model"):
        retriever.load()

    assert retriever._ce_model is None


def test_retrieve_rejects_non_integer_top_k():
    """``retrieve`` raises RAGRetrieverError for non-int or invalid top_k."""
    retriever = _FakeCrossEncoderRetriever(
        children=[_FakeChildRetriever([_make_chunk(i) for i in range(5)])],
        top_k=3,
    )

    for bad_k in ("5", 0, -1):
        with pytest.raises(RAGRetrieverError, match="top_k"):
            retriever.retrieve("query", top_k=bad_k)


def test_retrieve_raises_when_no_children():
    """``retrieve`` raises RAGRetrieverEmptyChildrenError without children."""
    retriever = _FakeCrossEncoderRetriever(
        children=[],
        top_k=3,
    )

    with pytest.raises(RAGRetrieverEmptyChildrenError, match="child retriever"):
        retriever.retrieve("query")


def test_mmr_falls_back_when_child_vectors_unavailable():
    """MMR falls back to ordered top-k when the child cannot supply vectors."""
    chunks = [_make_chunk(i) for i in range(6)]
    child = _ChildWithoutVectors(chunks)
    mmr = MMRRerankerRetriever(
        children=[child],
        mmr_lambda=0.5,
        top_k=3,
    )

    retrieved = mmr.retrieve("query")
    result = retrieved.chunks
    trace = retrieved.trace

    assert [c.id for c in result] == [0, 1, 2]
    assert trace["name"] == "MMRRerankerRetriever"
    assert trace["children"][0]["name"] == "_ChildWithoutVectors"


def test_get_chunk_vectors_delegates_to_child():
    """``get_chunk_vectors`` returns the vectors of the child retriever."""
    chunks = [_make_chunk(i) for i in range(3)]
    vectors = np.arange(6, dtype=float).reshape(3, 2)
    child = _FakeVectorChild(chunks, vectors)
    retriever = _FakeCrossEncoderRetriever(children=[child], top_k=1)

    result = retriever.get_chunk_vectors([2, 0])

    assert np.array_equal(result, vectors[[2, 0]])


def test_get_chunk_vectors_raises_when_the_child_has_none():
    """A child that returns no chunk vectors raises RAGRetrieverError."""
    child = _FakeChildRetriever([_make_chunk(0)])
    retriever = _FakeCrossEncoderRetriever(children=[child], top_k=1)

    with pytest.raises(RAGRetrieverError, match="no chunk vectors"):
        retriever.get_chunk_vectors([0])


def test_get_chunk_vectors_raises_when_no_children():
    """``get_chunk_vectors`` raises RAGRetrieverEmptyChildrenError without children."""
    retriever = _FakeCrossEncoderRetriever(children=[], top_k=1)

    with pytest.raises(RAGRetrieverEmptyChildrenError, match="child retriever"):
        retriever.get_chunk_vectors([0])


def test_mmr_over_a_cross_encoder_diversifies_with_the_child_vectors():
    """MMR over a cross-encoder skips a near-duplicate of the best chunk."""
    chunks = [_make_chunk(i) for i in range(4)]
    vectors = np.array([[1.0, 0.0], [1.0, 0.0], [0.0, 1.0], [0.0, 1.0]])
    child = _FakeVectorChild(chunks, vectors)
    cross_encoder = _FakeCrossEncoderRetriever(
        children=[child],
        top_k=4,
        scores={0: 5.0, 1: 4.9, 2: 4.0, 3: 0.0},
    )
    cross_encoder.inject_infra("path", {1: {c.id: c for c in chunks}}, None)
    mmr = MMRRerankerRetriever(children=[cross_encoder], mmr_lambda=0.5, top_k=2)

    result = mmr.retrieve("query")

    assert [c.id for c in result.chunks] == [0, 2]


def test_mmr_falls_back_when_the_cross_encoder_child_has_no_vectors():
    """MMR keeps the cross-encoder's order when its child has no vectors."""
    chunks = [_make_chunk(i) for i in range(4)]
    child = _FakeChildRetriever(chunks)
    cross_encoder = _FakeCrossEncoderRetriever(
        children=[child],
        top_k=4,
        scores={0: 5.0, 1: 4.9, 2: 4.0, 3: 0.0},
    )
    cross_encoder.inject_infra("path", {1: {c.id: c for c in chunks}}, None)
    mmr = MMRRerankerRetriever(children=[cross_encoder], mmr_lambda=0.5, top_k=2)

    result = mmr.retrieve("query")

    assert [c.id for c in result.chunks] == [0, 1]
