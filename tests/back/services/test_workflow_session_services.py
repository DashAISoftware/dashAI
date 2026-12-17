"""Unit tests for the per workflow session services.

The generic session endpoints call these hooks instead of branching on RAG.
The inference service is a pass through; the RAG service delegates to the RAG
validation, index and cleanup services. Those collaborators touch the job queue
and the RAG tables, so they are replaced by recording fakes here; the API
suites exercise them for real.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from DashAI.back.core.schema_fields import BaseSchema, int_field, schema_field
from DashAI.back.dependencies.database.models import (
    Base,
    GenerativeSession,
    GenerativeSessionParameterHistory,
)
from DashAI.back.models.RAG.exceptions.base import RAGWorkflowError
from DashAI.back.services.workflows import RAG_workflow_session_service as rag_module
from DashAI.back.services.workflows import (
    RAGWorkflowSessionService,
    WorkflowSessionError,
    WorkflowSessionService,
    job_name_for,
    session_service_for,
)


class FakeValidator:
    """Stands in for ``SessionValidationService``, recording every call."""

    calls: List[tuple] = []
    result: Dict[str, Any] = {}
    error: Optional[Exception] = None

    def __init__(self, db: Any, registry: Any) -> None:
        """Remember the collaborators the service was built with.

        Parameters
        ----------
        db : Any
            Database session.
        registry : Any
            Component registry.
        """
        FakeValidator.calls.append(("init", db, registry))

    def prepare_RAG_params(  # noqa: N802
        self, raw_params: Dict[str, Any], accept_language: Optional[str] = None
    ) -> Dict[str, Any]:
        """Record a creation request.

        Parameters
        ----------
        raw_params : Dict[str, Any]
            Parameters sent by the client.
        accept_language : Optional[str]
            Client language.

        Returns
        -------
        Dict[str, Any]
            The configured result.
        """
        FakeValidator.calls.append(("prepare", raw_params, accept_language))
        if FakeValidator.error is not None:
            raise FakeValidator.error
        return FakeValidator.result

    def validate_update_payload(self, new_params: Dict[str, Any]) -> Dict[str, Any]:
        """Record an update request.

        Parameters
        ----------
        new_params : Dict[str, Any]
            Partial parameters sent by the client.

        Returns
        -------
        Dict[str, Any]
            The configured result.
        """
        FakeValidator.calls.append(("validate_update", new_params))
        if FakeValidator.error is not None:
            raise FakeValidator.error
        return FakeValidator.result


class FakeCleanup:
    """Stands in for ``CleanupService``, recording every call."""

    def __init__(self, db: Any, registry: Any = None) -> None:
        """Keep the database session and registry.

        Parameters
        ----------
        db : Any
            Database session.
        registry : Any
            Component registry, as passed by the real ``CleanupService``.
        """
        self.db = db
        self.registry = registry

    def cleanup_orphaned_resources(
        self,
        session_id: int,
        old_parameters: dict,
        new_parameters: Optional[dict] = None,
        *,
        commit: bool = True,
    ) -> None:
        """Record an orphan sweep.

        Parameters
        ----------
        session_id : int
            Session id.
        old_parameters : dict
            Parameters before the change.
        new_parameters : Optional[dict]
            Parameters after the change, ``None`` on deletion.
        commit : bool
            Whether the call commits.
        """
        EVENTS.append(("cleanup", session_id, old_parameters, new_parameters, commit))

    def invalidate_session_artifacts(self, session_id: int, *, commit: bool) -> None:
        """Record an artifact discard.

        Parameters
        ----------
        session_id : int
            Session id.
        commit : bool
            Whether the call commits.
        """
        EVENTS.append(("invalidate", session_id, commit))


class FakePrompts:
    """Stands in for ``PromptService``, recording every binding sync."""

    def __init__(self, db: Any, registry: Any) -> None:
        """Keep nothing.

        Parameters
        ----------
        db : Any
            Database session.
        registry : Any
            Component registry.
        """

    def split_prompts(self, parameters: dict) -> tuple:
        """Split out a top level ``prompt`` key.

        Parameters
        ----------
        parameters : dict
            Parameters that may embed a prompt.

        Returns
        -------
        tuple
            The prompt free parameters and the prompt inputs.
        """
        clean = {k: v for k, v in parameters.items() if k != "prompt"}
        inputs = {"prompt": parameters["prompt"]} if "prompt" in parameters else {}
        return clean, inputs

    def sync_session_bindings(
        self,
        session_id: int,
        parameters: dict,
        prompt_inputs: dict,
        *,
        generation_default: Any = None,
    ) -> dict:
        """Record a binding sync.

        Parameters
        ----------
        session_id : int
            Session id.
        parameters : dict
            Prompt free parameters.
        prompt_inputs : dict
            Prompt inputs keyed by slot path.
        generation_default : Any
            Default generation prompt.

        Returns
        -------
        dict
            A fake bindings snapshot.
        """
        EVENTS.append(("bind", session_id, parameters, prompt_inputs))
        return {"prompt": {"prompt_id": 1}}


class FakeSessionDocuments:
    """Stands in for ``SessionDocumentService``, recording deletions."""

    def __init__(self, db: Any, job_queue: Any, *, component_registry: Any) -> None:
        """Keep the job queue and the component registry.

        Parameters
        ----------
        db : Any
            Database session.
        job_queue : Any
            Job queue.
        component_registry : Any
            Component registry.
        """
        self.job_queue = job_queue
        self.component_registry = component_registry

    def delete_session(self, session_id: int, *, commit: bool = True) -> bool:
        """Record a deletion.

        Parameters
        ----------
        session_id : int
            Session id.
        commit : bool
            Whether the call commits.

        Returns
        -------
        bool
            Always ``True``.
        """
        EVENTS.append(("delete", session_id, self.job_queue, commit))
        return True


EVENTS: List[tuple] = []


def fake_cancel(session: GenerativeSession, job_queue: Any) -> bool:
    """Record an index cancellation.

    Parameters
    ----------
    session : GenerativeSession
        Session whose index is cancelled.
    job_queue : Any
        Job queue.

    Returns
    -------
    bool
        Always ``False``.
    """
    EVENTS.append(("cancel", session.id, job_queue))
    return False


@pytest.fixture(name="db")
def fixture_db():
    """Yield a session on an in memory database with every table.

    Yields
    ------
    Session
        Database session.
    """
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    yield db
    db.close()
    engine.dispose()


@pytest.fixture(name="session")
def fixture_session(db) -> GenerativeSession:
    """Insert one session row.

    Parameters
    ----------
    db : Session
        Database session.

    Returns
    -------
    GenerativeSession
        The committed session.
    """
    session = GenerativeSession(
        name="s",
        task_name="TextToTextGenerationTask",
        model_name="Qwen25_05BInstruct",
        parameters={"documents": []},
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


@pytest.fixture(autouse=True)
def fake_collaborators(monkeypatch):
    """Replace the RAG collaborators with recording fakes."""
    FakeValidator.calls = []
    FakeValidator.result = {"normalized": True}
    FakeValidator.error = None
    EVENTS.clear()
    monkeypatch.setattr(rag_module, "SessionValidationService", FakeValidator)
    monkeypatch.setattr(rag_module, "CleanupService", FakeCleanup)
    monkeypatch.setattr(rag_module, "cancel_live_index_job", fake_cancel)
    monkeypatch.setattr(rag_module, "PromptService", FakePrompts)
    monkeypatch.setattr(rag_module, "SessionDocumentService", FakeSessionDocuments)


def _rag_service(db) -> RAGWorkflowSessionService:
    """Build a RAG service over the given database.

    Parameters
    ----------
    db : Session
        Database session.

    Returns
    -------
    RAGWorkflowSessionService
        The service, with sentinel registry and job queue.
    """
    return RAGWorkflowSessionService(db, "registry", "queue")


def test_inference_workflow_gets_the_default_service(db):
    """Inference sessions use the pass through service."""
    service = session_service_for("InferenceWorkflow", db, "registry", "queue")

    assert type(service) is WorkflowSessionService


def test_unknown_workflow_gets_the_default_service(db):
    """A workflow without its own service, a plugin's say, passes through."""
    service = session_service_for("PluginWorkflow", db, "registry", "queue")

    assert type(service) is WorkflowSessionService


