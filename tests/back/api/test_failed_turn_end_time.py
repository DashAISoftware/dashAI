"""A chat turn that ends in error gets an end time, as a finished turn does.

The chat shows a turn's end time under its reply bubble, so a failed turn
without one shows no time. Every path that leaves a turn in error must set it:
the chat jobs when a stage fails, and the queue when it closes a turn whose
job was interrupted. A turn the application left running ends when it was
last known to run, not when the application started again, or its bubble
would show a time from after the application was closed.

Lives under ``tests/back/api`` to reuse the ``client`` fixture from this
package's ``conftest.py``.
"""

import sqlite3
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update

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


def test_a_failed_turn_marked_again_by_the_queue_keeps_its_end_time(
    client: TestClient,
):
    process_id = _turn(client)
    with pytest.raises(JobError):
        GenerativeJob(generative_process_id=process_id).run()
    ended = _process(client, process_id).end_time

    GenerativeJob(generative_process_id=process_id).set_status_as_error()

    assert _process(client, process_id).end_time == ended


@pytest.fixture(name="queue")
def fixture_queue(tmp_path) -> HueyJobQueue:
    return HueyJobQueue(f"end_time_{uuid.uuid4().hex}", path_db=str(tmp_path))


def _interrupted_turn(
    client: TestClient,
    queue: HueyJobQueue,
    job_class: type,
    started: datetime,
    modified: datetime,
    reported: datetime,
) -> int:
    process_id = _turn(client)
    with client.app.container["session_factory"]() as db:
        db.execute(
            update(GenerativeProcess)
            .where(GenerativeProcess.id == process_id)
            .values(
                status=RunStatus.STARTED, start_time=started, last_modified=modified
            )
        )
        db.commit()
    huey_id = queue.put(job_class(generative_process_id=process_id)).id
    reported_utc = reported.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.000")
    with sqlite3.connect(queue.db_path) as conn:
        conn.execute("DELETE FROM task")
        conn.execute(
            "UPDATE task_copy SET status = 'started', last_update = ? WHERE id = ?",
            (reported_utc, huey_id),
        )
    return process_id


@pytest.mark.parametrize("job_class", [GenerativeJob, RAGJob])
@pytest.mark.parametrize(
    ("modified_hours_ago", "reported_hours_ago"),
    [(3, 2), (2, 3)],
    ids=["the_job_reported_last", "the_turn_was_updated_last"],
)
def test_a_turn_interrupted_by_a_restart_ends_when_last_known_to_run(
    client: TestClient,
    queue: HueyJobQueue,
    job_class: type,
    modified_hours_ago: int,
    reported_hours_ago: int,
):
    restart = datetime.now().replace(microsecond=0)
    process_id = _interrupted_turn(
        client,
        queue,
        job_class,
        started=restart - timedelta(hours=4),
        modified=restart - timedelta(hours=modified_hours_ago),
        reported=restart - timedelta(hours=reported_hours_ago),
    )

    assert queue.reconcile_interrupted_jobs() == 1

    process = _process(client, process_id)
    assert process.status == RunStatus.ERROR
    assert process.end_time == restart - timedelta(hours=2)


@pytest.mark.parametrize("job_class", [GenerativeJob, RAGJob])
def test_a_turn_interrupted_with_no_sign_of_life_after_its_start_ends_at_its_start(
    client: TestClient, queue: HueyJobQueue, job_class: type
):
    restart = datetime.now().replace(microsecond=0)
    started = restart - timedelta(hours=2)
    process_id = _interrupted_turn(
        client,
        queue,
        job_class,
        started=started,
        modified=restart - timedelta(hours=3),
        reported=restart - timedelta(hours=3),
    )

    assert queue.reconcile_interrupted_jobs() == 1

    process = _process(client, process_id)
    assert process.status == RunStatus.ERROR
    assert process.end_time == started


def test_retrying_a_failed_turn_clears_its_end_time(client: TestClient):
    process_id = _turn(client)
    with pytest.raises(JobError):
        GenerativeJob(generative_process_id=process_id).run()
    assert _process(client, process_id).end_time is not None

    response = client.post(f"/api/v1/generative-process/{process_id}/retry")

    assert response.status_code == 200, response.text
    assert response.json()["end_time"] is None
    assert _process(client, process_id).end_time is None
