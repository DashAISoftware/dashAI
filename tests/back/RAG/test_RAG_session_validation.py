"""Exhaustive integration tests for RAG session creation and parameter update.

Tests cover:
  - POST /api/v1/generative-session/  — RAG session creation with validation
  - PUT  /api/v1/generative-session/{id}/parameters — partial parameter updates
  - POST /api/v1/prompt/            — prompt template validation

Architecture notes
------------------
The RAGPipelineSchema (used for both POST and PUT validation) only validates
the *structure* of component fields: every ``component_field(parent=...)``
requires a dict with ``{"component": str, "params": dict}``.  It does NOT
resolve component names against the registry — unknown names are stored as-is
and validated at pipeline runtime.

Document existence is only enforced during POST (via
``DocumentService.validate_exist``), NOT during PUT.
"""

import pytest
from fastapi.testclient import TestClient

from DashAI.back.core.schema_fields.base_schema import BaseSchema
from DashAI.back.models.RAG.chunking_models.character_chunk_model import (
    CharacterChunkModel,
)
from DashAI.back.models.RAG.retrievers.base_retriever import BaseRetriever
from DashAI.back.services.RAG.query_transformation_validation import (
    QueryTransformationValidationService,
)
from DashAI.back.services.RAG.session_validation_service import (
    SessionValidationService,
)
from tests.back.RAG.conftest import (
    BOW_PARAMS,
    RAG_WORKFLOW_PAYLOAD,
    TFIDF_PARAMS,
    _create_test_document,
    assert_rag_identity,
)
from tests.back.RAG.vector_database_refs import vector_database_ref

# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def test_doc_id(client: TestClient) -> int:
    """A document in its own session, for tests that need one to exist."""
    return _create_test_document(client, suffix="_session_validation")


def _base_session_params() -> dict:
    """Return the minimal valid RAG session payload (BM25 + Llama + DefaultPrompt)."""
    return {
        **RAG_WORKFLOW_PAYLOAD,
        "parameters": {
            "chunking_model": {
                "component": "CharacterChunkModel",
                "params": {"chunk_size": 400, "chunk_overlap": 40},
            },
            "retriever_model": {
                "component": "BM25Retriever",
                "params": {
                    "vectorizer": {
                        "component": "BagOfWordsConverter",
                        "params": dict(BOW_PARAMS),
                    },
                    "k1": 1.5,
                    "b": 0.75,
                    "delta": 0.0,
                    "similarity_function": {
                        "component": "CosineSimilarity",
                        "params": {},
                    },
                    "top_k": 5,
                },
            },
            "generation_model": {
                "component": "Llama32_1BInstruct",
                "params": {
                    "max_tokens": 100,
                    "temperature": 0.7,
                    "frequency_penalty": 0.1,
                    "context_window": 512,
                    "device": "CPU",
                },
            },
            "prompt": {
                "component": "DefaultRAGGenerationPrompt",
                "params": {"language": "en"},
            },
        },
        "name": "Session Validation Test",
        "description": None,
    }


# ===================================================================
# POST  /api/v1/generative-session/
# ===================================================================


