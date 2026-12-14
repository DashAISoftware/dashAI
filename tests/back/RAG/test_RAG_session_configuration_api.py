"""Tests for the resolved-configuration and index-status endpoints.

Both endpoints exist so the frontend never has to translate class names, guess
defaults, or work out whether a session's documents are already indexed. These
tests pin exactly that: what comes back is renderable as-is.
"""

import contextlib
import os
import tempfile
import uuid

import pytest
from fastapi.testclient import TestClient

from DashAI.back.core.enums.status import RunStatus
from DashAI.back.core.schema_fields import BaseSchema, int_field, schema_field
from DashAI.back.dependencies.database.models import (
    GenerativeProcess,
    ProcessData,
)
from DashAI.back.job.RAG_job import RAGJob
from DashAI.back.models.text_to_text_generation_model import (
    TextToTextGenerationTaskModel,
)
from DashAI.back.services.RAG.session_configuration_service import (
    SessionConfigurationService,
)
from tests.back.RAG.conftest import (
    RAG_E2E_DOC_TEXT,
    RAG_WORKFLOW_PAYLOAD,
    _add_document_to_session,
)

STUB_ANSWER = "stub answer"


class StubConfigLLMSchema(BaseSchema):
    """Context window and answer budget of the stub, like a real text model."""

    context_window: schema_field(
        int_field(ge=1), placeholder=8192, description="Context window."
    )
    max_tokens: schema_field(
        int_field(ge=1), placeholder=1024, description="Answer budget."
    )


class StubConfigLLM(TextToTextGenerationTaskModel):
    """Deterministic text-to-text model, so no real inference happens."""

    SCHEMA = StubConfigLLMSchema

    def __init__(self, **kwargs):
        """Store parameters without initialising the base class."""
        self.parameters = {}

    def generate(self, prompt):
        """Return a fixed stub answer."""
        return [STUB_ANSWER]


@pytest.fixture(scope="module", autouse=True)
def register_stub_llm(client: TestClient) -> None:
    """Register the stub generation model used by every session here."""
    client.app.container["component_registry"].register_component(StubConfigLLM)


@pytest.fixture
def written_documents() -> list[str]:
    """Collect the document files written by a test, and clean them up."""
    paths: list[str] = []
    yield paths
    for path in paths:
        with contextlib.suppress(OSError):
            os.remove(path)


def _attach_indexable_document(
    client: TestClient, session_id: int, written_documents: list
) -> int:
    """Add a document to a session, with a real file the pipeline can chunk."""
    suffix = f"_config_{uuid.uuid4().hex[:8]}"
    doc_id = _add_document_to_session(client, session_id, suffix=suffix)
    path = os.path.join(tempfile.gettempdir(), f"test_doc{suffix}.txt")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(RAG_E2E_DOC_TEXT)
    written_documents.append(path)
    return doc_id


def _base_generation_model() -> dict:
    """Return the stub generation model reference used by these tests."""
    return {"component": "StubConfigLLM", "params": {}}


def _create_minimal_session(
    client: TestClient, name: str, written_documents: list
) -> "tuple[int, int]":
    """Create a RAG session from the minimum the API accepts, plus a document.

    A session is created empty and gains its documents afterwards, so the two
    steps are bundled here and both ids returned.
    """
    response = client.post(
        "/api/v1/generative-session/",
        json={
            **RAG_WORKFLOW_PAYLOAD,
            "name": name,
            "parameters": {
                "generation_model": {"component": "StubConfigLLM", "params": {}},
            },
        },
    )
    assert response.status_code == 201, response.text
    session_id = response.json()["id"]
    document_id = _attach_indexable_document(client, session_id, written_documents)
    return session_id, document_id


def _run_one_chat_turn(client: TestClient, session_id: int) -> None:
    """Drive a single RAGJob turn, which is what actually indexes documents."""
    session_factory = client.app.container["session_factory"]
    with session_factory() as db:
        process = GenerativeProcess(session_id=session_id, status=RunStatus.NOT_STARTED)
        db.add(process)
        db.commit()
        db.refresh(process)
        process_id = process.id
        db.add(
            ProcessData(
                process_id=process_id,
                is_input=True,
                data="Tell me about DashAI",
                data_type="str",
            )
        )
        db.commit()
    RAGJob(generative_process_id=process_id).run()


# ===================================================================
# Resolved configuration
# ===================================================================