def test_rag_workflow_gets_the_rag_service(db):
    """RAG sessions use the RAG service."""
    service = session_service_for("RAGWorkflow", db, "registry", "queue")

    assert isinstance(service, RAGWorkflowSessionService)


def test_workflow_session_error_is_a_value_error():
    """Callers that already map ValueError to 400 keep working."""
    assert issubclass(WorkflowSessionError, ValueError)


def test_default_service_passes_parameters_through(db, session):
    """Inference creation and update keep the parameters as sent."""
    service = WorkflowSessionService(db, "registry", "queue")
    parameters = {"temperature": 0.5}

    assert service.prepare_parameters(parameters, "en") == parameters
    assert service.validate_update(session, {"temperature": 0.1}) == {
        "temperature": 0.1
    }


def test_default_service_hooks_do_nothing(db, session):
    """Inference sessions need no readiness check, side effect or prompts."""
    service = WorkflowSessionService(db, "registry", "queue")

    assert service.apply_update(session, {"a": 1}, {"a": 2}) is None
    assert service.bind_new_session(session, {"a": 1}) is None
    assert service.snapshot_prompts(session) is None
    assert service.read_parameters(session) == ({"documents": []}, None)
    assert service.stored_parameters({"a": 1}) == {"a": 1}
    assert not service.is_unchanged(session, {"a": 1}, {"a": 1}, {})
    service.check_ready(session)

    assert EVENTS == []
    assert FakeValidator.calls == []