class TestCreateRAGSession:
    """RAG session creation — structural and business-rule validation."""

    # ------------------------------------------------------------------
    # Valid creation
    # ------------------------------------------------------------------

    def test_create_valid_rag_session(self, client: TestClient):
        """Creates a session with ALL valid RAG parameters, asserts 201 and
        the full response shape."""
        params = _base_session_params()
        params["name"] = "test_create_valid_rag_session"

        response = client.post("/api/v1/generative-session/", json=params)
        assert response.status_code == 201, (
            f"Expected 201, got {response.status_code}: {response.text}"
        )

        data = response.json()
        # --- top-level fields ---
        assert data["id"] is not None
        assert isinstance(data["id"], int)
        assert data["id"] > 0
        assert_rag_identity(data, data["parameters"]["generation_model"]["component"])
        assert data["name"] == "test_create_valid_rag_session"
        assert data["description"] is None
        assert "created" in data
        assert "last_modified" in data
        assert data["created"] == data["last_modified"]  # initial creation
        assert "display_name" in data  # resolved from component_registry

        # --- parameters ---
        params_data = data["parameters"]
        assert params_data["documents"] == []  # a session starts empty
        assert params_data["prompt"]["component"] == "DefaultRAGGenerationPrompt"
        assert params_data["chunking_model"]["component"] == "CharacterChunkModel"
        assert params_data["retriever_model"]["component"] == "BM25Retriever"
        assert params_data["generation_model"]["component"] == "Llama32_1BInstruct"

    def test_create_rag_session_with_custom_description(self, client: TestClient):
        """Session creation with a non-None description is stored correctly."""
        params = _base_session_params()
        params["name"] = "test_create_with_description"
        params["description"] = "A test session for RAG validation"

        response = client.post("/api/v1/generative-session/", json=params)
        assert response.status_code == 201, response.text
        assert response.json()["description"] == "A test session for RAG validation"

    @pytest.mark.parametrize("missing_key", ["workflow_name", "name", "parameters"])
    def test_create_rag_session_missing_top_level_field(
        self, client: TestClient, missing_key: str
    ):
        """Omitting a top-level required field returns 422 Unprocessable Entity."""
        params = _base_session_params()
        params["name"] = f"test_missing_{missing_key}"
        del params[missing_key]

        response = client.post("/api/v1/generative-session/", json=params)
        assert response.status_code == 422, (
            f"Missing '{missing_key}' should yield 422, "
            f"got {response.status_code}: {response.text}"
        )

    # ------------------------------------------------------------------
    # Missing parameter keys: required ones fail, defaulted ones are filled
    # ------------------------------------------------------------------

    @pytest.mark.parametrize(
        "missing_param_key",
        ["generation_model"],
    )
    def test_create_rag_session_missing_required_parameter(
        self, client: TestClient, missing_param_key: str
    ):
        """Omitting a key with no sensible default returns 400."""
        params = _base_session_params()
        params["name"] = f"test_missing_param_{missing_param_key}"
        del params["parameters"][missing_param_key]

        response = client.post("/api/v1/generative-session/", json=params)
        assert response.status_code == 400, (
            f"Missing parameter '{missing_param_key}' should yield 400, "
            f"got {response.status_code}: {response.text}"
        )
        # The error detail should mention the missing field
        assert missing_param_key in response.text.lower()

    @pytest.mark.parametrize(
        "missing_param_key",
        ["prompt", "chunking_model", "retriever_model"],
    )
    def test_create_rag_session_defaults_missing_parameter(
        self, client: TestClient, missing_param_key: str
    ):
        """Omitting a defaulted key succeeds and stores the backend default."""
        params = _base_session_params()
        params["name"] = f"test_defaulted_param_{missing_param_key}"
        del params["parameters"][missing_param_key]

        response = client.post("/api/v1/generative-session/", json=params)
        assert response.status_code == 201, (
            f"Missing parameter '{missing_param_key}' should be defaulted, "
            f"got {response.status_code}: {response.text}"
        )
        stored = response.json()["parameters"][missing_param_key]
        assert stored["component"], f"{missing_param_key} was not resolved"
        assert isinstance(stored["params"], dict)

    def test_create_rag_session_with_only_a_model(self, client: TestClient):
        """A name and a generation model are enough to create a session."""
        base = _base_session_params()
        params = {
            **RAG_WORKFLOW_PAYLOAD,
            "name": "test_minimal_creation",
            "parameters": {
                "generation_model": base["parameters"]["generation_model"],
            },
        }

        response = client.post("/api/v1/generative-session/", json=params)
        assert response.status_code == 201, response.text

        stored = response.json()["parameters"]
        for key in ("prompt", "chunking_model", "retriever_model"):
            assert stored[key]["component"], f"{key} was not defaulted"

    # ------------------------------------------------------------------
    # Component-structure validation
    # ------------------------------------------------------------------

    @pytest.mark.parametrize(
        ("component_key", "bad_value"),
        [
            ("prompt", {"component": "CustomRAGGenerationPrompt"}),  # missing 'params'
            ("prompt", {"params": {"language": "en"}}),  # missing 'component'
            ("prompt", "not_a_dict"),  # wrong type
            (
                "chunking_model",
                {"component": "CharacterChunkModel"},
            ),  # missing 'params'
            ("chunking_model", 42),  # wrong type
        ],
    )
    def test_create_rag_session_bad_component_structure(
        self, client: TestClient, component_key: str, bad_value
    ):
        """Malformed component dict (missing keys / wrong type) returns 400."""
        params = _base_session_params()
        params["name"] = f"test_bad_struct_{component_key}"
        params["parameters"][component_key] = bad_value

        response = client.post("/api/v1/generative-session/", json=params)
        assert response.status_code == 400, (
            f"Bad '{component_key}' structure should yield 400, "
            f"got {response.status_code}: {response.text}"
        )

    # ------------------------------------------------------------------
    # Invalid component names  (now rejected with 400)
    # ------------------------------------------------------------------

    @pytest.mark.parametrize(
        ("component_key", "invalid_name"),
        [
            ("prompt", "NonExistentPrompt"),
            ("chunking_model", "NonExistentChunker"),
            ("retriever_model", "NonExistentRetriever"),
            ("generation_model", "NonExistentLLM"),
        ],
    )
    def test_create_rag_session_invalid_component_name(
        self,
        client: TestClient,
        component_key: str,
        invalid_name: str,
    ):
        """Non-existent component names now return 400 (validated against registry)."""
        params = _base_session_params()
        params["name"] = f"test_bad_comp_{component_key}"

        # Replace the target component with an invalid one
        params["parameters"][component_key] = {
            "component": invalid_name,
            "params": _dummy_params_for(component_key),
        }

        response = client.post("/api/v1/generative-session/", json=params)
        assert response.status_code == 400, (
            f"Invalid component name '{invalid_name}' for '{component_key}' "
            f"should return 400, "
            f"got {response.status_code}: {response.text}"
        )
        assert "not registered" in response.text.lower()

    # ------------------------------------------------------------------
    # Invalid model / task name  (caught by registry lookup → 400)
    # ------------------------------------------------------------------

    def test_create_rag_session_invalid_model_name(self, client: TestClient):
        """A non-registered model_name returns 400."""
        params = _base_session_params()
        params["name"] = "test_invalid_model_name"
        params["model_name"] = "TotallyNotRealModel"

        response = client.post("/api/v1/generative-session/", json=params)
        assert response.status_code == 400, (
            f"Expected 400 for unknown model, got {response.status_code}:"
            f" {response.text}"
        )

    def test_create_rag_session_invalid_task_name(self, client: TestClient):
        """A non-registered task_name returns 400."""
        params = _base_session_params()
        params["name"] = "test_invalid_task_name"
        params["task_name"] = "NonExistentTask"

        response = client.post("/api/v1/generative-session/", json=params)
        assert response.status_code == 400, (
            f"Expected 400 for unknown task, got {response.status_code}:"
            f" {response.text}"
        )

    def test_create_rag_session_model_not_generative(self, client: TestClient):
        """A model that is not a subclass of BaseGenerativeModel returns 400.

        ``DummyClassifier`` is registered but is NOT a generative model.
        """
        params = _base_session_params()
        params["name"] = "test_model_not_generative"
        params["model_name"] = "DummyClassifier"  # exists but is not generative

        response = client.post("/api/v1/generative-session/", json=params)
        assert response.status_code == 400, (
            f"Expected 400 for non-generative model, "
            f"got {response.status_code}: {response.text}"
        )

    # ------------------------------------------------------------------
    # Document validation
    # ------------------------------------------------------------------

    def test_create_rag_session_rejects_documents(self, client: TestClient):
        """Sending a document list at creation is refused, not silently dropped.

        There is no session to attach documents to until it exists, so they are
        uploaded into the session afterwards.
        """
        params = _base_session_params()
        params["name"] = "test_create_rejects_documents"
        params["parameters"]["documents"] = [1]

        resp = client.post("/api/v1/generative-session/", json=params)
        assert resp.status_code == 400, resp.text
        assert "documents" in resp.text.lower()

    def test_create_rag_session_accepts_empty_documents(self, client: TestClient):
        """An explicit empty list is the state every session starts in."""
        params = _base_session_params()
        params["name"] = "test_create_empty_documents"
        params["parameters"]["documents"] = []

        resp = client.post("/api/v1/generative-session/", json=params)
        assert resp.status_code == 201, resp.text
        assert resp.json()["parameters"]["documents"] == []

    def test_create_rag_session_omitting_documents(self, client: TestClient):
        """Omitting the key stores an empty list rather than failing."""
        params = _base_session_params()
        params["name"] = "test_create_omits_documents"
        params["parameters"].pop("documents", None)

        resp = client.post("/api/v1/generative-session/", json=params)
        assert resp.status_code == 201, resp.text
        assert resp.json()["parameters"]["documents"] == []

    # ------------------------------------------------------------------
    # Miscellaneous edge-cases
    # ------------------------------------------------------------------

    def test_create_rag_session_duplicate_name(self, client: TestClient):
        """Second creation with the same name returns 409 Conflict."""
        params = _base_session_params()
        params["name"] = "test_duplicate_name"

        resp1 = client.post("/api/v1/generative-session/", json=params)
        assert resp1.status_code == 201, f"First creation failed: {resp1.text}"

        resp2 = client.post("/api/v1/generative-session/", json=params)
        assert resp2.status_code == 409, (
            f"Expected 409 for duplicate name, got {resp2.status_code}: {resp2.text}"
        )

    def test_create_rag_session_empty_name(self, client: TestClient):
        """An empty or whitespace-only name may be treated differently by the
        schema — at minimum it should not crash."""
        params = _base_session_params()
        params["name"] = ""

        response = client.post("/api/v1/generative-session/", json=params)
        # The GenerativeSessionParams schema requires name: str, so "" passes
        # Pydantic validation. The DB may or may not accept it.
        # Accept either 201 or 400/422 depending on backend validation.
        assert response.status_code in (201, 400, 422), (
            f"Unexpected status for empty name: {response.status_code}: {response.text}"
        )

    def test_create_rag_session_unknown_parameter_key(self, client: TestClient):
        """An unknown key inside ``parameters`` is rejected.

        The session configuration is a closed contract: a key no component
        reads would be stored verbatim and silently ignored by the pipeline, so
        the request fails instead of pretending the value was applied.
        """
        params = _base_session_params()
        params["name"] = "test_unknown_param_key"
        params["parameters"]["unexpected_extra_key"] = "should_be_ignored"

        response = client.post("/api/v1/generative-session/", json=params)
        assert response.status_code == 400, (
            f"Unknown parameter key should be rejected, "
            f"got {response.status_code}: {response.text}"
        )
        assert "unexpected_extra_key" in response.json()["detail"]


