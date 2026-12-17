"""Unit tests for RAGPipeline and RAGPipelineConfig.

Tests the configuration parsing (RAGPipelineConfig.from_kwargs) and the
pipeline's generate() method using mocks for retriever, prompt, and LLM.

These tests do NOT require a database connection for the config tests.
The generate() tests use MagicMock for all dependencies.
"""

from __future__ import annotations

import logging
import time
from unittest.mock import MagicMock

import pytest

from DashAI.back.models.RAG.documents.chunk import Chunk
from DashAI.back.models.RAG.exceptions import (
    RAGPipelineConfigError,
    RAGPipelineInputError,
    RAGPipelineRuntimeError,
)
from DashAI.back.models.RAG.RAG_constants import (
    RAG_INFRA_KEYS,
    RAG_PROGRESS_STAGE_GENERATING,
    RAG_PROGRESS_STAGE_KEY,
)
from DashAI.back.models.RAG.RAG_pipeline import (
    ChunkReference,
    ModelRef,
    PipelineStageTimings,
    RAGGenerationOutput,
    RAGPipeline,
    RAGPipelineConfig,
    _chunk_label,
)
from DashAI.back.models.RAG.retrievers.retrieval_result import RetrievalResult
from DashAI.back.models.RAG.retrievers.trace_utils import chunk_ref

# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


class _RetrieverDouble(MagicMock):
    """Retriever mock whose checked call goes through its ``retrieve`` mock."""


def _valid_kwargs(**overrides) -> dict:
    """Build a minimal valid kwargs dict for RAGPipelineConfig.from_kwargs()."""
    base = {
        "session_id": 1,
        "db": MagicMock(),
        "component_registry": MagicMock(),
        "env_RAG_path": "/tmp/rag",
        "documents": [10, 20],
        "prompt": {
            "component": "DefaultRAGGenerationPrompt",
            "params": {"language": "en"},
        },
        "chunking_model": {
            "component": "CharacterChunkModel",
            "params": {"chunk_size": 200},
        },
        "retriever_model": {"component": "BM25Retriever", "params": {"top_k": 5}},
        "generation_model": {"component": "StubLLM", "params": {}},
    }
    base.update(overrides)
    return base


def _retriever_stub(chunks):
    """A :class:`RetrievalResult`, the shape every retriever now returns."""
    return RetrievalResult(
        chunks,
        {
            "name": "MockRetriever",
            "chunks": [chunk_ref(c) for c in chunks],
            "schema_summary": {"class": "MockRetriever", "params": {}},
        },
    )


def _make_pipeline(
    documents=None,
    retriever=None,
    prompt_model=None,
    llm_model=None,
    chunks=None,
) -> RAGPipeline:
    """Build a RAGPipeline with mock dependencies for generate() tests."""
    config = MagicMock(spec=RAGPipelineConfig)
    config.session_id = 1
    config.documents = [1, 2]

    if documents is None:
        doc1 = MagicMock()
        doc1.file_name = "doc1.txt"
        doc2 = MagicMock()
        doc2.file_name = "doc2.txt"
        documents = {1: doc1, 2: doc2}

    if retriever is None:
        retriever = _RetrieverDouble()
        retriever.retrieve.return_value = _retriever_stub([])

    if isinstance(retriever, MagicMock):
        # The mocked retrievers return no overlapping chunks.
        retriever.collapse_overlapping_chunks.side_effect = lambda chunks: chunks

    if prompt_model is None:
        prompt_model = MagicMock()
        prompt_model.format.return_value = "formatted prompt"

    if llm_model is None:
        llm_model = MagicMock()
        llm_model.generate.return_value = ["stub answer"]

    if chunks is None:
        chunks = {}

    return RAGPipeline(
        config=config,
        pipeline_id=100,
        chunking_model_id=200,
        documents=documents,
        chunks=chunks,
        prompt_model=prompt_model,
        chunking_model=MagicMock(),
        retriever=retriever,
        llm_model=llm_model,
    )