def test_configuration_never_exposes_class_names(
    client: TestClient, written_documents: list[str]
):
    session_id, _ = _create_minimal_session(
        client, "config_no_class_names", written_documents
    )

    response = client.get(f"/api/v1/rag/sessions/{session_id}/configuration")
    assert response.status_code == 200, response.text
    data = response.json()

    for key in ("chunking_model", "retriever_model", "prompt"):
        section = data[key]
        assert section["registered"] is True
        assert section["display_name"] != section["component"], (
            f"{key} still shows the raw class name {section['component']!r}"
        )
        assert section["section_name"]


def test_configuration_labels_every_parameter(
    client: TestClient, written_documents: list[str]
):
    session_id, _ = _create_minimal_session(client, "config_labels", written_documents)
    data = client.get(f"/api/v1/rag/sessions/{session_id}/configuration").json()

    chunking_params = {p["name"]: p for p in data["chunking_model"]["params"]}
    assert chunking_params["chunk_size"]["label"] == "Chunk size"
    assert chunking_params["chunk_size"]["value"] == 500
    assert chunking_params["chunk_overlap"]["label"] == "Chunk overlap"


def test_configuration_names_the_matching_presets(
    client: TestClient, written_documents: list[str]
):
    session_id, _ = _create_minimal_session(client, "config_presets", written_documents)
    data = client.get(f"/api/v1/rag/sessions/{session_id}/configuration").json()

    assert data["chunking_model"]["preset_key"] == "paragraph"
    assert data["chunking_model"]["preset_display_name"] == "Paragraph length"
    assert data["retriever_model"]["preset_key"] == "keyword"
    assert data["retriever_model"]["preset_display_name"] == "Keyword"


def test_configuration_is_localized(client: TestClient, written_documents: list):
    session_id, _ = _create_minimal_session(
        client, "config_localized", written_documents
    )
    data = client.get(
        f"/api/v1/rag/sessions/{session_id}/configuration",
        headers={"Accept-Language": "es"},
    ).json()

    assert data["chunking_model"]["section_name"] == "Fragmentación"
    assert data["chunking_model"]["preset_display_name"] == "Largo de un párrafo"
    label = data["chunking_model"]["params"][0]["label"]
    assert isinstance(label, str), "labels must arrive as plain strings"


def test_configuration_reports_the_context_budget(
    client: TestClient, written_documents: list[str]
):
    session_id, _ = _create_minimal_session(client, "config_budget", written_documents)
    budget = client.get(f"/api/v1/rag/sessions/{session_id}/configuration").json()[
        "context_budget"
    ]

    # 500-character chunks ≈ 125 tokens each, times the default top_k of 10.
    assert budget["used_by_chunks"] == 125 * 10
    assert budget["available"] > 0
    assert budget["is_valid"] is True
    assert (
        budget["available"]
        == budget["context_window"]
        - budget["used_by_chunks"]
        - budget["used_by_prompt"]
        - budget["max_tokens"]
    )


def test_default_session_context_budget_is_usable(
    client: TestClient, written_documents: list[str]
):
    """A session created from the defaults must actually fit in its context.

    The generation model keeps its own schema placeholders in RAG, so those
    must leave room for the default chunks and prompt; otherwise a brand-new
    session opens with a red "insufficient context" warning.
    """
    session_id, _ = _create_minimal_session(
        client, "config_default_budget", written_documents
    )
    budget = client.get(f"/api/v1/rag/sessions/{session_id}/configuration").json()[
        "context_budget"
    ]

    assert budget["is_valid"] is True, (
        f"the default configuration does not fit its context window: {budget}"
    )
    assert budget["available"] > 0


def test_explicit_context_window_is_kept(
    client: TestClient, written_documents: list[str]
):
    """A context window the caller sets is never overridden."""
    base = _base_generation_model()
    base["params"] = {"context_window": 4096}
    response = client.post(
        "/api/v1/generative-session/",
        json={
            **RAG_WORKFLOW_PAYLOAD,
            "name": "config_explicit_window",
            "parameters": {
                "generation_model": base,
            },
        },
    )
    assert response.status_code == 201, response.text
    stored = response.json()["parameters"]["generation_model"]["params"]
    assert stored["context_window"] == 4096