# ===================================================================
# PUT endpoint: /api/v1/generative-session/{session_id}/parameters
# ===================================================================


class TestUpdateRAGSessionParams:
    """Parameter updates — partial merge, structural validation, edge-cases."""

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _create_session(client: TestClient, name: str) -> dict:
        """Create a minimal valid session and return its JSON response."""
        params = _base_session_params()
        params["name"] = name
        resp = client.post("/api/v1/generative-session/", json=params)
        assert resp.status_code == 201, f"Session prereq failed: {resp.text}"
        return resp.json()

    # ------------------------------------------------------------------
    # Successful updates
    # ------------------------------------------------------------------

    def test_update_rag_session_partial(self, client: TestClient):
        """Sends only ``generation_model`` change → 200 with merged params.

        Unchanged keys (prompt, chunking_model, …) must be preserved.
        """
        session = self._create_session(client, "test_partial_update")
        session_id = session["id"]

        new_gen = {
            "component": "Llama32_1BInstruct",
            "params": {
                "max_tokens": 200,
                "temperature": 0.9,
                "frequency_penalty": 0.2,
                "context_window": 1024,
                "device": "CPU",
            },
        }
        resp = client.put(
            f"/api/v1/generative-session/{session_id}/parameters",
            json={"generation_model": new_gen},
        )
        assert resp.status_code == 200, (
            f"Partial update failed: {resp.status_code}: {resp.text}"
        )

        data = resp.json()
        assert data["id"] == session_id
        gen = data["parameters"]["generation_model"]
        assert gen["component"] == "Llama32_1BInstruct"
        assert gen["params"]["temperature"] == 0.9
        assert gen["params"]["max_tokens"] == 200

        # Other keys must remain unchanged
        assert data["parameters"]["prompt"]["component"] == "DefaultRAGGenerationPrompt"
        assert (
            data["parameters"]["chunking_model"]["component"] == "CharacterChunkModel"
        )

    def test_update_rag_session_full_replacement(self, client: TestClient):
        """Replaces every RAG parameter at once → 200 with all new values."""
        session = self._create_session(client, "test_full_replacement")
        session_id = session["id"]

        replacement = {
            "chunking_model": {
                "component": "RecursiveCharacterChunkModel",
                "params": {
                    "chunk_size": 500,
                    "chunk_overlap": 50,
                    "separators": ["\n\n", "\n", ".", " ", ""],
                },
            },
            "retriever_model": {
                "component": "TFIDFRetriever",
                "params": {
                    "vectorizer": {
                        "component": "TFIDFConverter",
                        "params": dict(TFIDF_PARAMS),
                    },
                    "similarity_function": {
                        "component": "CosineSimilarity",
                        "params": {},
                    },
                    "top_k": 10,
                },
            },
            "generation_model": {
                "component": "Llama32_1BInstruct",
                "params": {
                    "max_tokens": 50,
                    "temperature": 0.5,
                    "frequency_penalty": 0.0,
                    "context_window": 512,
                    "device": "CPU",
                },
            },
            "prompt": {
                "component": "DefaultQARAGGenerationPrompt",
                "params": {"language": "en"},
            },
        }
        resp = client.put(
            f"/api/v1/generative-session/{session_id}/parameters",
            json=replacement,
        )
        assert resp.status_code == 200, (
            f"Full replacement failed: {resp.status_code}: {resp.text}"
        )
        p = resp.json()["parameters"]
        assert p["prompt"]["component"] == "DefaultQARAGGenerationPrompt"
        assert p["chunking_model"]["component"] == "RecursiveCharacterChunkModel"
        assert p["retriever_model"]["component"] == "TFIDFRetriever"
        assert p["retriever_model"]["params"]["top_k"] == 10
        assert p["generation_model"]["component"] == "Llama32_1BInstruct"

    def test_update_rag_session_prompt_only(self, client: TestClient):
        """Updates only the prompt component → 200, prompt changed, others preserved."""
        session = self._create_session(client, "test_update_prompt_only")
        session_id = session["id"]

        new_prompt = {
            "component": "CustomRAGGenerationPrompt",
            "params": {"template": "Custom: {input}\nContext: {chunks}\nAnswer:"},
        }
        resp = client.put(
            f"/api/v1/generative-session/{session_id}/parameters",
            json={"prompt": new_prompt},
        )
        assert resp.status_code == 200, resp.text
        prompt = resp.json()["parameters"]["prompt"]
        assert prompt["component"] == "CustomRAGGenerationPrompt"
        assert "{input}" in prompt["params"]["template"]
        assert "{chunks}" in prompt["params"]["template"]

    # ------------------------------------------------------------------
    # Empty / no-op updates
    # ------------------------------------------------------------------

    def test_update_rag_session_empty_body(self, client: TestClient):
        """Empty dict ``{}`` → 200 no-op (merged params are identical to old)."""
        session = self._create_session(client, "test_update_empty_body")
        session_id = session["id"]

        resp = client.put(
            f"/api/v1/generative-session/{session_id}/parameters",
            json={},
        )
        assert resp.status_code == 200, (
            f"Empty body should succeed, got {resp.status_code}: {resp.text}"
        )
        # All original parameters should be preserved
        assert resp.json()["parameters"]["prompt"]["component"] == (
            "DefaultRAGGenerationPrompt"
        )

    # ------------------------------------------------------------------
    # Invalid component names  (now rejected with 400)
    # ------------------------------------------------------------------

    @pytest.mark.parametrize(
        ("component_key", "invalid_name"),
        [
            ("prompt", "NonExistentPrompt"),
            ("chunking_model", "NonExistentChunker"),
            ("retriever_model", "NonExistentRetriever"),
            ("generation_model", "NonExistentLLM"),
        ],
    )
    def test_update_rag_session_invalid_component(
        self,
        client: TestClient,
        component_key: str,
        invalid_name: str,
    ):
        """Invalid component name in PUT now returns 400 (validated against
        registry)."""
        session = self._create_session(client, f"test_update_invalid_{component_key}")
        session_id = session["id"]

        resp = client.put(
            f"/api/v1/generative-session/{session_id}/parameters",
            json={
                component_key: {
                    "component": invalid_name,
                    "params": _dummy_params_for(component_key),
                }
            },
        )
        assert resp.status_code == 400, (
            f"Invalid component '{invalid_name}' should return 400, "
            f"got {resp.status_code}: {resp.text}"
        )

    # ------------------------------------------------------------------
    # Bad component structure
    # ------------------------------------------------------------------

    @pytest.mark.parametrize(
        ("component_key", "bad_value", "idx"),
        [
            (
                "prompt",
                {"component": "CustomRAGGenerationPrompt"},
                0,
            ),  # missing 'params'
            ("prompt", {"params": {"language": "en"}}, 1),  # missing 'component'
            ("prompt", "bad_string", 2),  # wrong type
            (
                "chunking_model",
                {"component": "CharacterChunkModel"},
                0,
            ),  # missing 'params'
            ("chunking_model", [], 1),  # wrong type
            ("generation_model", None, 0),  # null
        ],
    )
    def test_update_rag_session_bad_component_structure(
        self,
        client: TestClient,
        component_key: str,
        bad_value,
        idx: int,
    ):
        """Malformed component values → 400."""
        session = self._create_session(
            client, f"test_update_bad_struct_{component_key}_{idx}"
        )
        session_id = session["id"]

        resp = client.put(
            f"/api/v1/generative-session/{session_id}/parameters",
            json={component_key: bad_value},
        )
        assert resp.status_code == 400, (
            f"Bad '{component_key}' structure should yield 400, "
            f"got {resp.status_code}: {resp.text}"
        )

    # ------------------------------------------------------------------
    # Document-related edge-cases
    # ------------------------------------------------------------------

    def test_update_rag_session_rejects_documents(
        self, client: TestClient, test_doc_id: int
    ):
        """``documents`` cannot be set through session parameters.

        The foreign key on ``document`` decides which documents a session owns;
        accepting the list here would let the two disagree.
        """
        session = self._create_session(client, "test_update_rejects_documents")
        session_id = session["id"]

        for payload in ({"documents": [test_doc_id]}, {"documents": []}):
            resp = client.put(
                f"/api/v1/generative-session/{session_id}/parameters",
                json=payload,
            )
            assert resp.status_code == 400, (
                f"{payload} should be refused, got {resp.status_code}: {resp.text}"
            )
            assert "documents" in resp.text.lower()

    # ------------------------------------------------------------------
    # prompt_id edge cases
    # ------------------------------------------------------------------

    def test_update_rag_session_invalid_prompt_id(self, client: TestClient):
        """``prompt_id: 999`` (non-existent) now returns 400."""
        session = self._create_session(client, "test_update_bad_prompt_id")
        session_id = session["id"]

        resp = client.put(
            f"/api/v1/generative-session/{session_id}/parameters",
            json={"prompt_id": 999},
        )
        assert resp.status_code == 400, (
            f"Invalid prompt_id should return 400, got {resp.status_code}: {resp.text}"
        )

    def test_update_rag_session_valid_prompt_id(self, client: TestClient):
        """``prompt_id`` pointing to an existing prompt → prompt config resolved.

        The ``PromptService.resolve_prompt_id_to_component`` replaces the
        numeric ID with a ``{component, params}`` dict.
        """
        # Create a custom prompt via the prompt API
        create_payload = {
            "class_name": "CustomRAGGenerationPrompt",
            "name": "For prompt_id test",
            "parameters": {"template": "Context: {chunks}\nUser: {input}\nAnswer:"},
        }
        prompt_resp = client.post("/api/v1/prompt/", json=create_payload)
        assert prompt_resp.status_code == 201, (
            f"Prompt prereq failed: {prompt_resp.text}"
        )
        prompt_id = prompt_resp.json()["id"]

        session = self._create_session(client, "test_update_valid_prompt_id")
        session_id = session["id"]

        resp = client.put(
            f"/api/v1/generative-session/{session_id}/parameters",
            json={"prompt_id": prompt_id},
        )
        assert resp.status_code == 200, (
            f"Valid prompt_id should resolve, got {resp.status_code}: {resp.text}"
        )
        prompt = resp.json()["parameters"]["prompt"]
        assert "component" in prompt
        assert prompt["component"] == "CustomRAGGenerationPrompt"

    # ------------------------------------------------------------------
    # Unknown keys
    # ------------------------------------------------------------------

    def test_update_rag_session_unknown_key(self, client: TestClient):
        """An unknown key in the PUT body is rejected.

        The configuration is a closed contract: the key would be persisted and
        never read by the pipeline, so the update would silently lose the
        setting the user thought they were saving.
        """
        session = self._create_session(client, "test_update_unknown_key")
        session_id = session["id"]

        resp = client.put(
            f"/api/v1/generative-session/{session_id}/parameters",
            json={"unknown_key": "some_value"},
        )
        assert resp.status_code == 400, (
            f"Unknown key should be rejected, got {resp.status_code}: {resp.text}"
        )
        assert "unknown_key" in resp.json()["detail"]

    # ------------------------------------------------------------------
    # Non-existent session
    # ------------------------------------------------------------------

    def test_update_rag_session_nonexistent_session(self, client: TestClient):
        """PUT on a session that does not exist → 404."""
        resp = client.put(
            "/api/v1/generative-session/99999/parameters",
            json={
                "generation_model": {
                    "component": "Llama32_1BInstruct",
                    "params": {},
                }
            },
        )
        assert resp.status_code == 404, (
            f"Expected 404, got {resp.status_code}: {resp.text}"
        )

    # ------------------------------------------------------------------
    # Missing required keys after merge
    # ------------------------------------------------------------------

    def test_update_rag_session_remove_required_key(self, client: TestClient):
        """Overwriting a required key with something that fails structure
        validation → 400."""
        session = self._create_session(client, "test_remove_required_key")
        session_id = session["id"]

        resp = client.put(
            f"/api/v1/generative-session/{session_id}/parameters",
            json={"prompt": {}},  # empty dict — no 'component' or 'params'
        )
        assert resp.status_code == 400, (
            f"Empty prompt dict should fail validation, "
            f"got {resp.status_code}: {resp.text}"
        )