class _SleepingRetriever:
    """Non-mock retriever whose retrieve() sleeps to make timing observable."""

    def __init__(self, sleep_seconds: float, chunks=None):
        self.sleep_seconds = sleep_seconds
        self.chunks = [] if chunks is None else chunks

    def close(self) -> None:
        """Part of the stage contract: nothing to release."""

    def collapse_overlapping_chunks(self, chunks):
        """Stub: this retriever returns no overlapping chunks."""
        return chunks

    def retrieve(self, query):
        time.sleep(self.sleep_seconds)
        return _retriever_stub(self.chunks)


# ===================================================================
# RAGPipelineConfig.from_kwargs() — missing infrastructure keys
# ===================================================================


class TestRAGPipelineConfigMissingInfraKeys:
    """Verify that missing infrastructure keys raise RAGPipelineConfigError."""

    def test_missing_session_id(self):
        """Missing 'session_id' → RAGPipelineConfigError."""
        kwargs = _valid_kwargs()
        del kwargs["session_id"]
        with pytest.raises(RAGPipelineConfigError, match="Missing required parameters"):
            RAGPipelineConfig.from_kwargs(**kwargs)

    def test_missing_db(self):
        """Missing 'db' → RAGPipelineConfigError."""
        kwargs = _valid_kwargs()
        del kwargs["db"]
        with pytest.raises(RAGPipelineConfigError, match="Missing required parameters"):
            RAGPipelineConfig.from_kwargs(**kwargs)

    def test_missing_component_registry(self):
        """Missing 'component_registry' → RAGPipelineConfigError."""
        kwargs = _valid_kwargs()
        del kwargs["component_registry"]
        with pytest.raises(RAGPipelineConfigError, match="Missing required parameters"):
            RAGPipelineConfig.from_kwargs(**kwargs)

    def test_missing_env_rag_path(self):
        """Missing 'env_RAG_path' → RAGPipelineConfigError."""
        kwargs = _valid_kwargs()
        del kwargs["env_RAG_path"]
        with pytest.raises(RAGPipelineConfigError, match="Missing required parameters"):
            RAGPipelineConfig.from_kwargs(**kwargs)

    def test_missing_all_infra_keys(self):
        """Missing all infra keys → RAGPipelineConfigError listing all of them."""
        kwargs = _valid_kwargs()
        for key in RAG_INFRA_KEYS:
            del kwargs[key]
        with pytest.raises(RAGPipelineConfigError, match="Missing required parameters"):
            RAGPipelineConfig.from_kwargs(**kwargs)


# ===================================================================
# RAGPipelineConfig.from_kwargs() — missing model keys
# ===================================================================


class TestRAGPipelineConfigMissingModelKeys:
    """Verify that missing model keys raise RAGPipelineConfigError."""

    def test_missing_prompt(self):
        """Missing 'prompt' → RAGPipelineConfigError."""
        kwargs = _valid_kwargs()
        del kwargs["prompt"]
        with pytest.raises(RAGPipelineConfigError, match="Missing required parameters"):
            RAGPipelineConfig.from_kwargs(**kwargs)

    def test_missing_chunking_model(self):
        """Missing 'chunking_model' → RAGPipelineConfigError."""
        kwargs = _valid_kwargs()
        del kwargs["chunking_model"]
        with pytest.raises(RAGPipelineConfigError, match="Missing required parameters"):
            RAGPipelineConfig.from_kwargs(**kwargs)

    def test_missing_retriever_model(self):
        """Missing 'retriever_model' → RAGPipelineConfigError."""
        kwargs = _valid_kwargs()
        del kwargs["retriever_model"]
        with pytest.raises(RAGPipelineConfigError, match="Missing required parameters"):
            RAGPipelineConfig.from_kwargs(**kwargs)

    def test_missing_generation_model(self):
        """Missing 'generation_model' → RAGPipelineConfigError."""
        kwargs = _valid_kwargs()
        del kwargs["generation_model"]
        with pytest.raises(RAGPipelineConfigError, match="Missing required parameters"):
            RAGPipelineConfig.from_kwargs(**kwargs)


# ===================================================================
# RAGPipelineConfig.from_kwargs() — malformed model refs
# ===================================================================


