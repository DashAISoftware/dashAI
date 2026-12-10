"""Stopping a chat reply while it generates.

A stop drops the reply: the turn ends cancelled with its input and no output,
so it can be retried and later turns leave it out of their history. A text
reply of a plain chat stops at its next token and keeps its worker; a real
failure still ends in error.

Lives under ``tests/back/api`` to reuse the ``client`` fixture from this
package's ``conftest.py``.
"""

import sqlite3
import uuid

import numpy as np
import pytest
from fastapi.testclient import TestClient

from DashAI.back.core.enums.status import RunStatus
from DashAI.back.core.schema_fields import BaseSchema
from DashAI.back.dependencies.database.models import (
    GenerativeProcess,
    GenerativeSession,
    ProcessData,
)
from DashAI.back.job.base_job import BaseJob, JobError
from DashAI.back.job.generative_job import GenerativeJob
from DashAI.back.models import generation_cancel
from DashAI.back.models.generation_cancel import cancel_logits_processor
from DashAI.back.models.text_to_image_generation_model import (
    TextToImageGenerationTaskModel,
)
from DashAI.back.models.text_to_text_generation_model import (
    TextToTextGenerationTaskModel,
)

EOS = 0
STOP_AFTER_TOKENS = 3

#: Whether the user pressed stop, read by the job's cancel check.
_STOP = {"requested": False}
#: The tokens each generate() call sampled before it ended.
_SAMPLED: list = []


class _EmptySchema(BaseSchema):
    """No parameters."""


class _FakeLlama:
    def token_eos(self):
        return EOS


class _StoppableModel(TextToTextGenerationTaskModel):
    """Samples token by token like llama.cpp; the user stops it midway."""

    SCHEMA = _EmptySchema

    def __init__(self, **kwargs):
        self.parameters = dict(kwargs)

    def generate(self, prompt):
        processor = cancel_logits_processor(_FakeLlama())
        tokens = []
        for _ in range(100):
            if len(tokens) == STOP_AFTER_TOKENS:
                _STOP["requested"] = True
            scores = processor(
                np.array(tokens, dtype=np.intc), np.arange(4, dtype=np.single)
            )
            token = int(np.argmax(scores))
            if token == EOS:
                break
            tokens.append(token)
        _SAMPLED.append(tokens)
        return ["a reply cut short"]


class _FailingModel(_StoppableModel):
    def generate(self, prompt):
        raise ValueError("Requested tokens exceed context window")


class _ImageModel(TextToImageGenerationTaskModel):
    SCHEMA = _EmptySchema


@pytest.fixture(scope="module", autouse=True)
def register_models(client: TestClient) -> None:
    registry = client.app.container["component_registry"]
    for model in (_StoppableModel, _FailingModel, _ImageModel):
        registry.register_component(model)


@pytest.fixture(autouse=True)
def stop_check(monkeypatch):
    _STOP["requested"] = False
    _SAMPLED.clear()
    monkeypatch.setattr(generation_cancel, "CHECK_INTERVAL_SECONDS", 0)
    monkeypatch.setattr(
        GenerativeJob, "cancel_requested", lambda self: _STOP["requested"]
    )


@pytest.fixture(name="queue")
def fixture_queue(client: TestClient):
    """The app's job queue, storing jobs instead of running them."""
    queue = client.app.container["job_queue"]
    queue.set_test_mode(False)
    yield queue
    queue.set_test_mode(True)


def _turn(
    client: TestClient,
    model: type,
    status=RunStatus.NOT_STARTED,
    workflow_name="InferenceWorkflow",
) -> int:
    with client.app.container["session_factory"]() as db:
        session = GenerativeSession(
            task_name="TextToTextGenerationTask",
            model_name=model.__name__,
            workflow_name=workflow_name,
            parameters={},
            name=f"stop_{uuid.uuid4().hex[:8]}",
            description=None,
        )
        db.add(session)
        db.commit()
        process = GenerativeProcess(session_id=session.id, status=status)
        db.add(process)
        db.commit()
        db.add(
            ProcessData(
                process_id=process.id, is_input=True, data="hi", data_type="str"
            )
        )
        db.commit()
        return process.id


def _state(client: TestClient, process_id: int):
    with client.app.container["session_factory"]() as db:
        process = db.get(GenerativeProcess, process_id)
        return (
            process.status,
            [row.data for row in process.input],
            [row.data for row in process.output],
        )


def _end_time(client: TestClient, process_id: int):
    with client.app.container["session_factory"]() as db:
        return db.get(GenerativeProcess, process_id).end_time


def _cancel(client: TestClient, process_id: int):
    return client.post(f"/api/v1/generative-process/{process_id}/cancel")


def _task_copy(queue, job_id: str, column: str):
    with sqlite3.connect(queue.db_path) as conn:
        return conn.execute(
            f"SELECT {column} FROM task_copy WHERE id = ?", (job_id,)
        ).fetchone()[0]