# ===================================================================
# Prompt template validation  (POST /api/v1/prompt/)
# ===================================================================


class TestPromptValidation:
    """Prompt creation validates class-name existence AND template placeholders."""

    def test_prompt_validate_template_missing_placeholders(self, client: TestClient):
        """Template lacking required placeholders ``{input}`` and ``{chunks}``
        → 400."""
        payload = {
            "class_name": "CustomRAGGenerationPrompt",
            "name": "test_template_missing_placeholders",
            "parameters": {"template": "This template has absolutely no placeholders."},
        }
        resp = client.post("/api/v1/prompt/", json=payload)
        assert resp.status_code == 400, (
            f"Expected 400 for missing required placeholders, "
            f"got {resp.status_code}: {resp.text}"
        )
        assert "placeholder" in resp.text.lower() or "template" in resp.text.lower()

    @pytest.mark.parametrize(
        ("class_name", "params", "expected_status"),
        [
            # valid: all placeholders present
            (
                "CustomRAGGenerationPrompt",
                {"template": "Context: {chunks}\nQuestion: {input}"},
                201,
            ),
            # valid: custom prompt class with language and templates. Built-in
            # default classes are seeded from the registry and cannot be
            # created from the library.
            (
                "CustomRAGGenerationPrompt",
                {"language": "en", "templates": {"en": "Q: {input}\nC: {chunks}"}},
                201,
            ),
            # valid: a second custom prompt body with a different template
            (
                "CustomRAGGenerationPrompt",
                {"language": "en", "templates": {"en": "QA: {input}\nC: {chunks}"}},
                201,
            ),
            # invalid: registered class but missing required placeholders
            (
                "CustomRAGGenerationPrompt",
                {"template": "No placeholders here"},
                400,
            ),
            # invalid: CustomRAGGenerationPrompt with only {input} but missing {chunks}
            (
                "CustomRAGGenerationPrompt",
                {"template": "Only {input} present"},
                400,
            ),
            # invalid: CustomRAGGenerationPrompt with only {chunks} but missing {input}
            (
                "CustomRAGGenerationPrompt",
                {"template": "Only {chunks} present"},
                400,
            ),
        ],
    )
    def test_prompt_validate_template_parametrized(
        self,
        client: TestClient,
        class_name: str,
        params: dict,
        expected_status: int,
    ):
        """Parametrized happy / sad paths for prompt template validation."""
        payload = {
            "class_name": class_name,
            "name": f"test_prompt_{class_name}_{expected_status}",
            "parameters": params,
        }
        resp = client.post("/api/v1/prompt/", json=payload)
        assert resp.status_code == expected_status, (
            f"Expected {expected_status} for class_name={class_name} "
            f"params={params}, got {resp.status_code}: {resp.text}"
        )

    def test_prompt_validate_invalid_class_name(self, client: TestClient):
        """Non-existent class_name → 400."""
        payload = {
            "class_name": "NonExistentPromptClass",
            "name": "test_invalid_class_name",
            "parameters": {"template": "Context: {chunks}\nQuestion: {input}"},
        }
        resp = client.post("/api/v1/prompt/", json=payload)
        assert resp.status_code == 400, (
            f"Expected 400 for invalid class_name, got {resp.status_code}: {resp.text}"
        )
        assert "not registered" in resp.text.lower()

    def test_prompt_validate_class_not_a_prompt(self, client: TestClient):
        """A registered class that is NOT a ``Prompt`` subclass → 400.

        ``CharacterChunkModel`` exists in the registry but is not a Prompt.
        """
        payload = {
            "class_name": "CharacterChunkModel",
            "name": "test_class_not_prompt",
            "parameters": {"template": "Context: {chunks}\nQuestion: {input}"},
        }
        resp = client.post("/api/v1/prompt/", json=payload)
        assert resp.status_code == 400, (
            f"Expected 400 for non-Prompt class, got {resp.status_code}: {resp.text}"
        )
        assert "prompt" in resp.text.lower()

    def test_prompt_validate_missing_required_fields(self, client: TestClient):
        """Missing ``class_name`` or ``name`` → 422 (Pydantic validation)."""
        # Missing class_name
        resp1 = client.post(
            "/api/v1/prompt/",
            json={
                "name": "no_class_name",
                "parameters": {"template": "Q: {input}\nC: {chunks}"},
            },
        )
        assert resp1.status_code == 422, (
            f"Expected 422 for missing class_name, got {resp1.status_code}"
        )

        # Missing name
        resp2 = client.post(
            "/api/v1/prompt/",
            json={
                "class_name": "CustomRAGGenerationPrompt",
                "parameters": {"template": "Q: {input}\nC: {chunks}"},
            },
        )
        assert resp2.status_code == 422, (
            f"Expected 422 for missing name, got {resp2.status_code}"
        )

    def test_prompt_validate_parameters_missing_template_key(self, client: TestClient):
        """Providing ``parameters`` dict without ``template`` or ``templates``
        → 400."""
        payload = {
            "class_name": "CustomRAGGenerationPrompt",
            "name": "test_no_template_key",
            "parameters": {"language": "en"},  # no 'template' or 'templates'
        }
        resp = client.post("/api/v1/prompt/", json=payload)
        assert resp.status_code == 400, (
            f"Expected 400 for missing template/templates key, "
            f"got {resp.status_code}: {resp.text}"
        )