class TestRAGPipelineConfigMalformedModelRefs:
    """Verify that malformed model references raise RAGPipelineConfigError."""

    def test_model_ref_not_a_dict(self):
        """Model ref that is a string (not dict) → RAGPipelineConfigError."""
        kwargs = _valid_kwargs(prompt="not_a_dict")
        with pytest.raises(RAGPipelineConfigError, match="must be a dict"):
            RAGPipelineConfig.from_kwargs(**kwargs)

    def test_model_ref_is_list(self):
        """Model ref that is a list → RAGPipelineConfigError."""
        kwargs = _valid_kwargs(retriever_model=[1, 2, 3])
        with pytest.raises(RAGPipelineConfigError, match="must be a dict"):
            RAGPipelineConfig.from_kwargs(**kwargs)

    def test_model_ref_missing_component_key(self):
        """Model ref dict without 'component' → RAGPipelineConfigError."""
        kwargs = _valid_kwargs(prompt={"params": {"language": "en"}})
        with pytest.raises(RAGPipelineConfigError, match="Missing 'component'"):
            RAGPipelineConfig.from_kwargs(**kwargs)

    def test_model_ref_missing_params_key(self):
        """Model ref dict without 'params' → RAGPipelineConfigError."""
        kwargs = _valid_kwargs(chunking_model={"component": "CharacterChunkModel"})
        with pytest.raises(RAGPipelineConfigError, match="Missing 'params'"):
            RAGPipelineConfig.from_kwargs(**kwargs)


# ===================================================================
# RAGPipelineConfig.from_kwargs() — unknown/extra parameters
# ===================================================================


class TestRAGPipelineConfigExtraKeys:
    """Verify that extra/unknown keys raise RAGPipelineConfigError."""

    def test_extra_key_raises(self):
        """An unknown key in kwargs → RAGPipelineConfigError."""
        kwargs = _valid_kwargs(prompt_id=42)
        with pytest.raises(RAGPipelineConfigError, match="Unknown parameters"):
            RAGPipelineConfig.from_kwargs(**kwargs)

    def test_multiple_extra_keys(self):
        """Multiple unknown keys → RAGPipelineConfigError listing them."""
        kwargs = _valid_kwargs(foo="bar", baz=123)
        with pytest.raises(RAGPipelineConfigError, match="Unknown parameters"):
            RAGPipelineConfig.from_kwargs(**kwargs)


# ===================================================================
# RAGPipelineConfig.from_kwargs() — valid kwargs
# ===================================================================


class TestRAGPipelineConfigValid:
    """Verify that valid kwargs produce a correct RAGPipelineConfig."""

    def test_valid_kwargs_returns_config(self):
        """All required keys present → returns RAGPipelineConfig."""
        kwargs = _valid_kwargs()
        config = RAGPipelineConfig.from_kwargs(**kwargs)
        assert isinstance(config, RAGPipelineConfig)
        assert config.session_id == 1
        assert config.documents == [10, 20]
        assert config.env_RAG_path == "/tmp/rag"

    def test_documents_are_normalized_to_integers(self):
        """String document ids are coerced so they match Chunk.document_id."""
        kwargs = _valid_kwargs()
        kwargs["documents"] = ["10", "20"]

        config = RAGPipelineConfig.from_kwargs(**kwargs)

        assert config.documents == [10, 20]

    def test_invalid_documents_raise(self):
        """A non-integer document id is a configuration error."""
        kwargs = _valid_kwargs()
        kwargs["documents"] = ["not-an-id"]

        with pytest.raises(RAGPipelineConfigError, match="list of integers"):
            RAGPipelineConfig.from_kwargs(**kwargs)

    def test_model_refs_parsed_correctly(self):
        """Model refs are parsed into ModelRef dataclass instances."""
        kwargs = _valid_kwargs()
        config = RAGPipelineConfig.from_kwargs(**kwargs)
        assert isinstance(config.prompt, ModelRef)
        assert config.prompt.component == "DefaultRAGGenerationPrompt"
        assert config.prompt.params == {"language": "en"}
        assert isinstance(config.chunking_model, ModelRef)
        assert config.chunking_model.component == "CharacterChunkModel"
        assert isinstance(config.retriever_model, ModelRef)
        assert config.retriever_model.component == "BM25Retriever"
        assert isinstance(config.generation_model, ModelRef)
        assert config.generation_model.component == "StubLLM"


# ===================================================================
# RAGPipeline.generate() — input validation
# ===================================================================