def test_a_stop_while_generating_ends_at_the_next_token_and_drops_the_reply(
    client: TestClient,
):
    process_id = _turn(client, _StoppableModel)

    GenerativeJob(generative_process_id=process_id).run()

    assert _SAMPLED == [[3, 3, 3]], "generation went on after the stop"
    assert _state(client, process_id) == (RunStatus.CANCELLED, ["hi"], [])
    assert _end_time(client, process_id) is not None


def test_a_stop_before_generation_skips_it(client: TestClient):
    process_id = _turn(client, _StoppableModel)
    _STOP["requested"] = True

    GenerativeJob(generative_process_id=process_id).run()

    assert _SAMPLED == []
    assert _state(client, process_id) == (RunStatus.CANCELLED, ["hi"], [])


def test_a_generation_failure_still_ends_in_error(client: TestClient):
    process_id = _turn(client, _FailingModel)

    with pytest.raises(JobError):
        GenerativeJob(generative_process_id=process_id).run()

    status, _, output = _state(client, process_id)
    assert status == RunStatus.ERROR
    assert "context window" in output[0]


@pytest.mark.parametrize(
    ("model", "workflow_name", "stops"),
    [
        (_StoppableModel, "InferenceWorkflow", True),
        (_ImageModel, "InferenceWorkflow", False),
        (_StoppableModel, "RAGWorkflow", False),
    ],
)
def test_only_plain_text_replies_stop_on_their_own(
    client: TestClient, model, workflow_name, stops
):
    process_id = _turn(client, model, workflow_name=workflow_name)

    assert GenerativeJob(generative_process_id=process_id).stops_on_cancel() is stops


def test_stopping_a_running_text_reply_lets_its_job_drop_it(
    client: TestClient, queue, monkeypatch
):
    monkeypatch.setattr(GenerativeJob, "cancel_requested", BaseJob.cancel_requested)
    process_id = _turn(client, _StoppableModel, RunStatus.STARTED)
    job_id = queue.put(GenerativeJob(generative_process_id=process_id)).id
    with sqlite3.connect(queue.db_path) as conn:
        conn.execute("DELETE FROM task")
        conn.execute("UPDATE task_copy SET status = 'started' WHERE id = ?", (job_id,))

    response = _cancel(client, process_id)

    assert response.status_code == 202, response.text
    assert response.json()["status"] == RunStatus.STARTED.value
    assert _task_copy(queue, job_id, "status") == "cancelled"
    assert _task_copy(queue, job_id, "stop_requested") == 1

    GenerativeJob(generative_process_id=process_id, huey_id=job_id).run()

    assert _state(client, process_id) == (RunStatus.CANCELLED, ["hi"], [])


def test_stopping_a_queued_turn_cancels_it_at_once(client: TestClient, queue):
    process_id = _turn(client, _StoppableModel, RunStatus.DELIVERED)
    job_id = queue.put(GenerativeJob(generative_process_id=process_id)).id

    response = _cancel(client, process_id)

    assert response.status_code == 202, response.text
    assert response.json()["status"] == RunStatus.CANCELLED.value
    assert response.json()["end_time"] is not None
    assert _task_copy(queue, job_id, "status") == "cancelled"


def test_stopping_a_turn_whose_job_is_gone_cancels_it(client: TestClient):
    process_id = _turn(client, _StoppableModel, RunStatus.STARTED)

    response = _cancel(client, process_id)

    assert response.status_code == 202, response.text
    assert response.json()["status"] == RunStatus.CANCELLED.value
    assert response.json()["end_time"] is not None


@pytest.mark.parametrize("running", [False, True])
def test_a_turn_cancelled_from_the_job_queue_gets_an_end_time(
    client: TestClient, queue, monkeypatch, running
):
    monkeypatch.setattr(GenerativeJob, "cancel_requested", BaseJob.cancel_requested)
    status = RunStatus.STARTED if running else RunStatus.DELIVERED
    process_id = _turn(client, _StoppableModel, status)
    job_id = queue.put(GenerativeJob(generative_process_id=process_id)).id
    if running:
        with sqlite3.connect(queue.db_path) as conn:
            conn.execute("DELETE FROM task")
            conn.execute(
                "UPDATE task_copy SET status = 'started' WHERE id = ?", (job_id,)
            )

    assert client.delete(f"/api/v1/job/{job_id}").status_code == 204
    if running:
        GenerativeJob(generative_process_id=process_id, huey_id=job_id).run()

    assert _state(client, process_id) == (RunStatus.CANCELLED, ["hi"], [])
    assert _end_time(client, process_id) is not None


def test_an_ended_turn_cannot_be_stopped(client: TestClient):
    process_id = _turn(client, _StoppableModel, RunStatus.FINISHED)

    assert _cancel(client, process_id).status_code == 409
    assert _cancel(client, 999999).status_code == 404