# ===================================================================
# Regression: Retriever configuration bugs
# ===================================================================


class TestRetrieverConfigRegression:
    """Verify fixes for retriever configuration bugs."""

    # ------------------------------------------------------------------
    # Bug 3: DenseEmbeddingRetriever preserves its component name
    # ------------------------------------------------------------------

    def test_dense_embedding_retriever_preserves_component_name(
        self, client: TestClient
    ):
        """Regression: creating a session with DenseEmbeddingRetriever
        must store ``component: "DenseEmbeddingRetriever"`` — NOT the
        embedding model name."""
        params = _base_session_params()
        params["name"] = "test_dense_component_preserved"

        # Replace retriever with DenseEmbeddingRetriever + SentenceTransformer
        params["parameters"]["retriever_model"] = {
            "component": "DenseEmbeddingRetriever",
            "params": {
                "embedding_model": {
                    "component": "ParaphraseMultilingualMiniLML12V2Embedding",
                    "params": {
                        "device": "CPU",
                        "batch_size": 32,
                        "normalize": True,
                        "overflow_strategy": "truncate",
                    },
                },
                "vector_database": vector_database_ref(),
                "top_k": 10,
            },
        }

        resp = client.post("/api/v1/generative-session/", json=params)
        assert resp.status_code == 201, (
            f"Expected 201, got {resp.status_code}: {resp.text}"
        )

        data = resp.json()
        stored = data["parameters"]["retriever_model"]
        assert stored["component"] == "DenseEmbeddingRetriever", (
            f"Component must be 'DenseEmbeddingRetriever', "
            f"got '{stored['component']}'. "
            f"The embedding model name must not leak to the top level."
        )

    # ------------------------------------------------------------------
    # Vector databases
    # ------------------------------------------------------------------

    @staticmethod
    def _dense_params(vector_database: dict) -> dict:
        return {
            "embedding_model": {
                "component": "ParaphraseMultilingualMiniLML12V2Embedding",
                "params": {
                    "device": "CPU",
                    "batch_size": 32,
                    "normalize": True,
                    "overflow_strategy": "truncate",
                },
            },
            "vector_database": vector_database,
            "top_k": 10,
        }

    def test_a_faiss_vector_database_is_stored_with_its_parameters(
        self, client: TestClient
    ):
        params = _base_session_params()
        params["name"] = "test_faiss_vector_database"
        params["parameters"]["retriever_model"] = {
            "component": "DenseEmbeddingRetriever",
            "params": self._dense_params(
                vector_database_ref(
                    "FAISSHNSWVectorDatabase",
                    "EuclideanSimilarity",
                    m=16,
                    ef_construction=100,
                    ef_search=32,
                )
            ),
        }

        resp = client.post("/api/v1/generative-session/", json=params)

        assert resp.status_code == 201, resp.text
        database = resp.json()["parameters"]["retriever_model"]["params"][
            "vector_database"
        ]
        assert database["component"] == "FAISSHNSWVectorDatabase"
        assert database["params"]["ef_search"] == 32
        assert database["params"]["similarity_metric"]["component"] == (
            "EuclideanSimilarity"
        )

    def test_a_form_shaped_vector_database_is_stored_as_a_canonical_reference(
        self, client: TestClient
    ):
        """The form wraps each nested component, here at two levels, in a
        ``properties`` envelope; the stored configuration holds plain references."""

        def wrapped(parent, component, params):
            return {
                "properties": {
                    "component": parent,
                    "params": {"comp": {"component": component, "params": params}},
                }
            }

        params = _base_session_params()
        params["name"] = "test_form_shaped_vector_database"
        dense = self._dense_params(vector_database_ref())
        dense["vector_database"] = wrapped(
            "BaseVectorDatabase",
            "FAISSHNSWVectorDatabase",
            {
                "similarity_metric": wrapped(
                    "FAISSCompatibleMetric", "ManhattanSimilarity", {}
                ),
                "m": 16,
                "ef_construction": 100,
                "ef_search": 32,
            },
        )
        params["parameters"]["retriever_model"] = {
            "component": "DenseEmbeddingRetriever",
            "params": dense,
        }

        resp = client.post("/api/v1/generative-session/", json=params)

        assert resp.status_code == 201, resp.text
        database = resp.json()["parameters"]["retriever_model"]["params"][
            "vector_database"
        ]
        assert database["component"] == "FAISSHNSWVectorDatabase"
        assert database["params"]["similarity_metric"] == {
            "component": "ManhattanSimilarity",
            "params": {},
        }

    def test_a_retriever_without_a_vector_database_is_rejected(
        self, client: TestClient
    ):
        params = _base_session_params()
        params["name"] = "test_dense_without_vector_database"
        dense = self._dense_params(vector_database_ref())
        del dense["vector_database"]
        params["parameters"]["retriever_model"] = {
            "component": "DenseEmbeddingRetriever",
            "params": dense,
        }

        resp = client.post("/api/v1/generative-session/", json=params)

        assert resp.status_code == 400, resp.text

    def test_a_vector_database_without_its_index_parameters_is_rejected(
        self, client: TestClient
    ):
        params = _base_session_params()
        params["name"] = "test_hnsw_without_parameters"
        params["parameters"]["retriever_model"] = {
            "component": "DenseEmbeddingRetriever",
            "params": self._dense_params(
                vector_database_ref("FAISSHNSWVectorDatabase")
            ),
        }

        resp = client.post("/api/v1/generative-session/", json=params)

        assert resp.status_code == 400, resp.text

    # ------------------------------------------------------------------
    # Bug 2: Empty-component children rejected
    # ------------------------------------------------------------------

    def test_composite_retriever_rejects_empty_child_component(
        self, client: TestClient
    ):
        """Regression: a composite retriever with an empty-component child
        must be rejected with a clear validation error."""
        params = _base_session_params()
        params["name"] = "test_composite_empty_child"

        # Build a ParallelRetriever with one valid child (BM25) and one
        # child whose component name is an empty string.
        params["parameters"]["retriever_model"] = {
            "component": "ParallelRetriever",
            "params": {
                "merge_strategy": "round_robin",
                "children": [
                    {
                        "component": "BM25Retriever",
                        "params": {
                            "vectorizer": {
                                "component": "BagOfWordsConverter",
                                "params": dict(BOW_PARAMS),
                            },
                            "k1": 1.5,
                            "b": 0.75,
                            "delta": 0.0,
                            "similarity_function": {
                                "component": "CosineSimilarity",
                                "params": {},
                            },
                            "top_k": 5,
                        },
                    },
                    {
                        "component": "",  # ← empty — this is the bug
                        "params": {},
                    },
                ],
            },
        }

        resp = client.post("/api/v1/generative-session/", json=params)
        assert resp.status_code == 400, (
            f"Empty child component should be rejected with 400, "
            f"got {resp.status_code}: {resp.text}"
        )

        detail = resp.json()["detail"]
        assert "not registered" in detail.lower(), (
            f"Error must mention unregistered component, got: {detail}"
        )

    # ------------------------------------------------------------------
    # Bug 2B: Bare embedding model as composite child rejected
    # ------------------------------------------------------------------

    def test_bare_embedding_as_child_is_rejected_at_validation(
        self, client: TestClient
    ):
        """Regression: a ParaphraseMultilingualMiniLML12V2Embedding used directly as a
        child of a composite retriever exists in the registry, but it is not a
        retriever. Session creation rejects it because the composite's children
        must derive from ``BaseRetriever``, instead of failing at runtime with
        ``Unsupported retriever type``.
        """
        params = _base_session_params()
        params["name"] = "test_bare_embedding_as_child"

        params["parameters"]["retriever_model"] = {
            "component": "ParallelRetriever",
            "params": {
                "merge_strategy": "round_robin",
                "children": [
                    {
                        "component": "BM25Retriever",
                        "params": {
                            "vectorizer": {
                                "component": "BagOfWordsConverter",
                                "params": dict(BOW_PARAMS),
                            },
                            "k1": 1.5,
                            "b": 0.75,
                            "delta": 0.0,
                            "similarity_function": {
                                "component": "CosineSimilarity",
                                "params": {},
                            },
                            "top_k": 5,
                        },
                    },
                    {
                        # Bare embedding model: registered, but not a retriever.
                        "component": "ParaphraseMultilingualMiniLML12V2Embedding",
                        "params": {
                            "device": "CPU",
                            "batch_size": 32,
                            "normalize": True,
                            "overflow_strategy": "truncate",
                        },
                    },
                ],
            },
        }

        resp = client.post("/api/v1/generative-session/", json=params)
        assert resp.status_code == 400, (
            f"Expected 400 (child is not a retriever), "
            f"got {resp.status_code}: {resp.text}"
        )
        assert "BaseRetriever" in resp.json()["detail"]

    # ------------------------------------------------------------------
    # Auto-save partial-data regression
    # ------------------------------------------------------------------

    def test_auto_save_partial_data_rejected(self, client: TestClient):
        """When auto-save fires with only ``embedding_model`` (simulating
        the frontend bug where store formValues is empty), the missing
        ``vector_database``/``top_k`` fields cause validation to fail."""
        params = _base_session_params()
        params["name"] = "test_autosave_partial"
        params["parameters"]["retriever_model"] = {
            "component": "DenseEmbeddingRetriever",
            "params": {
                "embedding_model": {
                    "component": "ParaphraseMultilingualMiniLML12V2Embedding",
                    "params": {
                        "device": "CPU",
                        "batch_size": 32,
                        "normalize": True,
                        "overflow_strategy": "truncate",
                    },
                },
                # NOTE: vector_database and top_k missing (auto-save bug)
            },
        }
        resp = client.post("/api/v1/generative-session/", json=params)
        # Incomplete params must be rejected
        assert resp.status_code == 400, (
            f"Expected 400 for incomplete params, got {resp.status_code}: {resp.text}"
        )