class TestRAGPipelineGenerateInputValidation:
    """Verify that generate() rejects invalid inputs."""

    def test_empty_input_data(self):
        """Empty tuple → RAGPipelineInputError."""
        pipeline = _make_pipeline()
        with pytest.raises(RAGPipelineInputError, match="must not be empty"):
            pipeline.generate(())

    def test_empty_list_input(self):
        """Empty list → RAGPipelineInputError."""
        pipeline = _make_pipeline()
        with pytest.raises(RAGPipelineInputError, match="must not be empty"):
            pipeline.generate([])

    def test_malformed_input_missing_content_key(self):
        """Dict without 'content' key → RAGPipelineInputError."""
        pipeline = _make_pipeline()
        with pytest.raises(RAGPipelineInputError, match="Malformed input_data"):
            pipeline.generate(({"role": "user", "text": "hello"},))

    def test_input_data_none(self):
        """None input → RAGPipelineInputError (TypeError caught)."""
        pipeline = _make_pipeline()
        with pytest.raises(RAGPipelineInputError):
            pipeline.generate(None)

    def test_input_data_wrong_type(self):
        """String input (not tuple of dicts) → RAGPipelineInputError."""
        pipeline = _make_pipeline()
        with pytest.raises(RAGPipelineInputError):
            pipeline.generate("not a tuple")


# ===================================================================
# RAGPipeline.generate() — runtime errors
# ===================================================================


class TestRAGPipelineGenerateRuntimeErrors:
    """Verify that generate() wraps runtime failures correctly."""

    def test_retriever_raises_exception(self):
        """Retriever failure → RAGPipelineRuntimeError."""
        retriever = _RetrieverDouble()
        retriever.retrieve.side_effect = RuntimeError("index corrupted")
        pipeline = _make_pipeline(retriever=retriever)
        with pytest.raises(RAGPipelineRuntimeError, match="retrieval"):
            pipeline.generate(({"role": "user", "content": "hello"},))

    def test_document_id_not_in_pipeline_documents(self):
        """Retrieved chunk references unknown document → RAGPipelineRuntimeError."""
        chunk = Chunk(id=1, document_id=999, document_position=0, text="orphan")
        retriever = _RetrieverDouble()
        retriever.retrieve.return_value = _retriever_stub([chunk])
        pipeline = _make_pipeline(retriever=retriever)
        with pytest.raises(RAGPipelineRuntimeError, match="not found"):
            pipeline.generate(({"role": "user", "content": "hello"},))

    def test_prompt_format_raises_exception(self):
        """Prompt formatting failure → RAGPipelineRuntimeError."""
        chunk = Chunk(id=1, document_id=1, document_position=0, text="text")
        retriever = _RetrieverDouble()
        retriever.retrieve.return_value = _retriever_stub([chunk])
        prompt_model = MagicMock()
        prompt_model.format.side_effect = ValueError("bad template")
        pipeline = _make_pipeline(retriever=retriever, prompt_model=prompt_model)
        with pytest.raises(RAGPipelineRuntimeError, match="prompt formatting"):
            pipeline.generate(({"role": "user", "content": "hello"},))

    def test_llm_returns_empty_output(self):
        """LLM returns empty list → RAGPipelineRuntimeError."""
        retriever = _RetrieverDouble()
        retriever.retrieve.return_value = _retriever_stub([])
        llm = MagicMock()
        llm.generate.return_value = []
        pipeline = _make_pipeline(retriever=retriever, llm_model=llm)
        with pytest.raises(RAGPipelineRuntimeError, match="empty output"):
            pipeline.generate(({"role": "user", "content": "hello"},))

    def test_llm_returns_non_string_output(self):
        """LLM returns non-string → RAGPipelineRuntimeError."""
        retriever = _RetrieverDouble()
        retriever.retrieve.return_value = _retriever_stub([])
        llm = MagicMock()
        llm.generate.return_value = [42]  # int, not str
        pipeline = _make_pipeline(retriever=retriever, llm_model=llm)
        with pytest.raises(RAGPipelineRuntimeError, match="not a string"):
            pipeline.generate(({"role": "user", "content": "hello"},))

    def test_llm_raises_exception(self):
        """LLM raises exception → RAGPipelineRuntimeError."""
        retriever = _RetrieverDouble()
        retriever.retrieve.return_value = _retriever_stub([])
        llm = MagicMock()
        llm.generate.side_effect = RuntimeError("OOM")
        pipeline = _make_pipeline(retriever=retriever, llm_model=llm)
        with pytest.raises(RAGPipelineRuntimeError, match="LLM generation"):
            pipeline.generate(({"role": "user", "content": "hello"},))


