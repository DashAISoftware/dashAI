"""A chat turn that ends in error gets an end time, as a finished turn does.

The chat shows a turn's end time under its reply bubble, so a failed turn
without one shows no time. Every path that leaves a turn in error must set it:
the chat jobs when a stage fails, and the queue when it closes a turn whose
job was interrupted.

Lives under ``tests/back/api`` to reuse the ``client`` fixture from this
package's ``conftest.py``.
"""

import sqlite3
import uuid
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from DashAI.back.core.enums.status import RunStatus
from DashAI.back.core.schema_fields import BaseSchema
from DashAI.back.dependencies.database.models import (
    GenerativeProcess,
    GenerativeSession,
    ProcessData,
)
from DashAI.back.dependencies.job_queues.huey_job_queue import HueyJobQueue
from DashAI.back.job.base_job import JobError
from DashAI.back.job.generative_job import GenerativeJob
from DashAI.back.job.RAG_job import RAGJob
from DashAI.back.models.text_to_text_generation_model import (
    TextToTextGenerationTaskModel,
)


class _EmptySchema(BaseSchema):
    """No parameters."""


class _EndTimeFailingModel(TextToTextGenerationTaskModel):
    """Fails every generation."""

    SCHEMA = _EmptySchema

    def __init__(self, **kwargs):
        self.parameters = dict(kwargs)

    def generate(self, prompt):
        raise ValueError("the model failed")


@pytest.fixture(scope="module", autouse=True)
def register_model(client: TestClient) -> None:
    client.app.container["component_registry"].register_component(_EndTimeFailingModel)


def _turn(client: TestClient, workflow_name: str = "InferenceWorkflow") -> int:
    with client.app.container["session_factory"]() as db:
        session = GenerativeSession(
            task_name="TextToTextGenerationTask",
            model_name=_EndTimeFailingModel.__name__,
            parameters={},
            name=f"end_time_{uuid.uuid4().hex[:8]}",
            description=None,
            workflow_name=workflow_name,
        )
        db.add(session)
        db.commit()
        process = GenerativeProcess(session_id=session.id)
        db.add(process)
        db.commit()
        db.add(
            ProcessData(
                process_id=process.id, is_input=True, data="hi", data_type="str"
            )
        )
        db.commit()
        return process.id


def _process(client: TestClient, process_id: int) -> GenerativeProcess:
    with client.app.container["session_factory"]() as db:
        return db.get(GenerativeProcess, process_id)


@pytest.mark.parametrize(
    "workflow_name",
    ["InferenceWorkflow", "MissingWorkflow"],
    ids=["generation_fails", "workflow_not_registered"],
)
def test_a_turn_that_fails_in_its_job_gets_an_end_time(
    client: TestClient, workflow_name: str
):
    process_id = _turn(client, workflow_name)
    before = datetime.now()

    with pytest.raises(JobError):
        GenerativeJob(generative_process_id=process_id).run()

    process = _process(client, process_id)
    assert process.status == RunStatus.ERROR
    assert process.end_time is not None
    assert process.end_time >= before


@pytest.mark.parametrize("job_class", [GenerativeJob, RAGJob])
def test_a_turn_interrupted_by_a_restart_gets_an_end_time(
    client: TestClient, tmp_path, job_class
):
    process_id = _turn(client)
    queue = HueyJobQueue(f"end_time_{uuid.uuid4().hex}", path_db=str(tmp_path))
    huey_id = queue.put(job_class(generative_process_id=process_id)).id
    with sqlite3.connect(queue.db_path) as conn:
        conn.execute("DELETE FROM task")
        conn.execute("UPDATE task_copy SET status = 'started' WHERE id = ?", (huey_id,))
    before = datetime.now()

    assert queue.reconcile_interrupted_jobs() == 1

    process = _process(client, process_id)
    assert process.status == RunStatus.ERROR
    assert process.end_time is not None
    assert process.end_time >= before


def test_retrying_a_failed_turn_clears_its_end_time(client: TestClient):
    process_id = _turn(client)
    with pytest.raises(JobError):
        GenerativeJob(generative_process_id=process_id).run()
    assert _process(client, process_id).end_time is not None

    response = client.post(f"/api/v1/generative-process/{process_id}/retry")

    assert response.status_code == 200, response.text
    assert response.json()["end_time"] is None
    assert _process(client, process_id).end_time is None
