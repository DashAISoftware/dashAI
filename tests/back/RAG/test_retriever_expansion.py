"""Unit tests for the shared retrieve-then-expand feature.

Every retriever exposes the same two options: ``enable_retrieve_then_expand``
and ``expand_window``. When enabled, the retriever's **final** output is
expanded into centred windows of ``expand_window`` stored chunks and overlapping
windows are merged into a single concatenated unit; chunks that already carry
``source_positions`` keep their covered range and only take part in the merge.

The tests cover the window/merge arithmetic through the protected helpers, the
schema contract shared by the eleven retriever schemas, the option validation,
the pipeline's cross-query merge, and three integrations (a real
``BM25Retriever`` leaf, a ``ParallelRetriever`` composite and a cross-encoder
whose score trace must label expanded units).
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Tuple

import pytest
from pydantic import ValidationError

from DashAI.back.converters.hugging_face.text_embedding import (
    MultilingualE5SmallEmbedding,
)
from DashAI.back.converters.scikit_learn.bag_of_words import BagOfWordsConverter
from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.documents import Chunk
from DashAI.back.models.RAG.exceptions import RAGRetrieverError
from DashAI.back.models.RAG.RAG_pipeline import _chunk_label, merge_round_robin
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.composite.agentic_ensemble_retriever import (  # noqa: E501
    AgenticEnsembleRetrieverSchema,
)
from DashAI.back.models.RAG.retrievers.composite.agentic_reranker_retriever import (
    AgenticRerankerRetrieverSchema,
)
from DashAI.back.models.RAG.retrievers.composite.agentic_single_retriever import (
    AgenticSingleRetrieverSchema,
)
from DashAI.back.models.RAG.retrievers.composite.mmr_reranker_retriever import (
    MMRRerankerRetrieverSchema,
)
from DashAI.back.models.RAG.retrievers.composite.parallel_retriever import (
    ParallelRetriever,
    ParallelRetrieverSchema,
)
from DashAI.back.models.RAG.retrievers.composite.sequential_retriever import (
    SequentialRetrieverSchema,
)
from DashAI.back.models.RAG.retrievers.cross_encoder.cross_encoder_retriever import (
    CrossEncoderRetriever,
)
from DashAI.back.models.RAG.retrievers.cross_encoder.sentence_transformer_cross_encoder import (  # noqa: E501
    SentenceTransformerCrossEncoderRetrieverSchema,
)
from DashAI.back.models.RAG.retrievers.dense.dense_embedding_retriever import (
    DenseEmbeddingRetriever,
    DenseEmbeddingRetrieverSchema,
)
from DashAI.back.models.RAG.retrievers.enums import MergeStrategy
from DashAI.back.models.RAG.retrievers.persistence import (
    DensePersistence,
    SparsePersistence,
)
from DashAI.back.models.RAG.retrievers.retrieval_expansion import (
    DEFAULT_ENABLE_RETRIEVE_THEN_EXPAND,
    DEFAULT_EXPAND_WINDOW,
    ENABLE_FIELD,
    MAX_EXPAND_WINDOW,
    WINDOW_FIELD,
    RetrievalExpansionSchema,
)
from DashAI.back.models.RAG.retrievers.retrieval_result import RetrievalResult
from DashAI.back.models.RAG.retrievers.similarity import CosineSimilarity
from DashAI.back.models.RAG.retrievers.sparse.bm25_retriever import (
    BM25Retriever,
    BM25RetrieverSchema,
)
from DashAI.back.models.RAG.retrievers.sparse.tfidf_retriever import (
    TFIDFRetrieverSchema,
)
from tests.back.converters.text_embedding_stub import with_fake_model
from tests.back.RAG.conftest import BOW_PARAMS
from tests.back.RAG.vector_database_refs import in_memory_database

DOCUMENT_ID = 1
OTHER_DOCUMENT_ID = 2
CORPUS_SIZE = 10

#: Document positions of the sparse corpus, deliberately not ``0..n-1``.
SPARSE_POSITIONS = (0, 1, 2, 10, 11, 12, 13)


def _corpus(
    size: int = CORPUS_SIZE, document_id: int = DOCUMENT_ID
) -> Dict[int, Dict[int, Chunk]]:
    """Build ``{document_id: {position: Chunk}}`` with ``c<position>`` texts."""
    chunks: Dict[int, Chunk] = {}
    for position in range(size):
        chunks[position] = Chunk(
            id=document_id * 100 + position,
            document_id=document_id,
            document_position=position,
            text=f"c{position}",
            page=position + 1,
        )
    return {document_id: chunks}


def _sparse_corpus() -> Dict[int, Dict[int, Chunk]]:
    """Build a document whose chunk positions are not 0-based contiguous."""
    chunks: Dict[int, Chunk] = {}
    for position in SPARSE_POSITIONS:
        chunks[position] = Chunk(
            id=DOCUMENT_ID * 100 + position,
            document_id=DOCUMENT_ID,
            document_position=position,
            text=f"c{position}",
            page=position + 1,
        )
    return {DOCUMENT_ID: chunks}


def _positions_by_document(retrieved: List[Chunk]) -> List[Tuple[int, int]]:
    """Return ``(document_id, document_position)`` pairs for retrieved units."""
    return [(chunk.document_id, chunk.document_position) for chunk in retrieved]


class _ExpansionRetriever(BaseRetriever):
    """Minimal retriever exposing the shared expansion helper."""

    HONORS_TOP_K = True

    def __init__(self, **kwargs):
        """Forward the configuration to the base retriever."""
        super().__init__(**kwargs)

    DESCRIPTION = MultilingualString(
        en="Test retriever.",
        es="Recuperador de prueba.",
        pt="Recuperador de teste.",
        de="Testabrufer.",
        zh="测试检索器。",
    )

    def retrieve(self, query: str, top_k: int | None = None) -> RetrievalResult:
        """Return no chunks; the tests call the expansion helper directly."""
        return RetrievalResult([], self.build_trace_node([]))

    def score_chunks(self, chunk_ids: List[int], query: str) -> List[Tuple[int, float]]:
        """Return no scores."""
        return []

    @property
    def retrieval_top_k(self) -> int:
        """Return a fixed top-k."""
        return 1


class _FixedRetriever(BaseRetriever):
    """Child retriever returning a fixed chunk list, for composite tests."""

    HONORS_TOP_K = True

    def __init__(self, chunks: List[Chunk]):
        """Store the chunks this child always returns."""
        super().__init__()
        self._fixed_chunks = chunks

    DESCRIPTION = MultilingualString(
        en="Test retriever.",
        es="Recuperador de prueba.",
        pt="Recuperador de teste.",
        de="Testabrufer.",
        zh="测试检索器。",
    )

    def retrieve(self, query: str, top_k: int | None = None) -> RetrievalResult:
        """Return the fixed chunks and their trace node."""
        return RetrievalResult(
            list(self._fixed_chunks), self.build_trace_node(self._fixed_chunks)
        )

    def score_chunks(self, chunk_ids: List[int], query: str) -> List[Tuple[int, float]]:
        """Return a zero distance for every requested chunk."""
        return [(chunk_id, 0.0) for chunk_id in chunk_ids]

    @property
    def retrieval_top_k(self) -> int:
        """Return the number of fixed chunks."""
        return len(self._fixed_chunks)


def _expansion_retriever(
    chunks: Dict[int, Dict[int, Chunk]],
    *,
    enabled: bool = True,
    window: int = DEFAULT_EXPAND_WINDOW,
) -> _ExpansionRetriever:
    """Build a helper retriever with an injected corpus."""
    retriever = _ExpansionRetriever(
        enable_retrieve_then_expand=enabled,
        expand_window=window,
    )
    retriever.inject_infra(".", chunks, None)
    return retriever


# ── Pure expansion behaviour ─────────────────────────────────────────────────


def test_expansion_disabled_returns_original_chunks():
    """The default configuration leaves the retrieved chunks untouched."""
    corpus = _corpus()
    retriever = _ExpansionRetriever()
    retriever.inject_infra(".", corpus, None)
    retrieved = [corpus[DOCUMENT_ID][4], corpus[DOCUMENT_ID][5]]

    result = retriever._apply_retrieval_expansion(retrieved)

    assert result is retrieved
    assert [chunk.document_position for chunk in result] == [4, 5]
    assert all(chunk.source_positions is None for chunk in result)


def test_expansion_window_centers_on_retrieved_chunk():
    """An odd window is centred exactly and inherits the first chunk's data."""
    corpus = _corpus()
    retriever = _expansion_retriever(corpus)

    expanded = retriever._apply_retrieval_expansion([corpus[DOCUMENT_ID][4]])

    assert len(expanded) == 1
    unit = expanded[0]
    assert unit.document_position == 3
    assert unit.text == "c3 c4 c5"
    assert unit.source_positions == (3, 4, 5)
    first = corpus[DOCUMENT_ID][3]
    assert unit.id == first.id
    assert unit.page == first.page