def test_default_service_deletes_the_session_and_its_history(db, session):
    """Inference deletion stages the session and its history for the commit."""
    db.add(
        GenerativeSessionParameterHistory(
            session_id=session.id, parameters={}, model_name=session.model_name
        )
    )
    db.commit()

    WorkflowSessionService(db, "registry", "queue").delete(session)
    db.commit()

    assert db.get(GenerativeSession, session.id) is None
    assert db.query(GenerativeSessionParameterHistory).count() == 0


def test_rag_prepare_parameters_returns_the_validated_parameters(db):
    """Creation goes through the RAG validator with the client language."""
    result = _rag_service(db).prepare_parameters({"raw": 1}, "es")

    assert result == {"normalized": True}
    assert FakeValidator.calls == [
        ("init", db, "registry"),
        ("prepare", {"raw": 1}, "es"),
    ]


@pytest.mark.parametrize(
    "error", [ValueError("bad value"), RAGWorkflowError("bad component")]
)
def test_rag_prepare_parameters_reports_validation_errors(db, error):
    """Validation failures surface as WorkflowSessionError with their message."""
    FakeValidator.error = error

    with pytest.raises(WorkflowSessionError, match=str(error)):
        _rag_service(db).prepare_parameters({"raw": 1}, None)


def test_rag_validate_update_has_no_side_effects(db, session):
    """Validating an update never cancels an index or deletes anything."""
    result = _rag_service(db).validate_update(session, {"prompt": {}})

    assert result == {"normalized": True}
    assert FakeValidator.calls[-1] == ("validate_update", {"prompt": {}})
    assert EVENTS == []


@pytest.mark.parametrize(
    "error", [ValueError("bad value"), RAGWorkflowError("bad component")]
)
def test_rag_validate_update_reports_validation_errors(db, session, error):
    """Update validation failures surface as WorkflowSessionError."""
    FakeValidator.error = error

    with pytest.raises(WorkflowSessionError, match=str(error)):
        _rag_service(db).validate_update(session, {"prompt": {}})


def test_rag_is_unchanged_treats_a_boolean_as_different_from_a_number(db, session):
    """Strict configuration equality: ``false`` is not the number ``0``."""
    service = _rag_service(db)

    assert service.is_unchanged(session, {"a": 0}, {"a": False}, {}) is False