# ===================================================================
# RAGPipeline.generate() — happy path
# ===================================================================


class TestRAGPipelineGenerateHappyPath:
    """Verify the happy path of generate()."""

    def test_returns_correct_output(self):
        """Happy path: returns RAGGenerationOutput with message and chunks."""
        chunk = Chunk(id=1, document_id=1, document_position=0, text="hello world")
        retriever = _RetrieverDouble()
        retriever.retrieve.return_value = _retriever_stub([chunk])
        prompt_model = MagicMock()
        prompt_model.format.return_value = "formatted"
        llm = MagicMock()
        llm.generate.return_value = ["the answer"]
        pipeline = _make_pipeline(
            retriever=retriever,
            prompt_model=prompt_model,
            llm_model=llm,
        )
        result = pipeline.generate(({"role": "user", "content": "what is DashAI?"},))
        assert isinstance(result, RAGGenerationOutput)
        assert result.message == "the answer"
        assert "1_0" in result.chunks
        ref = result.chunks["1_0"]
        assert isinstance(ref, ChunkReference)
        assert ref.document_id == 1
        assert ref.document_name == "doc1.txt"
        assert ref.document_position == 0
        assert ref.text == "hello world"
        assert result.trace == [
            {
                "query": "what is DashAI?",
                "retriever": {
                    "name": "MockRetriever",
                    "chunks": ["1_0"],
                    "schema_summary": {"class": "MockRetriever", "params": {}},
                },
            }
        ]

    def test_history_passed_to_llm(self):
        """History (input_data[:-1]) is forwarded to the LLM as prior messages."""
        retriever = _RetrieverDouble()
        retriever.retrieve.return_value = _retriever_stub([])
        prompt_model = MagicMock()
        prompt_model.format.return_value = "formatted prompt"
        llm = MagicMock()
        llm.generate.return_value = ["answer"]
        pipeline = _make_pipeline(
            retriever=retriever,
            prompt_model=prompt_model,
            llm_model=llm,
        )
        input_data = (
            {"role": "user", "content": "first question"},
            {"role": "assistant", "content": "first answer"},
            {"role": "user", "content": "follow-up question"},
        )
        pipeline.generate(input_data)
        # The LLM should receive history + formatted user message
        call_args = llm.generate.call_args[0][0]
        assert len(call_args) == 3  # 2 history + 1 current
        assert call_args[0] == {"role": "user", "content": "first question"}
        assert call_args[1] == {"role": "assistant", "content": "first answer"}
        assert call_args[2]["role"] == "user"
        assert call_args[2]["content"] == "formatted prompt"

    def test_empty_chunks_returns_empty_dict(self):
        """When retriever returns no chunks, chunks dict is empty."""
        retriever = _RetrieverDouble()
        retriever.retrieve.return_value = _retriever_stub([])
        llm = MagicMock()
        llm.generate.return_value = ["answer with no context"]
        pipeline = _make_pipeline(retriever=retriever, llm_model=llm)
        result = pipeline.generate(({"role": "user", "content": "hello"},))
        assert result.chunks == {}
        assert result.message == "answer with no context"

    def test_multiple_chunks_from_different_documents(self):
        """Multiple chunks from different documents are correctly referenced."""
        chunk1 = Chunk(id=1, document_id=1, document_position=0, text="chunk A")
        chunk2 = Chunk(id=2, document_id=2, document_position=1, text="chunk B")
        retriever = _RetrieverDouble()
        retriever.retrieve.return_value = _retriever_stub([chunk1, chunk2])
        llm = MagicMock()
        llm.generate.return_value = ["multi-doc answer"]
        pipeline = _make_pipeline(retriever=retriever, llm_model=llm)
        result = pipeline.generate(({"role": "user", "content": "compare docs"},))
        assert len(result.chunks) == 2
        assert "1_0" in result.chunks
        assert "2_1" in result.chunks
        assert result.chunks["1_0"].document_name == "doc1.txt"
        assert result.chunks["2_1"].document_name == "doc2.txt"