def test_expansion_clamps_at_document_start():
    """A window over the first chunk keeps a full window without underflow."""
    corpus = _corpus()
    retriever = _expansion_retriever(corpus)

    expanded = retriever._apply_retrieval_expansion([corpus[DOCUMENT_ID][0]])

    assert expanded[0].source_positions == (0, 1, 2)
    assert expanded[0].text == "c0 c1 c2"


def test_expansion_clamps_at_document_end():
    """A window over the last chunk is shifted back to keep a full window."""
    corpus = _corpus()
    retriever = _expansion_retriever(corpus)

    expanded = retriever._apply_retrieval_expansion([corpus[DOCUMENT_ID][9]])

    assert expanded[0].source_positions == (7, 8, 9)
    assert expanded[0].document_position == 7
    assert expanded[0].text == "c7 c8 c9"


def test_even_window_places_extra_chunk_after_center():
    """An even window keeps the extra chunk after the retrieved one."""
    corpus = _corpus()
    retriever = _expansion_retriever(corpus, window=2)

    expanded = retriever._apply_retrieval_expansion([corpus[DOCUMENT_ID][4]])

    assert expanded[0].source_positions == (4, 5)


def test_overlapping_expansions_merge_into_single_unit():
    """Two overlapping windows become one concatenated unit."""
    corpus = _corpus()
    retriever = _expansion_retriever(corpus)

    expanded = retriever._apply_retrieval_expansion(
        [corpus[DOCUMENT_ID][2], corpus[DOCUMENT_ID][3]]
    )

    assert len(expanded) == 1
    assert expanded[0].document_position == 1
    assert expanded[0].source_positions == (1, 2, 3, 4)
    assert expanded[0].text == "c1 c2 c3 c4"