# ===================================================================
# Module-level helpers
# ===================================================================


def _dummy_params_for(component_key: str) -> dict:
    """Return minimal valid ``params`` for each component type.

    Used when testing invalid component names — the structure must still
    be a valid ``{"component": str, "params": dict}``.
    """
    dummy_map = {
        "prompt": {"language": "en"},
        "chunking_model": {"chunk_size": 128, "chunk_overlap": 12},
        "retriever_model": {"top_k": 3},
        "generation_model": {
            "max_tokens": 64,
            "temperature": 0.5,
            "frequency_penalty": 0.0,
            "context_window": 256,
            "device": "CPU",
        },
    }
    return dummy_map.get(component_key, {})


def test_generation_model_keeps_its_own_placeholders(client: TestClient):
    """A RAG session gives its model the same defaults as plain inference."""
    params = _base_session_params()
    params["name"] = "smollm2_own_defaults"
    params["parameters"]["generation_model"] = {
        "component": "SmolLM2_360MInstruct",
        "params": {"device": "CPU"},
    }

    resp = client.post("/api/v1/generative-session/", json=params)

    assert resp.status_code == 201, resp.text
    generation = resp.json()["parameters"]["generation_model"]["params"]
    assert generation["context_window"] == 8192
    assert generation["max_tokens"] == 1024
    assert generation["temperature"] == 0.2