# ===================================================================
# RAGPipeline.generate() — stage timings
# ===================================================================


class TestRAGPipelineTimings:
    """The pipeline measures each stage with perf_counter."""

    def _run(self):
        retriever = _RetrieverDouble()
        retriever.retrieve.return_value = _retriever_stub([])
        llm = MagicMock()
        llm.generate.return_value = ["answer"]
        pipeline = _make_pipeline(retriever=retriever, llm_model=llm)
        return pipeline.generate(({"role": "user", "content": "hello"},))

    def test_timings_fields_are_non_negative_floats(self):
        timings = self._run().timings
        assert isinstance(timings, PipelineStageTimings)
        for value in timings.to_dict().values():
            assert isinstance(value, float)
            assert value >= 0.0

    def test_total_covers_the_largest_stage(self):
        timings = self._run().timings
        assert timings.total_ms >= max(
            timings.transformation_ms,
            timings.retrieval_ms,
            timings.generation_ms,
        )

    def test_disabled_transformation_is_exactly_zero(self):
        assert self._run().timings.transformation_ms == 0.0

    def test_retrieval_stage_is_actually_measured(self):
        """A 10 ms retrieve must show up as retrieval_ms >= 5 ms (not 0.0)."""
        pipeline = _make_pipeline(retriever=_SleepingRetriever(0.01))
        timings = pipeline.generate(({"role": "user", "content": "hello"},)).timings
        assert timings.retrieval_ms >= 5.0
        assert timings.total_ms >= 5.0

    def test_generating_report_is_outside_generation_timing(self):
        """Reporter overhead on the generating stage is not charged to generation_ms."""
        seen_stages = []

        def reporter(payload):
            stage = payload[RAG_PROGRESS_STAGE_KEY]
            seen_stages.append(stage)
            if stage == RAG_PROGRESS_STAGE_GENERATING:
                time.sleep(0.05)

        pipeline = _make_pipeline()
        timings = pipeline.generate(
            ({"role": "user", "content": "hello"},), progress_callback=reporter
        ).timings

        assert RAG_PROGRESS_STAGE_GENERATING in seen_stages
        # generation_ms covers only prompt build + LLM, so the 50 ms reporter
        # sleep that fires on the generating stage must not appear in it; the
        # mock LLM returns instantly, so a tight bound still has plenty of
        # margin while catching partial leaks too.
        assert timings.generation_ms < 10.0

    def test_to_dict_has_exactly_the_four_keys(self):
        assert list(self._run().timings.to_dict()) == [
            "transformation_ms",
            "retrieval_ms",
            "generation_ms",
            "total_ms",
        ]


# ===================================================================
# ChunkReference to_dict
# ===================================================================


class TestChunkReferenceToDict:
    """Verify ChunkReference serialization."""

    def test_to_dict_returns_all_fields(self):
        """to_dict() returns every field, page included."""
        ref = ChunkReference(
            document_id=5,
            document_name="test.pdf",
            document_position=3,
            text="some text",
        )
        d = ref.to_dict()
        assert d == {
            "document_id": 5,
            "document_name": "test.pdf",
            "document_position": 3,
            "text": "some text",
            "page": None,
            "source_positions": None,
            "citation_number": None,
        }

    def test_citation_number_is_carried_and_serialized(self):
        """A citation number set on the reference appears in to_dict()."""
        ref = ChunkReference(
            document_id=5,
            document_name="test.pdf",
            document_position=3,
            text="some text",
            citation_number=2,
        )
        assert ref.citation_number == 2
        assert ref.to_dict()["citation_number"] == 2

    def test_page_is_carried_into_the_reference(self):
        """A retrieved chunk's page reaches the stored reference."""
        chunk = Chunk(id=1, document_id=1, document_position=0, text="t", page=3)
        pipeline = _make_pipeline()
        pipeline.retriever.retrieve.return_value = _retriever_stub([chunk])

        result = pipeline.generate(({"role": "user", "content": "q"},))

        assert result.chunks["1_0"].page == 3

    def test_expanded_range_is_carried_into_the_reference(self):
        """An expanded unit exposes its covered positions to the frontend."""
        chunk = Chunk(
            id=1,
            document_id=1,
            document_position=3,
            text="c3 c4 c5",
            page=4,
            source_positions=(3, 4, 5),
        )
        pipeline = _make_pipeline()
        pipeline.retriever.retrieve.return_value = _retriever_stub([chunk])

        result = pipeline.generate(({"role": "user", "content": "q"},))

        reference = result.chunks["1_3"]
        assert reference.source_positions == (3, 4, 5)
        assert reference.to_dict()["source_positions"] == [3, 4, 5]