def test_overlap_merging_is_transitive():
    """Chained windows collapse into a single unit through transitivity."""
    corpus = _corpus()
    retriever = _expansion_retriever(corpus)

    expanded = retriever._apply_retrieval_expansion(
        [
            corpus[DOCUMENT_ID][2],
            corpus[DOCUMENT_ID][4],
            corpus[DOCUMENT_ID][6],
        ]
    )

    assert len(expanded) == 1
    assert expanded[0].source_positions == (1, 2, 3, 4, 5, 6, 7)
    assert expanded[0].text == "c1 c2 c3 c4 c5 c6 c7"


def test_non_overlapping_expansions_stay_separate():
    """Disjoint windows stay separate and keep the retrieval order."""
    corpus = _corpus()
    retriever = _expansion_retriever(corpus)

    expanded = retriever._apply_retrieval_expansion(
        [corpus[DOCUMENT_ID][1], corpus[DOCUMENT_ID][7]]
    )

    assert _positions_by_document(expanded) == [
        (DOCUMENT_ID, 0),
        (DOCUMENT_ID, 6),
    ]


def test_windows_across_documents_never_merge():
    """Identical positions in different documents stay separate units."""
    corpus = _corpus()
    corpus.update(_corpus(document_id=OTHER_DOCUMENT_ID))
    retriever = _expansion_retriever(corpus)

    expanded = retriever._apply_retrieval_expansion(
        [corpus[DOCUMENT_ID][0], corpus[OTHER_DOCUMENT_ID][0]]
    )

    assert _positions_by_document(expanded) == [
        (DOCUMENT_ID, 0),
        (OTHER_DOCUMENT_ID, 0),
    ]
    assert expanded[0].text == "c0 c1 c2"
    assert expanded[1].text == "c0 c1 c2"