def _agentic_retriever_without_nested_params() -> dict:
    """An agentic retriever whose nested prompts and models are all omitted."""
    return {
        "component": "AgenticSingleRetriever",
        "params": {
            "prompt": {
                "component": "DefaultAgenticRetrieverPrompt",
                "params": {"language": "en"},
            },
            "llm_model": _base_session_params()["parameters"]["generation_model"],
            "children": [{"component": "AgenticRerankerRetriever", "params": {}}],
        },
    }


def test_agentic_nested_params_omitted_are_accepted_after_defaults(client: TestClient):
    """Omitted agentic prompts and models are filled before the tree is checked."""
    params = _base_session_params()
    params["name"] = "agentic_nested_defaults"
    params["parameters"]["retriever_model"] = _agentic_retriever_without_nested_params()

    response = client.post("/api/v1/generative-session/", json=params)

    assert response.status_code == 201, response.text


def test_name_only_transformation_reranker_is_accepted(client: TestClient):
    """A transformation reranker given by name alone is accepted end to end."""
    params = _base_session_params()
    params["name"] = "name_only_reranker"
    params["parameters"]["query_transformation"] = {
        "component": "LLMQueryExpander",
        "params": {
            "prompt": {
                "component": "DefaultQueryExpansionPrompt",
                "params": {"language": "en"},
            },
            "llm_model": _base_session_params()["parameters"]["generation_model"],
            "reranker": {"component": "DenseEmbeddingRetriever"},
        },
    }

    response = client.post("/api/v1/generative-session/", json=params)

    assert response.status_code == 201, response.text