def test_rag_apply_update_cancels_the_index_before_cleaning_up(db, session):
    """A running index is stopped before the rows it writes are deleted, the
    cleanup stays in the caller's transaction and the prompts are bound."""
    old = {"retriever_model": {"component": "A"}}
    new = {"retriever_model": {"component": "B"}}
    changes = {**new, "prompt": {"component": "P"}}

    snapshot = _rag_service(db).apply_update(session, old, new, changes)

    assert snapshot == {"prompt": {"prompt_id": 1}}
    assert [
        ("cancel", session.id, "queue"),
        ("cleanup", session.id, old, new, False),
        ("bind", session.id, new, {"prompt": {"component": "P"}}),
    ] == EVENTS


def test_rag_explicit_prompts_win_over_embedded_ones(db, session):
    """A ``prompts`` map entry replaces the prompt embedded in the changes."""
    changes = {"prompt": {"component": "Embedded"}}
    explicit = {"prompt": {"component": "Explicit"}}

    _rag_service(db).apply_update(session, {}, {}, changes, explicit)

    assert EVENTS[-1] == ("bind", session.id, {}, explicit)


def test_rag_stored_parameters_drop_the_prompts(db):
    """The session row keeps prompt free parameters."""
    stored = _rag_service(db).stored_parameters({"a": 1, "prompt": {"c": "P"}})

    assert stored == {"a": 1}


@pytest.mark.parametrize("parameters", [{"documents": []}, {}, None])
def test_rag_check_ready_refuses_a_session_without_documents(db, session, parameters):
    """A turn over no documents is refused before any job runs."""
    session.parameters = parameters

    with pytest.raises(WorkflowSessionError, match="Add at least one document"):
        _rag_service(db).check_ready(session)


def test_rag_check_ready_accepts_a_session_with_documents(db, session):
    """A session with documents may answer."""
    session.parameters = {"documents": [3]}

    _rag_service(db).check_ready(session)


def test_rag_delete_removes_the_session_with_its_rag_rows(db, session):
    """Deletion goes through the session document service, uncommitted."""
    _rag_service(db).delete(session)

    assert [("delete", session.id, "queue", False)] == EVENTS


class StepsSchema(BaseSchema):
    """Schema of a fake model with one required integer."""

    steps: schema_field(int_field(ge=1), placeholder=1, description="Steps.")  # type: ignore


class StepsModel:
    """Fake model class exposing only a schema."""

    SCHEMA = StepsSchema


def test_each_workflow_names_the_job_that_runs_its_turns():
    """Inference turns run in GenerativeJob, RAG turns in RAGJob."""
    assert job_name_for("InferenceWorkflow") == "GenerativeJob"
    assert job_name_for("RAGWorkflow") == "RAGJob"
    assert job_name_for("PluginWorkflow") == "GenerativeJob"


def test_default_service_takes_the_model_from_the_client(db):
    """Inference parameters never name the session model."""
    service = WorkflowSessionService(db, "registry", "queue")

    assert service.model_name_from({"generation_model": {"component": "X"}}) is None


def test_default_service_validates_with_the_model_schema(db):
    """Inference parameters must satisfy the model's own schema."""
    service = WorkflowSessionService(db, "registry", "queue")

    service.check_parameters(StepsModel, {"steps": 3})
    with pytest.raises(ValueError, match="steps"):
        service.check_parameters(StepsModel, {"steps": 0})


def test_rag_service_leaves_validation_to_its_component_checks(db):
    """RAG parameters were checked component by component already."""
    _rag_service(db).check_parameters(StepsModel, {"generation_model": {}})


def test_rag_model_comes_from_the_generation_model_reference(db):
    """The session model is the component the generation model names."""
    parameters = {"generation_model": {"component": "Qwen25_05BInstruct", "params": {}}}

    assert _rag_service(db).model_name_from(parameters) == "Qwen25_05BInstruct"


@pytest.mark.parametrize(
    "parameters",
    [
        {},
        None,
        {"generation_model": None},
        {"generation_model": "Qwen25_05BInstruct"},
        {"generation_model": {"params": {}}},
        {"generation_model": {"component": "", "params": {}}},
        {"generation_model": {"component": 3, "params": {}}},
    ],
)
def test_rag_model_is_none_without_a_usable_reference(db, parameters):
    """Missing or malformed references yield no model name."""
    assert _rag_service(db).model_name_from(parameters) is None