def test_results_are_ordered_by_first_retrieval_occurrence():
    """Units are ordered by retrieval order, not by document position."""
    corpus = _corpus()
    retriever = _expansion_retriever(corpus)

    expanded = retriever._apply_retrieval_expansion(
        [corpus[DOCUMENT_ID][5], corpus[DOCUMENT_ID][2]]
    )

    assert _positions_by_document(expanded) == [
        (DOCUMENT_ID, 4),
        (DOCUMENT_ID, 1),
    ]


def test_already_expanded_chunks_are_expanded_like_plain_chunks():
    """A chunk from a child layer is expanded like any other chunk."""
    corpus = _corpus()
    retriever = _expansion_retriever(corpus)
    already = Chunk(
        id=103,
        document_id=DOCUMENT_ID,
        document_position=3,
        text="c3 c4 c5",
        page=4,
        source_positions=(3, 4, 5),
    )

    expanded = retriever._apply_retrieval_expansion([already])

    assert len(expanded) == 1
    assert expanded[0].document_position == 2
    assert expanded[0].source_positions == (2, 3, 4)
    assert expanded[0].text == "c2 c3 c4"


def test_unknown_document_is_an_error():
    """A chunk whose document is not in the chunk store is not hidden."""
    retriever = _expansion_retriever(_corpus())
    unknown = Chunk(
        id=900,
        document_id=OTHER_DOCUMENT_ID,
        document_position=0,
        text="outside the corpus",
    )

    with pytest.raises(RAGRetrieverError, match="not in the retriever's chunk store"):
        retriever._apply_retrieval_expansion([unknown])


def test_unknown_position_is_an_error():
    """A chunk whose position is not in the chunk store is not hidden."""
    retriever = _expansion_retriever(_corpus())
    unknown = Chunk(
        id=901,
        document_id=DOCUMENT_ID,
        document_position=999,
        text="no such position",
    )

    with pytest.raises(RAGRetrieverError, match="not in the retriever's chunk store"):
        retriever._apply_retrieval_expansion([unknown])


def test_expansion_without_a_chunk_store_is_an_error():
    """An enabled retriever without injected infrastructure fails loudly."""
    retriever = _ExpansionRetriever(enable_retrieve_then_expand=True, expand_window=3)
    chunk = Chunk(id=1, document_id=DOCUMENT_ID, document_position=0, text="c0")

    with pytest.raises(RAGRetrieverError, match="no chunk store"):
        retriever._apply_retrieval_expansion([chunk])


def test_non_contiguous_positions_expand_around_the_retrieved_position():
    """Sparse document positions resolve to the real neighbouring chunks."""
    corpus = _sparse_corpus()
    retriever = _expansion_retriever(corpus)

    expanded = retriever._apply_retrieval_expansion([corpus[DOCUMENT_ID][10]])

    assert len(expanded) == 1
    unit = expanded[0]
    assert unit.document_position == 10
    assert unit.source_positions == (10, 11, 12)
    assert unit.text == "c10 c11 c12"


def test_non_contiguous_positions_clamp_at_the_document_end():
    """The sparse document's last position keeps a full window."""
    corpus = _sparse_corpus()
    retriever = _expansion_retriever(corpus)

    expanded = retriever._apply_retrieval_expansion([corpus[DOCUMENT_ID][13]])

    assert expanded[0].document_position == 11
    assert expanded[0].source_positions == (11, 12, 13)


def test_window_larger_than_document_covers_every_chunk():
    """A window bigger than the document clamps to all its chunks."""
    corpus = _corpus(size=2)
    retriever = _expansion_retriever(corpus, window=5)

    expanded = retriever._apply_retrieval_expansion([corpus[DOCUMENT_ID][1]])

    assert expanded[0].document_position == 0
    assert expanded[0].source_positions == (0, 1)
    assert expanded[0].text == "c0 c1"