def test_chunk_label_renders_a_contiguous_range():
    """A contiguous window is labelled as a range in the prompt."""
    chunk = Chunk(
        id=1,
        document_id=1,
        document_position=3,
        text="c3 c4 c5",
        source_positions=(3, 4, 5),
    )

    assert _chunk_label(chunk) == "chunks nº 3 to 5"


def test_chunk_label_lists_non_contiguous_positions():
    """A gapped window lists its positions instead of inventing a range."""
    chunk = Chunk(
        id=1,
        document_id=1,
        document_position=1,
        text="c1 c2 c10",
        source_positions=(1, 2, 10),
    )

    assert _chunk_label(chunk) == "chunks nº 1, 2, 10"


# ===================================================================
# RAGPipeline.generate() — inline citations
# ===================================================================


PIPELINE_LOGGER = "DashAI.back.models.RAG.RAG_pipeline"


@pytest.fixture
def pipeline_warnings(caplog, monkeypatch):
    """Capture the pipeline's warnings, even if an earlier test disabled its logger.

    The Alembic migration tests run ``fileConfig``, which disables every
    logger that already exists, so the pipeline logger is re-enabled here.
    """
    monkeypatch.setattr(logging.getLogger(PIPELINE_LOGGER), "disabled", False)
    with caplog.at_level(logging.WARNING, logger=PIPELINE_LOGGER):
        yield caplog