def test_retriever_tree_is_checked_after_the_defaults(client: TestClient, monkeypatch):
    """The tree walk sees the nested defaults, so it runs after they are applied."""
    calls: list[str] = []
    original_defaults = SessionValidationService._apply_retriever_evaluation_defaults
    original_tree = SessionValidationService._validate_retriever_tree

    def record_defaults(self, normalized):
        calls.append("defaults")
        return original_defaults(self, normalized)

    def record_tree(self, normalized):
        calls.append("tree")
        return original_tree(self, normalized)

    monkeypatch.setattr(
        SessionValidationService,
        "_apply_retriever_evaluation_defaults",
        record_defaults,
    )
    monkeypatch.setattr(
        SessionValidationService, "_validate_retriever_tree", record_tree
    )
    params = _base_session_params()
    params["name"] = "tree_after_defaults"
    params["parameters"]["retriever_model"] = _agentic_retriever_without_nested_params()

    response = client.post("/api/v1/generative-session/", json=params)

    assert response.status_code == 201, response.text
    assert calls == ["defaults", "tree"]


def test_update_without_retriever_model_walks_no_tree(client: TestClient, monkeypatch):
    """A partial update that omits retriever_model leaves the stored tree alone."""
    params = _base_session_params()
    params["name"] = "update_without_retriever"
    created = client.post("/api/v1/generative-session/", json=params)
    assert created.status_code == 201, created.text
    session_id = created.json()["id"]
    walked: list = []
    original_tree = BaseRetriever.validate_tree

    def spy_tree(ref, registry):
        walked.append(ref)
        return original_tree(ref, registry)

    monkeypatch.setattr(BaseRetriever, "validate_tree", staticmethod(spy_tree))
    generation = dict(params["parameters"]["generation_model"])
    generation["params"] = {**generation["params"], "max_tokens": 200}

    response = client.put(
        f"/api/v1/generative-session/{session_id}/parameters",
        json={"generation_model": generation},
    )

    assert response.status_code == 200, response.text
    assert walked == []


def test_reranker_tree_is_checked_after_the_transformation_defaults(
    client: TestClient, monkeypatch
):
    """The reranker tree walk sees the transformation defaults already applied."""
    calls: list[str] = []
    original_defaults = QueryTransformationValidationService.apply_defaults
    original_tree = QueryTransformationValidationService.validate_reranker_tree

    def record_defaults(self, normalized, *, is_new):
        calls.append("defaults")
        return original_defaults(self, normalized, is_new=is_new)

    def record_tree(self, normalized):
        calls.append("reranker_tree")
        return original_tree(self, normalized)

    monkeypatch.setattr(
        QueryTransformationValidationService, "apply_defaults", record_defaults
    )
    monkeypatch.setattr(
        QueryTransformationValidationService, "validate_reranker_tree", record_tree
    )
    params = _base_session_params()
    params["name"] = "reranker_tree_after_defaults"
    params["parameters"]["query_transformation"] = {
        "component": "LLMQueryExpander",
        "params": {
            "prompt": {
                "component": "DefaultQueryExpansionPrompt",
                "params": {"language": "en"},
            },
            "llm_model": _base_session_params()["parameters"]["generation_model"],
            "reranker": {"component": "DenseEmbeddingRetriever"},
        },
    }

    response = client.post("/api/v1/generative-session/", json=params)

    assert response.status_code == 201, response.text
    assert calls == ["defaults", "reranker_tree"]


def test_component_without_its_own_schema_is_rejected_at_save(
    client: TestClient, monkeypatch
):
    """A component that inherits the empty base schema is not stored unchecked."""
    monkeypatch.setattr(CharacterChunkModel, "SCHEMA", BaseSchema)
    params = _base_session_params()
    params["name"] = "component_without_schema"

    response = client.post("/api/v1/generative-session/", json=params)

    assert response.status_code == 400, response.text
    assert "CharacterChunkModel" in response.text
    assert "does not declare its own SCHEMA" in response.text