def test_single_chunk_document_returns_the_stored_chunk():
    """A window with no neighbour returns the stored chunk unchanged."""
    corpus = _corpus(size=1)
    retriever = _expansion_retriever(corpus, window=3)
    chunk = corpus[DOCUMENT_ID][0]

    expanded = retriever._apply_retrieval_expansion([chunk])

    assert len(expanded) == 1
    assert expanded[0] is chunk
    assert expanded[0].source_positions is None
    assert _chunk_label(expanded[0]) == "chunk nº 0"


def test_window_equal_to_document_length_covers_every_chunk():
    """``expand_window`` equal to the document length keeps the whole document."""
    corpus = _corpus(size=4)
    retriever = _expansion_retriever(corpus, window=4)

    expanded = retriever._apply_retrieval_expansion([corpus[DOCUMENT_ID][2]])

    assert expanded[0].source_positions == (0, 1, 2, 3)
    assert expanded[0].text == "c0 c1 c2 c3"


def test_expansion_of_empty_retrieval_returns_empty_list():
    """Expanding nothing returns nothing."""
    retriever = _expansion_retriever(_corpus())

    assert retriever._apply_retrieval_expansion([]) == []


def test_duplicate_retrieved_chunk_yields_one_unit():
    """The same chunk retrieved twice produces a single unit."""
    corpus = _corpus()
    retriever = _expansion_retriever(corpus)
    chunk = corpus[DOCUMENT_ID][4]

    expanded = retriever._apply_retrieval_expansion([chunk, chunk])

    assert len(expanded) == 1
    assert expanded[0].source_positions == (3, 4, 5)


def test_window_one_returns_the_same_chunks_without_merging():
    """A window of one adds no context and leaves a plain list untouched."""
    corpus = _corpus()
    retriever = _expansion_retriever(corpus, window=1)
    retrieved = [corpus[DOCUMENT_ID][4], corpus[DOCUMENT_ID][5]]

    expanded = retriever._apply_retrieval_expansion(retrieved)

    assert expanded is retrieved


# ── Cross-query merge ────────────────────────────────────────────────────────


# ── Composite with the flag off ──────────────────────────────────────────────


# ── Same-anchor dedup keeps the wider window ─────────────────────────────────


# ── Schema contract ──────────────────────────────────────────────────────────

EXPANSION_SCHEMAS = [
    DenseEmbeddingRetrieverSchema,
    BM25RetrieverSchema,
    TFIDFRetrieverSchema,
    SentenceTransformerCrossEncoderRetrieverSchema,
    AgenticRerankerRetrieverSchema,
    AgenticSingleRetrieverSchema,
    AgenticEnsembleRetrieverSchema,
    MMRRerankerRetrieverSchema,
    ParallelRetrieverSchema,
    SequentialRetrieverSchema,
]


@pytest.mark.parametrize("schema_cls", EXPANSION_SCHEMAS, ids=lambda cls: cls.__name__)
def test_all_retriever_schemas_expose_expansion_fields(schema_cls):
    """Every retriever schema inherits the shared expansion options."""
    assert issubclass(schema_cls, RetrievalExpansionSchema)
    fields = schema_cls.model_fields
    assert "enable_retrieve_then_expand" in fields
    assert "expand_window" in fields
    assert fields["enable_retrieve_then_expand"].default is (
        DEFAULT_ENABLE_RETRIEVE_THEN_EXPAND
    )
    assert fields["expand_window"].default == DEFAULT_EXPAND_WINDOW


@pytest.mark.parametrize("schema_cls", EXPANSION_SCHEMAS, ids=lambda cls: cls.__name__)
def test_all_retriever_schemas_forbid_undeclared_parameters(schema_cls):
    """An undeclared parameter is a configuration error, never silently dropped."""
    assert schema_cls.model_config["extra"] == "forbid"


def test_a_retriever_schema_rejects_an_undeclared_parameter():
    """Validation names the unexpected parameter instead of ignoring it."""
    with pytest.raises(ValidationError, match="undeclared_parameter"):
        RetrievalExpansionSchema.model_validate({"undeclared_parameter": 1})


def test_expansion_schema_rejects_window_below_one():
    """``expand_window`` is bounded below by one chunk."""
    with pytest.raises(ValidationError):
        RetrievalExpansionSchema.model_validate({"expand_window": 0})