class TestRAGPipelineCitations:
    """Verify citation numbering, prompt numbering and unmatched citations."""

    @staticmethod
    def _two_chunk_pipeline(answer: str, prompt_model=None) -> RAGPipeline:
        """Build a pipeline that retrieves two chunks and returns ``answer``."""
        chunk1 = Chunk(id=1, document_id=1, document_position=0, text="chunk A")
        chunk2 = Chunk(id=2, document_id=2, document_position=1, text="chunk B")
        retriever = _RetrieverDouble()
        retriever.retrieve.return_value = _retriever_stub([chunk1, chunk2])
        llm = MagicMock()
        llm.generate.return_value = [answer]
        return _make_pipeline(
            retriever=retriever,
            prompt_model=prompt_model,
            llm_model=llm,
        )

    def test_chunks_are_numbered_in_retrieval_order(self):
        """Each reference gets a 1-based citation number in retrieval order."""
        pipeline = self._two_chunk_pipeline("answer [1]")
        result = pipeline.generate(({"role": "user", "content": "q"},))
        assert result.chunks["1_0"].citation_number == 1
        assert result.chunks["2_1"].citation_number == 2

    def test_prompt_shows_citation_numbers(self):
        """The chunks text given to the prompt is numbered [1], [2], ..."""
        prompt_model = MagicMock()
        prompt_model.format.return_value = "formatted"
        pipeline = self._two_chunk_pipeline("answer [1]", prompt_model=prompt_model)
        pipeline.generate(({"role": "user", "content": "q"},))
        chunks_text = prompt_model.format.call_args.kwargs["chunks"]
        assert chunks_text.startswith("[1] Document doc1.txt, chunk nº 0, text:")
        assert "\n\n[2] Document doc2.txt, chunk nº 1, text:" in chunks_text

    def test_valid_citations_are_kept_in_message(self):
        """An answer citing retrieved numbers is returned unchanged."""
        pipeline = self._two_chunk_pipeline("Fact one [1] and fact two [2][1].")
        result = pipeline.generate(({"role": "user", "content": "q"},))
        assert result.message == "Fact one [1] and fact two [2][1]."

    def test_out_of_range_citation_keeps_the_answer(self, pipeline_warnings):
        """Citing [5] with 2 chunks retrieved returns the answer and warns."""
        answer = "The footnote [5] says so."
        pipeline = self._two_chunk_pipeline(answer)
        result = pipeline.generate(({"role": "user", "content": "q"},))
        assert result.message == answer
        assert "[5]" in pipeline_warnings.text
        assert "1 to 2" in pipeline_warnings.text

    def test_citation_without_retrieved_chunks_keeps_the_answer(
        self, pipeline_warnings
    ):
        """A citation when retrieval returned nothing returns the answer."""
        retriever = _RetrieverDouble()
        retriever.retrieve.return_value = _retriever_stub([])
        llm = MagicMock()
        llm.generate.return_value = ["claim [1]"]
        pipeline = _make_pipeline(retriever=retriever, llm_model=llm)
        result = pipeline.generate(({"role": "user", "content": "q"},))
        assert result.message == "claim [1]"
        assert "no chunks" in pipeline_warnings.text

    def test_valid_citations_log_no_warning(self, pipeline_warnings):
        """Citations that all match a retrieved chunk log nothing."""
        pipeline = self._two_chunk_pipeline("Fact [1] and fact [2].")
        pipeline.generate(({"role": "user", "content": "q"},))
        assert "Answer cites" not in pipeline_warnings.text

    def test_answer_without_markers_succeeds(self):
        """An answer with no citation markers is returned as-is."""
        pipeline = self._two_chunk_pipeline("Plain answer without sources.")
        result = pipeline.generate(({"role": "user", "content": "q"},))
        assert result.message == "Plain answer without sources."

    def test_duplicate_retrieved_chunk_is_numbered_once(self, pipeline_warnings):
        """A chunk returned twice gets one number and cannot be mis-cited."""
        chunk = Chunk(id=1, document_id=1, document_position=0, text="chunk A")
        other = Chunk(id=2, document_id=2, document_position=1, text="chunk B")
        retriever = _RetrieverDouble()
        retriever.retrieve.return_value = _retriever_stub([chunk, chunk, other])
        prompt_model = MagicMock()
        prompt_model.format.return_value = "formatted"
        llm = MagicMock()
        llm.generate.return_value = ["B is here [2]"]
        pipeline = _make_pipeline(
            retriever=retriever, prompt_model=prompt_model, llm_model=llm
        )
        result = pipeline.generate(({"role": "user", "content": "q"},))
        assert result.chunks["1_0"].citation_number == 1
        assert result.chunks["2_1"].citation_number == 2
        assert "[3]" not in prompt_model.format.call_args.kwargs["chunks"]

        llm.generate.return_value = ["phantom third chunk [3]"]
        pipeline.generate(({"role": "user", "content": "q"},))
        assert "[3]" in pipeline_warnings.text

    def test_bracketed_number_in_code_is_not_a_citation(self):
        """A code sample such as ``x = [9]`` does not fail the answer."""
        answer = "Use `a = [9]` or:\n```python\nx = [7]\n```\nsee [1]."
        pipeline = self._two_chunk_pipeline(answer)
        result = pipeline.generate(({"role": "user", "content": "q"},))
        assert result.message == answer

    def test_expanded_unit_is_numbered_like_a_stored_chunk(self):
        """A retrieve-then-expand unit gets one number and keeps its range label."""
        expanded = Chunk(
            id=1,
            document_id=1,
            document_position=3,
            text="c3 c4 c5",
            source_positions=(3, 4, 5),
        )
        retriever = _RetrieverDouble()
        retriever.retrieve.return_value = _retriever_stub([expanded])
        prompt_model = MagicMock()
        prompt_model.format.return_value = "formatted"
        llm = MagicMock()
        llm.generate.return_value = ["claim [1]"]
        pipeline = _make_pipeline(
            retriever=retriever, prompt_model=prompt_model, llm_model=llm
        )
        result = pipeline.generate(({"role": "user", "content": "q"},))
        assert result.chunks["1_3"].citation_number == 1
        chunks_text = prompt_model.format.call_args.kwargs["chunks"]
        assert chunks_text.startswith("[1] Document doc1.txt, chunks nº 3 to 5, text:")