def test_configuration_survives_an_unregistered_component(
    client: TestClient, written_documents: list[str]
):
    """An uninstalled plugin must degrade to a raw name, not break the page."""
    session_id, _ = _create_minimal_session(client, "config_unknown", written_documents)
    response = client.put(
        f"/api/v1/generative-session/{session_id}/parameters",
        json={
            "chunking_model": {
                "component": "CharacterChunkModel",
                "params": {"chunk_size": 321, "chunk_overlap": 32},
            }
        },
    )
    assert response.status_code == 200, response.text

    session_factory = client.app.container["session_factory"]
    from DashAI.back.dependencies.database.models import GenerativeSession

    with session_factory() as db:
        session = db.get(GenerativeSession, session_id)
        parameters = dict(session.parameters)
        parameters["chunking_model"] = {"component": "GoneAwayChunker", "params": {}}
        session.parameters = parameters
        db.commit()

    data = client.get(f"/api/v1/rag/sessions/{session_id}/configuration").json()
    assert data["chunking_model"]["registered"] is False
    assert data["chunking_model"]["display_name"] == "GoneAwayChunker"


def test_configuration_404s_for_an_unknown_session(client: TestClient):
    assert client.get("/api/v1/rag/sessions/999999/configuration").status_code == 404


def test_configuration_422s_for_malformed_stored_data(
    client: TestClient, written_documents: list[str]
):
    """Malformed stored data is an invalid session, not a missing one."""
    session_id, _ = _create_minimal_session(
        client, "config_malformed", written_documents
    )

    session_factory = client.app.container["session_factory"]
    from DashAI.back.dependencies.database.models import GenerativeSession

    with session_factory() as db:
        session = db.get(GenerativeSession, session_id)
        parameters = dict(session.parameters)
        parameters["retriever_model"] = {
            "component": "BM25Retriever",
            "params": "not a dict",
        }
        session.parameters = parameters
        db.commit()

    response = client.get(f"/api/v1/rag/sessions/{session_id}/configuration")
    assert response.status_code == 422, response.text


# ===================================================================
# Resolved query transformation section
# ===================================================================


def _rewriter_ref() -> dict:
    """Return a valid enabled query-transformation reference for the stub LLM."""
    return {
        "component": "LLMQueryRewriter",
        "params": {
            "prompt": {
                "component": "DefaultQueryRewritingPrompt",
                "params": {"language": "en"},
            },
            "llm_model": {"component": "StubConfigLLM", "params": {}},
        },
    }


def _enable_transformation(client: TestClient, session_id: int) -> None:
    """Enable the transformation stage on a session through the API."""
    response = client.put(
        f"/api/v1/generative-session/{session_id}/parameters",
        json={"query_transformation": _rewriter_ref()},
    )
    assert response.status_code == 200, response.text


def test_transformation_section_is_disabled_without_the_key(
    client: TestClient, written_documents: list[str]
):
    session_id, _ = _create_minimal_session(
        client, "config_transformation_disabled", written_documents
    )

    section = client.get(f"/api/v1/rag/sessions/{session_id}/configuration").json()[
        "query_transformation"
    ]

    assert section["section_name"] == "Query Transformation"
    assert section["enabled"] is False
    assert section["component"] is None
    assert section["display_name"] is None
    assert section["description"] is None
    assert section["registered"] is False
    assert section["params"] == []


def test_transformation_section_name_is_localized(
    client: TestClient, written_documents: list[str]
):
    session_id, _ = _create_minimal_session(
        client, "config_transformation_localized", written_documents
    )

    data = client.get(
        f"/api/v1/rag/sessions/{session_id}/configuration",
        headers={"Accept-Language": "es"},
    ).json()

    assert data["query_transformation"]["section_name"] == "Transformación de consultas"
    assert data["chunking_model"]["section_name"] == "Fragmentación"


def test_configuration_describes_an_enabled_transformation(
    client: TestClient, written_documents: list[str]
):
    session_id, _ = _create_minimal_session(
        client, "config_transformation_enabled", written_documents
    )
    _enable_transformation(client, session_id)

    section = client.get(f"/api/v1/rag/sessions/{session_id}/configuration").json()[
        "query_transformation"
    ]

    assert section["enabled"] is True
    assert section["component"] == "LLMQueryRewriter"
    assert section["registered"] is True
    assert section["display_name"]
    assert section["display_name"] != section["component"]

    params = {param["name"]: param for param in section["params"]}
    assert params["history_window"]["is_component"] is False
    assert params["prompt"]["is_component"] is True
    assert params["llm_model"]["is_component"] is True