def test_expansion_schema_rejects_window_above_the_maximum():
    """``expand_window`` is bounded above, so one window cannot flood the prompt."""
    with pytest.raises(ValidationError):
        RetrievalExpansionSchema.model_validate({WINDOW_FIELD: MAX_EXPAND_WINDOW + 1})


@pytest.mark.parametrize("window", [True, "3", 3.0])
def test_expansion_schema_rejects_coerced_windows(window):
    """The schema rejects a bool, a string or a float instead of coercing it."""
    with pytest.raises(ValidationError):
        RetrievalExpansionSchema.model_validate({WINDOW_FIELD: window})


@pytest.mark.parametrize("flag", ["false", "true", 0, 1, None])
def test_expansion_schema_rejects_coerced_flags(flag):
    """The schema rejects a non-boolean switch instead of coercing it."""
    with pytest.raises(ValidationError):
        RetrievalExpansionSchema.model_validate({ENABLE_FIELD: flag})


def test_expansion_schema_accepts_the_bounds():
    """The maximum window and a real boolean are accepted."""
    validated = RetrievalExpansionSchema.model_validate(
        {ENABLE_FIELD: True, WINDOW_FIELD: MAX_EXPAND_WINDOW}
    )

    assert validated.expand_window == MAX_EXPAND_WINDOW
    assert validated.enable_retrieve_then_expand is True


# ── Robustness ───────────────────────────────────────────────────────────────


# ── Integrations ─────────────────────────────────────────────────────────────


def _bm25_retriever(corpus: Dict[int, Dict[int, Chunk]], **overrides) -> BM25Retriever:
    """Build a fitted BM25 retriever over *corpus*."""
    params = {
        "vectorizer": BagOfWordsConverter(**BOW_PARAMS),
        "k1": 1.5,
        "b": 0.75,
        "delta": 0.0,
        "similarity_function": CosineSimilarity(),
        "top_k": 1,
    }
    params.update(overrides)
    retriever = BM25Retriever(**params)
    retriever.inject_infra(".", corpus, SparsePersistence(model_dir=None))
    retriever.init_model()
    return retriever


def test_bm25_retrieve_expands_the_final_result_and_trace():
    """A real sparse retriever expands its final output and trace."""
    corpus = _corpus()
    retriever = _bm25_retriever(
        corpus,
        enable_retrieve_then_expand=True,
        expand_window=3,
    )

    outcome = retriever.retrieve("c3")
    retrieved = outcome.chunks
    trace = outcome.trace

    assert len(retrieved) == 1
    assert retrieved[0].document_position == 2
    assert retrieved[0].source_positions == (2, 3, 4)
    assert retrieved[0].text == "c2 c3 c4"
    assert trace["chunks"] == [f"{DOCUMENT_ID}_2"]


def test_parallel_retriever_merges_child_windows_into_one_unit():
    """A composite expands its own merged output, not its children's."""
    corpus = _corpus()
    first_child = _FixedRetriever([corpus[DOCUMENT_ID][2]])
    second_child = _FixedRetriever([corpus[DOCUMENT_ID][3]])
    retriever = ParallelRetriever(
        children=[first_child, second_child],
        merge_strategy=MergeStrategy.ROUND_ROBIN.value,
        enable_retrieve_then_expand=True,
        expand_window=3,
    )
    retriever.inject_infra(".", corpus, None)

    outcome = retriever.retrieve("anything")
    retrieved = outcome.chunks
    trace = outcome.trace

    assert len(retrieved) == 1
    assert retrieved[0].document_position == 1
    assert retrieved[0].source_positions == (1, 2, 3, 4)
    assert retrieved[0].text == "c1 c2 c3 c4"
    assert trace["chunks"] == [f"{DOCUMENT_ID}_1"]


def _unit(start: int, end: int) -> Chunk:
    """Return an expanded unit covering positions ``start..end``."""
    positions = tuple(range(start, end + 1))
    return Chunk(
        id=DOCUMENT_ID * 100 + start,
        document_id=DOCUMENT_ID,
        document_position=start,
        text=" ".join(f"c{p}" for p in positions),
        source_positions=positions,
    )


