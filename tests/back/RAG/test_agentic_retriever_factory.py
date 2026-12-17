"""Factory and setup-service integration tests for the agentic retrievers.

Covers both construction paths: the pure :class:`RetrieverFactory` (nested
``{component, params}`` resolution for ``llm_model`` and ``prompt``) and the
DB-backed :class:`RetrieverSetupService` (the ``llm_model`` resolved through
:class:`RetrievalLLMService` and persisted as a bridge). A regression case
confirms an existing composite (``ParallelRetriever``) still constructs with
component-free params through both paths.
"""

from __future__ import annotations

import copy
import uuid
from typing import Any, Dict, List, Tuple

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from DashAI.back.core.schema_fields import (
    BaseSchema,
    int_field,
    schema_field,
)
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dataloaders.classes.dashai_document import DashAIDocument
from DashAI.back.dependencies.database.models import (
    GenerativeSession,
    RAGPipeline,
    RAGRetriever,
)
from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.models.lazy_llm import LazyLLM
from DashAI.back.models.RAG.documents import Chunk, SourceDocument
from DashAI.back.models.RAG.exceptions import RAGRetrieverEvaluationError
from DashAI.back.models.RAG.prompts.evaluation import (
    AgenticRerankerPrompt,
    AgenticRetrieverPrompt,
    CustomAgenticRetrieverPrompt,
    DefaultAgenticRerankerPrompt,
    DefaultAgenticRetrieverPrompt,
)
from DashAI.back.models.RAG.prompts.evaluation.default_agentic_reranker_prompt import (
    TEMPLATES as FILTER_TEMPLATES,
)
from DashAI.back.models.RAG.prompts.evaluation.default_agentic_retriever_prompt import (  # noqa: E501
    TEMPLATES as SUFFICIENCY_TEMPLATES,
)
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.models.RAG.retrievers.capabilities import ChunkScorer
from DashAI.back.models.RAG.retrievers.composite.agentic_ensemble_retriever import (  # noqa: E501
    AgenticEnsembleRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.agentic_reranker_retriever import (
    AgenticRerankerRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.agentic_single_retriever import (  # noqa: E501
    AgenticSingleRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.composite_retriever import (
    CompositeRetriever,
)
from DashAI.back.models.RAG.retrievers.composite.retrieval_context import (
    RetrievalContext,
)
from DashAI.back.models.RAG.retrievers.retriever_factory import RetrieverFactory
from DashAI.back.models.RAG.retrievers.sparse.sparse_retriever import SparseRetriever
from DashAI.back.models.text_to_text_generation_model import (
    FunctionCallResult,
    TextToTextGenerationTaskModel,
)
from DashAI.back.services.RAG.retriever_setup_service import RetrieverSetupService
from tests.back.RAG.conftest import rag_session_columns

# ---------------------------------------------------------------------------
# stubs
# ---------------------------------------------------------------------------


def _stub_chunk() -> Chunk:
    """Return a deterministic chunk for stubs that must produce a pool."""
    return Chunk(
        id=101,
        document_id=1,
        document_position=0,
        text="stub-chunk",
    )


class _EmptyLLMSchema(BaseSchema):
    """Empty schema for the stub LLM."""


class StubFactoryLLM(TextToTextGenerationTaskModel):
    """Minimal function-calling model used as a resolvable ``llm_model``."""

    SCHEMA = _EmptyLLMSchema
    SUPPORTS_FUNCTION_CALLING = True
    construction_count = 0

    def __init__(self, **kwargs: Any) -> None:
        """Initialise with an empty parameter set."""
        type(self).construction_count += 1
        self.parameters: Dict[str, Any] = {}

    def generate(self, input: Any) -> List[Any]:
        """Fail: the retriever must use the function-calling route."""
        raise AssertionError("generate() must not be called")

    def generate_function_call(
        self,
        messages: List[Dict[str, str]],
        functions: List[Dict[str, Any]],
    ) -> FunctionCallResult:
        """Return a fixed sufficient verdict."""
        return FunctionCallResult(
            "evaluate_agentic_retrieval",
            {"sufficient": True},
        )


class _LeafSchema(BaseSchema):
    """Empty schema of the childless stub composite."""


class _LeafRetriever(CompositeRetriever, ChunkScorer):
    """Childless composite usable as a pure-path child (no persistence)."""

    CHILD_PARENT = BaseRetriever

    HONORS_TOP_K = True

    SCHEMA = _LeafSchema

    DESCRIPTION = MultilingualString(
        en="Test retriever.",
        es="Recuperador de prueba.",
        pt="Recuperador de teste.",
        de="Testabrufer.",
        zh="测试检索器。",
    )

    def retrieve(
        self, query: str, top_k: int | None = None
    ) -> Tuple[List[Chunk], Dict[str, Any]]:
        """Return one deterministic chunk so the pool is valid."""
        chunks = [_stub_chunk()]
        return chunks, self.build_trace_node(chunks)

    def score_chunks(self, chunk_ids: List[int], query: str) -> List[Tuple[int, float]]:
        """Return no scores."""
        return []

    @property
    def retrieval_top_k(self) -> int:
        """Return a single chunk."""
        return 1


def _source_document(document_id: int, name: str) -> SourceDocument:
    """Build a pipeline document with no content, as retrievers receive them."""
    return SourceDocument(
        id=document_id, file_name=name, content=DashAIDocument(contents={})
    )


class _DocumentedLeafSchema(_LeafSchema):
    """Schema of the document-carrying stub: it declares the names it is given."""

    document_names: list[str]


class _DocumentedLeafRetriever(_LeafRetriever):
    """Composite child that carries its own documents.

    Infrastructure injection replaces ``documents`` with the factory's mapping,
    so the stub's documents are set after it, as a child's own configuration.
    """

    SCHEMA = _DocumentedLeafSchema

    def __init__(self, **kwargs: Any) -> None:
        """Keep the supplied document names until infrastructure is injected."""
        self._document_names: List[str] = kwargs.pop("document_names")
        super().__init__(**kwargs)

    def inject_infra(
        self,
        env_RAG_path: str,  # noqa: N803
        chunks: Dict[int, Dict[int, Chunk]],
        persistence: Any,
        documents: Dict[int, SourceDocument] | None = None,
    ) -> None:
        """Inject the infrastructure, then store this child's own documents."""
        super().inject_infra(env_RAG_path, chunks, persistence, documents)
        self.documents = {
            index: _source_document(index, name)
            for index, name in enumerate(self._document_names, start=1)
        }


class _FactoryRecordingPrompt(AgenticRetrieverPrompt):
    """Sufficiency prompt stub recording the structured format arguments."""

    SCHEMA = BaseSchema

    def __init__(self, **kwargs: Any) -> None:
        """Initialise the recording log and a valid template."""
        self.template = "{input} {chunks}"
        self.calls: List[Dict[str, Any]] = []

    def format(self, **kwargs: Any) -> str:
        """Record the structured arguments."""
        self.calls.append(kwargs)
        return "recorded"


class _StubSparseSchema(BaseSchema):
    """Schema for the stub sparse retriever."""

    top_k: schema_field(
        int_field(gt=0),
        placeholder=5,
        description="Number of chunks to retrieve.",
    )  # type: ignore


class _StubSparseRetriever(SparseRetriever, ChunkScorer):
    """Persistable sparse retriever stub used as a setup-path child."""

    HONORS_TOP_K = True

    SCHEMA = _StubSparseSchema

    def __init__(self, **kwargs: Any) -> None:
        """Store the configured top-k."""
        super().__init__(**kwargs)
        self._top_k = self.params.pop("top_k")

    def init_model(self) -> None:
        """No-op: the stub needs no initialization."""

    def save(self, filename: str = "") -> None:
        """No-op: the stub persists no state."""

    DESCRIPTION = MultilingualString(
        en="Test retriever.",
        es="Recuperador de prueba.",
        pt="Recuperador de teste.",
        de="Testabrufer.",
        zh="测试检索器。",
    )

    def retrieve(
        self, query: str, top_k: int | None = None
    ) -> Tuple[List[Chunk], Dict[str, Any]]:
        """Return one deterministic chunk so the pool is valid."""
        chunks = [_stub_chunk()]
        return chunks, self.build_trace_node(chunks)

    def score_chunks(self, chunk_ids: List[int], query: str) -> List[Tuple[int, float]]:
        """Return no scores."""
        return []

    @property
    def retrieval_top_k(self) -> int:
        """Return the configured top-k."""
        return self._top_k


def _pure_registry() -> ComponentRegistry:
    """Build a minimal registry carrying only the components under test."""
    from DashAI.back.models.RAG.retrievers.composite.parallel_retriever import (
        ParallelRetriever,
    )

    registry = ComponentRegistry()
    for component in (
        StubFactoryLLM,
        DefaultAgenticRetrieverPrompt,
        CustomAgenticRetrieverPrompt,
        DefaultAgenticRerankerPrompt,
        _LeafRetriever,
        _DocumentedLeafRetriever,
        _FactoryRecordingPrompt,
        ParallelRetriever,
        AgenticSingleRetriever,
        AgenticEnsembleRetriever,
        AgenticRerankerRetriever,
    ):
        registry.register_component(component)
    return registry


def _llm_ref() -> Dict[str, Any]:
    """Return a nested ``llm_model`` reference."""
    return {"component": "StubFactoryLLM", "params": {}}


def _prompt_ref() -> Dict[str, Any]:
    """Return a nested ``prompt`` reference with a concrete template."""
    return {
        "component": "DefaultAgenticRetrieverPrompt",
        "params": {"language": "en", "template": SUFFICIENCY_TEMPLATES["en"]},
    }


def _leaf_ref(pure: bool) -> Dict[str, Any]:
    """Return a child reference for the pure or setup path."""
    if pure:
        return {"component": "_LeafRetriever", "params": {"children": []}}
    return {"component": "_StubSparseRetriever", "params": {"top_k": 3}}


def _filter_prompt_ref() -> Dict[str, Any]:
    """Return a nested filter ``prompt`` reference with a concrete template."""
    return {
        "component": "DefaultAgenticRerankerPrompt",
        "params": {"language": "en", "template": FILTER_TEMPLATES["en"]},
    }


# ---------------------------------------------------------------------------
# pure factory path
# ---------------------------------------------------------------------------


def test_pure_factory_builds_single_retriever_with_resolved_refs():
    """The single retriever resolves llm_model/prompt refs and nests children."""
    registry = _pure_registry()
    factory = RetrieverFactory(registry, "C:/tmp/rag", {})
    params = {
        "children": [_leaf_ref(pure=True)],
        "max_iters": 2,
        "max_chunks": 5,
        "llm_model": _llm_ref(),
        "prompt": _prompt_ref(),
    }

    model = factory.create("AgenticSingleRetriever", copy.deepcopy(params)).model

    assert isinstance(model, AgenticSingleRetriever)
    assert isinstance(model.llm_model, StubFactoryLLM)
    assert isinstance(model.prompt, AgenticRetrieverPrompt)
    assert len(model.get_children()) == 1
    assert isinstance(model.get_children()[0], _LeafRetriever)
    summary = model.get_schema_summary()
    assert summary["params"] == {"max_iters": 2, "max_chunks": 5}
    assert summary["children"][0]["class"] == "_LeafRetriever"


@pytest.mark.parametrize(
    "invalid_option",
    [
        {"enable_retrieve_then_expand": "false"},
        {"enable_retrieve_then_expand": None},
        {"expand_window": True},
        {"expand_window": 0},
    ],
    ids=["string-flag", "none-flag", "bool-window", "zero-window"],
)
def test_pure_factory_validates_a_composite_against_its_schema(invalid_option):
    """A composite is validated like a unit retriever before it is built."""
    registry = _pure_registry()
    factory = RetrieverFactory(registry, "C:/tmp/rag", {})
    params = {
        "children": [_leaf_ref(pure=True)],
        "max_iters": 2,
        "max_chunks": 5,
        "llm_model": _llm_ref(),
        "prompt": _prompt_ref(),
        **invalid_option,
    }

    with pytest.raises(ValidationError):
        factory.create("AgenticSingleRetriever", params)


def test_pure_factory_rejects_an_undeclared_composite_parameter():
    """A composite configuration with a parameter its schema lacks fails loudly."""
    registry = _pure_registry()
    factory = RetrieverFactory(registry, "C:/tmp/rag", {})
    params = {
        "children": [_leaf_ref(pure=True)],
        "max_iters": 2,
        "max_chunks": 5,
        "llm_model": _llm_ref(),
        "prompt": _prompt_ref(),
        "undeclared_parameter": 1,
    }

    with pytest.raises(ValidationError, match="undeclared_parameter"):
        factory.create("AgenticSingleRetriever", params)


def test_pure_factory_collects_child_documents_for_the_prompt():
    """The factory path collects child documents when the composite has none."""
    registry = _pure_registry()
    factory = RetrieverFactory(registry, "C:/tmp/rag", {})
    params = {
        "children": [
            {
                "component": "_DocumentedLeafRetriever",
                "params": {"children": [], "document_names": ["factory-doc"]},
            }
        ],
        "max_iters": 2,
        "max_chunks": 5,
        "llm_model": _llm_ref(),
        "prompt": {"component": "_FactoryRecordingPrompt", "params": {}},
    }

    model = factory.create("AgenticSingleRetriever", copy.deepcopy(params)).model
    model.retrieve("q")

    assert isinstance(model.prompt, _FactoryRecordingPrompt)
    documents = model.prompt.calls[0]["documents"]
    assert documents == [
        {"document_id": 1, "name": "factory-doc", "chunks": 0, "pages": 0}
    ]


def test_context_merges_partial_parent_documents_with_children():
    """Parent documents win on id collisions and children fill the gaps."""
    registry = _pure_registry()
    factory = RetrieverFactory(registry, "C:/tmp/rag", {})
    params = {
        "children": [
            {
                "component": "_DocumentedLeafRetriever",
                "params": {
                    "children": [],
                    "document_names": ["child-doc", "child-doc-2"],
                },
            }
        ],
        "max_iters": 2,
        "max_chunks": 5,
        "llm_model": _llm_ref(),
        "prompt": {"component": "_FactoryRecordingPrompt", "params": {}},
    }
    model = factory.create("AgenticSingleRetriever", copy.deepcopy(params)).model
    model.documents = {
        1: _source_document(1, "parent-doc"),
        3: _source_document(3, "parent-doc-3"),
    }

    context = RetrievalContext.from_retriever(model)
    documents = context.documents()

    assert documents[1].file_name == "parent-doc"
    assert documents[2].file_name == "child-doc-2"
    assert documents[3].file_name == "parent-doc-3"


def test_pure_factory_builds_ensemble_retriever_with_resolved_refs():
    """The ensemble retriever resolves refs and builds every child."""
    registry = _pure_registry()
    factory = RetrieverFactory(registry, "C:/tmp/rag", {})
    params = {
        "children": [_leaf_ref(pure=True), _leaf_ref(pure=True)],
        "max_iters": 2,
        "max_chunks": 5,
        "llm_model": _llm_ref(),
        "prompt": _prompt_ref(),
    }

    model = factory.create("AgenticEnsembleRetriever", copy.deepcopy(params)).model

    assert isinstance(model, AgenticEnsembleRetriever)
    assert isinstance(model.llm_model, StubFactoryLLM)
    assert isinstance(model.prompt, AgenticRetrieverPrompt)
    assert len(model.get_children()) == 2


def test_pure_factory_builds_reranker_retriever_with_resolved_refs():
    """The reranker retriever resolves llm_model/prompt refs and nests its child."""
    registry = _pure_registry()
    factory = RetrieverFactory(registry, "C:/tmp/rag", {})
    params = {
        "children": [_leaf_ref(pure=True)],
        "k1": 6,
        "top_k": 2,
        "llm_model": _llm_ref(),
        "prompt": _filter_prompt_ref(),
    }

    model = factory.create("AgenticRerankerRetriever", copy.deepcopy(params)).model

    assert isinstance(model, AgenticRerankerRetriever)
    assert isinstance(model.llm_model, StubFactoryLLM)
    assert isinstance(model.prompt, AgenticRerankerPrompt)
    assert len(model.get_children()) == 1
    assert isinstance(model.get_children()[0], _LeafRetriever)
    summary = model.get_schema_summary()
    assert summary["params"] == {"k1": 6, "top_k": 2}


def test_pure_factory_rejects_retriever_prompt_for_reranker_retriever():
    """The reranker retriever only accepts its own prompt family."""
    registry = _pure_registry()
    factory = RetrieverFactory(registry, "C:/tmp/rag", {})
    params = {
        "children": [_leaf_ref(pure=True)],
        "k1": 6,
        "top_k": 2,
        "llm_model": _llm_ref(),
        "prompt": _prompt_ref(),
    }

    with pytest.raises(RAGRetrieverEvaluationError, match="AgenticRerankerPrompt"):
        factory.create("AgenticRerankerRetriever", copy.deepcopy(params))


def test_pure_factory_stores_raw_trace_params():
    """The factory snapshots the raw construction params on every model."""
    registry = _pure_registry()
    factory = RetrieverFactory(registry, "C:/tmp/rag", {})
    params = {
        "children": [_leaf_ref(pure=True)],
        "max_iters": 2,
        "max_chunks": 5,
        "llm_model": _llm_ref(),
        "prompt": _prompt_ref(),
    }

    model = factory.create("AgenticSingleRetriever", copy.deepcopy(params)).model

    assert model._trace_params["max_iters"] == 2
    assert model._trace_params["prompt"]["component"] == "DefaultAgenticRetrieverPrompt"
    child = model.get_children()[0]
    assert isinstance(child, _LeafRetriever)
    assert child._trace_params["children"] == []


def test_pure_factory_parallel_retriever_unchanged():
    """A component-free composite still builds exactly as before."""
    from DashAI.back.models.RAG.retrievers.composite.parallel_retriever import (
        ParallelRetriever,
    )

    registry = _pure_registry()
    factory = RetrieverFactory(registry, "C:/tmp/rag", {})
    params = {
        "children": [_leaf_ref(pure=True), _leaf_ref(pure=True)],
        "merge_strategy": "round_robin",
    }

    model = factory.create("ParallelRetriever", copy.deepcopy(params)).model

    assert isinstance(model, ParallelRetriever)
    assert len(model.get_children()) == 2


# ---------------------------------------------------------------------------
# setup-service path
# ---------------------------------------------------------------------------


def _create_pipeline(db) -> RAGPipeline:
    """Insert and return a committed session + pipeline pair."""
    session = GenerativeSession(
        **rag_session_columns({}),
        name=f"adaptive_{uuid.uuid4().hex[:8]}",
        description=None,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    pipeline = RAGPipeline(
        session_id=session.id,
        name="",
        description=None,
        parameters=None,
    )
    db.add(pipeline)
    db.commit()
    db.refresh(pipeline)
    return pipeline


def test_setup_service_builds_single_retriever_and_persists_bridge(client: TestClient):
    """The setup service resolves refs and persists the composite bridge."""
    registry = client.app.container["component_registry"]
    registry.register_component(StubFactoryLLM)
    registry.register_component(_StubSparseRetriever)
    session_factory = client.app.container["session_factory"]
    rag_path = str(client.app.container["config"]["RAG_PATH"])

    with session_factory() as db:
        pipeline = _create_pipeline(db)
        service = RetrieverSetupService(
            db,
            registry,
            rag_path,
            {},
            chunk_set_id=1,
            pipeline_id=pipeline.id,
            chunking_key="test-chunking",
        )
        params = {
            "children": [_leaf_ref(pure=False)],
            "max_iters": 2,
            "max_chunks": 5,
            "llm_model": _llm_ref(),
            "prompt": _prompt_ref(),
        }

        before = StubFactoryLLM.construction_count
        result = service.setup("AgenticSingleRetriever", params)

        assert isinstance(result.model, AgenticSingleRetriever)
        assert isinstance(result.model.llm_model, LazyLLM)
        assert result.model.llm_model.is_loaded is False
        assert StubFactoryLLM.construction_count == before
        assert isinstance(result.model.prompt, AgenticRetrieverPrompt)
        bridge = db.query(RAGRetriever).get(result.db_record_id)
        assert bridge is not None
        assert bridge.class_name == "AgenticSingleRetriever"

        # The DB-backed configuration still exists; the model loads on use.
        assert result.db_record_id > 0
        result.model.retrieve("query")
        assert StubFactoryLLM.construction_count == before + 1
        assert result.model.llm_model.is_loaded is True

        # Closing the composite releases its evaluation LLM.
        result.model.close()
        assert result.model.llm_model.is_loaded is False


def test_setup_service_shares_one_helper_llm_between_identical_nested_retrievers(
    client: TestClient,
):
    """Identical helper configs in sibling retrievers share one LazyLLM proxy.

    The factory (the lazy backend constructor) must run once for the pair, not
    once per retriever, because both nest the same ``llm_model`` reference.
    """
    registry = client.app.container["component_registry"]
    registry.register_component(StubFactoryLLM)
    registry.register_component(_StubSparseRetriever)
    session_factory = client.app.container["session_factory"]
    rag_path = str(client.app.container["config"]["RAG_PATH"])

    with session_factory() as db:
        pipeline = _create_pipeline(db)
        service = RetrieverSetupService(
            db,
            registry,
            rag_path,
            {},
            chunk_set_id=1,
            pipeline_id=pipeline.id,
            chunking_key="test-chunking",
        )
        agentic_child = {
            "component": "AgenticSingleRetriever",
            "params": {
                "children": [_leaf_ref(pure=False)],
                "max_iters": 2,
                "max_chunks": 5,
                "llm_model": _llm_ref(),
                "prompt": _prompt_ref(),
            },
        }
        result = service.setup(
            "ParallelRetriever",
            {
                "children": [agentic_child, copy.deepcopy(agentic_child)],
                "merge_strategy": "round_robin",
            },
        )

        first, second = result.model.get_children()
        assert first.llm_model is second.llm_model

        before = StubFactoryLLM.construction_count
        first.retrieve("query")
        second.retrieve("query")
        assert StubFactoryLLM.construction_count == before + 1


def test_setup_service_parallel_retriever_unchanged(client: TestClient):
    """A component-free composite still sets up through the service."""
    from DashAI.back.models.RAG.retrievers.composite.parallel_retriever import (
        ParallelRetriever,
    )

    registry = client.app.container["component_registry"]
    registry.register_component(_StubSparseRetriever)
    session_factory = client.app.container["session_factory"]
    rag_path = str(client.app.container["config"]["RAG_PATH"])

    with session_factory() as db:
        pipeline = _create_pipeline(db)
        service = RetrieverSetupService(
            db,
            registry,
            rag_path,
            {},
            chunk_set_id=1,
            pipeline_id=pipeline.id,
            chunking_key="test-chunking",
        )
        params = {
            "children": [_leaf_ref(pure=False), _leaf_ref(pure=False)],
            "merge_strategy": "round_robin",
        }

        result = service.setup("ParallelRetriever", params)

        assert isinstance(result.model, ParallelRetriever)
        assert len(result.model.get_children()) == 2


def test_setup_service_rejects_an_invalid_composite_before_persisting_children(
    client: TestClient,
):
    """An invalid composite validates first, so no child bridge row is written."""
    from DashAI.back.models.RAG.exceptions import RAGRetrieverEmptyChildrenError

    registry = client.app.container["component_registry"]
    registry.register_component(_StubSparseRetriever)
    session_factory = client.app.container["session_factory"]
    rag_path = str(client.app.container["config"]["RAG_PATH"])

    with session_factory() as db:
        pipeline = _create_pipeline(db)
        service = RetrieverSetupService(
            db,
            registry,
            rag_path,
            {},
            chunk_set_id=1,
            pipeline_id=pipeline.id,
            chunking_key="test-chunking",
        )
        rows_before = db.query(RAGRetriever).count()
        invalid = {
            "children": [_leaf_ref(pure=False), _leaf_ref(pure=False)],
            "merge_strategy": "not-a-merge-strategy",
        }

        with pytest.raises(ValidationError):
            service.setup("ParallelRetriever", invalid)
        assert db.query(RAGRetriever).count() == rows_before

        with pytest.raises(RAGRetrieverEmptyChildrenError):
            service.setup(
                "ParallelRetriever", {"children": [], "merge_strategy": "round_robin"}
            )


def test_setup_service_rejects_a_composite_persistence_of_another_family(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """The setup path enforces PERSISTENCE_TYPE before any child is persisted."""
    from DashAI.back.models.RAG.retrievers.persistence import SparsePersistence

    registry = client.app.container["component_registry"]
    registry.register_component(_StubSparseRetriever)
    session_factory = client.app.container["session_factory"]
    rag_path = str(client.app.container["config"]["RAG_PATH"])
    monkeypatch.setattr(
        RetrieverSetupService,
        "_build_composite_persistence_for",
        lambda self, model_class, params: SparsePersistence(model_dir=None),
    )

    with session_factory() as db:
        pipeline = _create_pipeline(db)
        service = RetrieverSetupService(
            db,
            registry,
            rag_path,
            {},
            chunk_set_id=1,
            pipeline_id=pipeline.id,
            chunking_key="test-chunking",
        )
        rows_before = db.query(RAGRetriever).count()
        params = {
            "children": [_leaf_ref(pure=False), _leaf_ref(pure=False)],
            "merge_strategy": "round_robin",
        }

        with pytest.raises(TypeError, match="CompositePersistence"):
            service.setup("ParallelRetriever", params)
        assert db.query(RAGRetriever).count() == rows_before


def test_setup_service_missing_children_fails_loudly(client: TestClient):
    """A composite without a children key is an error, never an empty default."""
    from DashAI.back.models.RAG.exceptions import RAGReferenceValidationError

    registry = client.app.container["component_registry"]
    session_factory = client.app.container["session_factory"]
    rag_path = str(client.app.container["config"]["RAG_PATH"])

    with session_factory() as db:
        pipeline = _create_pipeline(db)
        service = RetrieverSetupService(
            db,
            registry,
            rag_path,
            {},
            chunk_set_id=1,
            pipeline_id=pipeline.id,
            chunking_key="test-chunking",
        )

        with pytest.raises(RAGReferenceValidationError, match="children"):
            service.setup("ParallelRetriever", {"merge_strategy": "round_robin"})