def test_configuration_survives_an_unregistered_transformer(
    client: TestClient, written_documents: list[str]
):
    """A stale transformer reference must degrade, not break the page."""
    session_id, _ = _create_minimal_session(
        client, "config_transformation_unknown", written_documents
    )
    _enable_transformation(client, session_id)

    session_factory = client.app.container["session_factory"]
    from DashAI.back.dependencies.database.models import GenerativeSession

    with session_factory() as db:
        session = db.get(GenerativeSession, session_id)
        parameters = dict(session.parameters)
        parameters["query_transformation"] = {
            "component": "GoneAwayTransformer",
            "params": {"history_window": 2},
        }
        session.parameters = parameters
        db.commit()

    section = client.get(f"/api/v1/rag/sessions/{session_id}/configuration").json()[
        "query_transformation"
    ]

    assert section["enabled"] is True
    assert section["registered"] is False
    assert section["component"] == "GoneAwayTransformer"


# ===================================================================
# Index status
# ===================================================================


def test_index_status_starts_not_indexed(client: TestClient, written_documents: list):
    session_id, indexed_document = _create_minimal_session(
        client, "index_fresh", written_documents
    )

    data = client.get(f"/api/v1/rag/sessions/{session_id}/index-status").json()
    assert data["status"] == "not_indexed"
    assert data["reindexing"] is False
    assert data["total_chunks"] == 0
    assert data["retriever_ready"] is False
    assert [d["document_id"] for d in data["documents"]] == [indexed_document]
    assert data["documents"][0]["indexed"] is False
    assert data["documents"][0]["file_name"]
    assert isinstance(data["message"], str)
    assert data["message"]


def test_index_status_becomes_indexed_then_stale(
    client: TestClient, written_documents: list[str]
):
    session_id, _ = _create_minimal_session(
        client, "index_lifecycle", written_documents
    )

    _run_one_chat_turn(client, session_id)

    data = client.get(f"/api/v1/rag/sessions/{session_id}/index-status").json()
    assert data["status"] == "indexed", data
    assert data["reindexing"] is False
    assert data["total_chunks"] > 0
    assert data["retriever_ready"] is True
    assert data["documents"][0]["chunks"] == data["total_chunks"]

    # Changing the chunking strategy invalidates the index for the new config,
    # but the session has been indexed before — that is the "stale" case.
    response = client.put(
        f"/api/v1/generative-session/{session_id}/parameters",
        json={
            "chunking_model": {
                "component": "CharacterChunkModel",
                "params": {"chunk_size": 250, "chunk_overlap": 25},
            }
        },
    )
    assert response.status_code == 200, response.text

    data = client.get(
        f"/api/v1/rag/sessions/{session_id}/index-status",
        headers={"Accept-Language": "es"},
    ).json()
    assert data["status"] == "stale", data
    assert data["total_chunks"] == 0
    assert "reindexar" in data["message"]


def test_index_status_404s_for_an_unknown_session(client: TestClient):
    assert client.get("/api/v1/rag/sessions/999999/index-status").status_code == 404


def test_budget_of_a_model_without_a_context_window_is_not_an_error():
    """A model that declares no window cannot be measured, so it is not flagged."""
    service = SessionConfigurationService(None, {})

    budget = service._context_budget(
        {"component": "CharacterChunkModel", "params": {"chunk_size": 400}},
        {"component": "BM25Retriever", "params": {"top_k": 5}},
        {"component": "DefaultRAGGenerationPrompt", "params": {"template": ""}},
        {"component": "UnregisteredLLM", "params": {}},
        None,
    )

    assert budget["context_window"] == 0
    assert budget["is_valid"] is True


def test_changing_only_top_k_does_not_reindex(
    client: TestClient, written_documents: list[str]
):
    """``top_k`` acts at query time, so moving it must leave the index alone."""
    session_id, _ = _create_minimal_session(client, "index_top_k", written_documents)
    _run_one_chat_turn(client, session_id)
    status_url = f"/api/v1/rag/sessions/{session_id}/index-status"
    before = client.get(status_url).json()
    assert before["status"] == "indexed", before

    keyword = next(
        preset
        for preset in client.get("/api/v1/rag/retriever-presets?top_k=3").json()
        if preset["key"] == "keyword"
    )
    response = client.put(
        f"/api/v1/generative-session/{session_id}/parameters",
        json={
            "retriever_model": {
                "component": keyword["component"],
                "params": keyword["params"],
            }
        },
    )
    assert response.status_code == 200, response.text

    after = client.get(status_url).json()
    assert after["status"] == "indexed", after
    assert after["retriever_ready"] is True
    assert after["chunk_set_id"] == before["chunk_set_id"]
    assert after["total_chunks"] == before["total_chunks"]

    # The save is followed by a start-indexing call from the frontend; it must
    # find nothing to do, rather than enqueue a job.
    started = client.post(f"/api/v1/rag/sessions/{session_id}/index").json()
    assert started["status"] == "indexed", started
    assert started["job"] is None, started