def test_parallel_retriever_collapses_overlapping_child_units_with_expansion_off():
    """Overlapping units from different children never reach the output twice."""
    corpus = _corpus()
    retriever = ParallelRetriever(
        children=[_FixedRetriever([_unit(1, 3)]), _FixedRetriever([_unit(2, 4)])],
        merge_strategy=MergeStrategy.ROUND_ROBIN.value,
        enable_retrieve_then_expand=False,
    )
    retriever.inject_infra(".", corpus, None)

    outcome = retriever.retrieve("anything")
    retrieved = outcome.chunks

    assert len(retrieved) == 1
    assert retrieved[0].source_positions == (1, 2, 3, 4)
    assert retrieved[0].text == "c1 c2 c3 c4"


def test_parallel_retriever_keeps_disjoint_child_units_separate():
    """Units that share no position stay as separate chunks."""
    corpus = _corpus()
    retriever = ParallelRetriever(
        children=[_FixedRetriever([_unit(1, 2)]), _FixedRetriever([_unit(5, 6)])],
        merge_strategy=MergeStrategy.INTERLEAVE.value,
    )
    retriever.inject_infra(".", corpus, None)

    outcome = retriever.retrieve("anything")
    retrieved = outcome.chunks

    assert [chunk.source_positions for chunk in retrieved] == [(1, 2), (5, 6)]


def test_parallel_retriever_has_no_overlap_for_non_adjacent_selection():
    """Chunks i, i+2 and i+3 with window 3 collapse into a single unit."""
    corpus = _corpus()
    retriever = ParallelRetriever(
        children=[
            _FixedRetriever([corpus[DOCUMENT_ID][4], corpus[DOCUMENT_ID][6]]),
            _FixedRetriever([corpus[DOCUMENT_ID][7]]),
        ],
        merge_strategy=MergeStrategy.ROUND_ROBIN.value,
        enable_retrieve_then_expand=True,
        expand_window=3,
    )
    retriever.inject_infra(".", corpus, None)

    outcome = retriever.retrieve("anything")
    retrieved = outcome.chunks

    assert len(retrieved) == 1
    assert retrieved[0].source_positions == (3, 4, 5, 6, 7, 8)


@pytest.mark.parametrize("enabled", [False, True])
def test_finalize_retrieval_never_returns_overlapping_chunks(enabled):
    """Whatever the option, no two returned chunks cover the same position."""
    corpus = _corpus()
    retriever = _expansion_retriever(corpus, enabled=enabled)
    retrieved = [
        _unit(1, 3),
        corpus[DOCUMENT_ID][3],
        _unit(2, 4),
        corpus[DOCUMENT_ID][8],
        corpus[DOCUMENT_ID][8],
    ]

    final = retriever._finalize_retrieval(retrieved)

    covered = [
        position
        for chunk in final
        for position in (chunk.source_positions or (chunk.document_position,))
    ]
    assert len(covered) == len(set(covered))


def test_pipeline_multi_query_merge_collapses_overlapping_units():
    """Units from different queries that overlap reach the prompt once."""
    corpus = _corpus()
    retriever = _expansion_retriever(corpus)

    merged = retriever.collapse_overlapping_chunks(
        merge_round_robin([[_unit(4, 6)], [_unit(5, 7)]])
    )

    assert len(merged) == 1
    assert merged[0].source_positions == (4, 5, 6, 7)


class _FixedScoreCrossEncoder(CrossEncoderRetriever):
    """Cross-encoder whose score depends only on the chunk's position."""

    SCORES = {2: 1.0, 3: 5.0, 4: 2.0, 5: 4.0}

    def _cross_score(self, query: str, chunks: List[Chunk]) -> List[float]:
        """Score every candidate by its document position."""
        return [self.SCORES[chunk.document_position] for chunk in chunks]


def _cross_encoder_retriever(
    corpus: Dict[int, Dict[int, Chunk]],
    positions: Tuple[int, ...],
    *,
    top_k: int,
) -> _FixedScoreCrossEncoder:
    """Build a fixed-score cross-encoder over the given candidate positions."""
    candidates = [corpus[DOCUMENT_ID][position] for position in positions]
    retriever = _FixedScoreCrossEncoder(
        children=[_FixedRetriever(candidates)],
        top_k=top_k,
        enable_retrieve_then_expand=True,
        expand_window=3,
    )
    retriever.inject_infra(".", corpus, None)
    return retriever


def test_cross_encoder_score_trace_lists_the_scored_candidates():
    """The trace scores every candidate; the unit is built around the best one."""
    retriever = _cross_encoder_retriever(_corpus(), (3, 4), top_k=1)

    outcome = retriever.retrieve("anything")
    retrieved = outcome.chunks
    trace = outcome.trace

    assert len(retrieved) == 1
    assert retrieved[0].source_positions == (2, 3, 4)
    assert trace["chunks"] == [f"{DOCUMENT_ID}_2"]
    by_ref = {entry["ref"]: entry["score"] for entry in trace["scores"]}
    assert by_ref == {f"{DOCUMENT_ID}_3": 5.0, f"{DOCUMENT_ID}_4": 2.0}


# -- Dense integration -------------------------------------------------------

#: Vector size of the fake sentence model, so no download happens.
FAKE_EMBEDDING_DIM = 8

#: Chunks in the dense corpus, enough for a centred window.
DENSE_CORPUS_SIZE = 5

#: Query the fake model scores; any chunk is a valid answer.
DENSE_QUERY = "passage number 2"


def _dense_retriever(
    model_dir: Path, *, enabled: bool, window: int
) -> DenseEmbeddingRetriever:
    """Build a fitted dense retriever over a five-chunk corpus.

    Parameters
    ----------
    model_dir : Path
        Directory the per-document embedding matrix is written to.
    enabled : bool
        Whether retrieve-then-expand is on.
    window : int
        Width of the expansion window.

    Returns
    -------
    DenseEmbeddingRetriever
        The fitted retriever.
    """
    embedding = MultilingualE5SmallEmbedding()
    with_fake_model(embedding, dim=FAKE_EMBEDDING_DIM)
    chunks = {
        DOCUMENT_ID: {
            position: Chunk(
                id=DOCUMENT_ID * 100 + position,
                document_id=DOCUMENT_ID,
                document_position=position,
                text=f"passage number {position}",
            )
            for position in range(DENSE_CORPUS_SIZE)
        }
    }
    persistence = DensePersistence(
        matrix_dirs={DOCUMENT_ID: str(model_dir)}, embedding_model_id=1
    )
    retriever = DenseEmbeddingRetriever(
        embedding_model=embedding,
        vector_database=in_memory_database(),
        top_k=1,
        enable_retrieve_then_expand=enabled,
        expand_window=window,
    )
    retriever.inject_infra(str(model_dir), chunks, persistence)
    retriever.init_model()
    return retriever


def test_dense_retriever_widens_its_chunks_when_expansion_is_on(tmp_path):
    """The dense retriever applies retrieve-then-expand like every other leaf."""
    plain = _dense_retriever(tmp_path / "plain", enabled=False, window=3)
    retrieved = plain.retrieve(DENSE_QUERY)
    plain_chunks = retrieved.chunks
    centre = plain_chunks[0].document_position

    expanded = _dense_retriever(tmp_path / "expanded", enabled=True, window=3)
    retrieved = expanded.retrieve(DENSE_QUERY)
    chunks = retrieved.chunks
    trace = retrieved.trace

    assert len(chunks) == 1
    covered = chunks[0].source_positions
    assert covered is not None
    assert centre in covered
    assert len(covered) > 1
    assert trace["chunks"] == [f"{DOCUMENT_ID}_{chunks[0].document_position}"]


def test_dense_retriever_returns_the_stored_chunk_when_expansion_is_off(tmp_path):
    """With the stage off the dense retriever keeps the stored chunk whole."""
    retriever = _dense_retriever(tmp_path, enabled=False, window=3)

    retrieved = retriever.retrieve(DENSE_QUERY)
    chunks = retrieved.chunks

    assert len(chunks) == 1
    assert chunks[0].source_positions is None
