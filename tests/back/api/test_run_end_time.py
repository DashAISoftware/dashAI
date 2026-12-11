"""A run that ends in error or cancelled gets an end time, as a finished run does.

The run detail view shows how long a run took from its start and end times, so
a run left without an end time shows an unknown duration. Every path that ends
a run must set it, and resetting the run for a new training must clear it. A
run the application left running ends when it was last known to run, not when
the application started again, or its duration would span the time it was
closed.

The application queue runs jobs inline in these tests, so it cannot hold a job
long enough to interrupt it. These tests swap in a queue that is not
immediate, where an enqueued job waits in the Huey table until it is taken.
"""

import json
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update

from DashAI.back.core.enums.status import RunStatus
from DashAI.back.dependencies.database.models import Dataset, ModelSession, Run
from DashAI.back.dependencies.job_queues.huey_job_queue import HueyJobQueue
from tests.back.session_columns import xy_roles


@pytest.fixture(name="model_session_id", scope="module")
def create_model_session(client: TestClient, dataset_1: Dataset) -> int:
    with client.app.container["session_factory"]() as db:
        model_session = ModelSession(
            dataset_id=dataset_1.id,
            name=f"end_time_session_{uuid.uuid4().hex[:8]}",
            task_name="TabularClassificationTask",
            column_roles=xy_roles(["SepalLengthCm", "SepalWidthCm"], ["Species"]),
            train_metrics=["Accuracy"],
            validation_metrics=["Accuracy"],
            test_metrics=["Accuracy"],
            evaluation_strategy="HoldoutEvaluationStrategy",
            splits=json.dumps(
                {
                    "splitter_name": "HoldoutSplitter",
                    "train": 0.5,
                    "test": 0.2,
                    "validation": 0.3,
                    "is_random": True,
                    "has_changed": True,
                    "seed": 42,
                    "shuffle": True,
                    "stratify": False,
                    "splitType": "random",
                }
            ),
        )
        db.add(model_session)
        db.commit()
        return model_session.id


@pytest.fixture(name="held_queue")
def swap_in_a_queue_that_holds_jobs(client: TestClient, tmp_path):
    services = client.app.container._services
    previous = services["job_queue"]
    services["job_queue"] = HueyJobQueue(
        f"end_time_run_{uuid.uuid4().hex}", path_db=str(tmp_path)
    )
    yield services["job_queue"]
    services["job_queue"] = previous


def _started_training(
    client: TestClient, model_session_id: int, queue: HueyJobQueue
) -> tuple[int, str]:
    with client.app.container["session_factory"]() as db:
        run = Run(
            model_session_id=model_session_id,
            model_name="SVC",
            parameters={},
            optimizer_name="",
            optimizer_parameters={},
            goal_metric="",
            name=f"end_time_run_{uuid.uuid4().hex[:8]}",
        )
        db.add(run)
        db.commit()
        run_id = run.id
    response = client.post(
        "/api/v1/job/",
        data={"job_type": "ModelJob", "kwargs": json.dumps({"run_id": run_id})},
    )
    assert response.status_code == 201, response.text
    job_id = response.json()["id"]
    with sqlite3.connect(queue.db_path) as conn:
        conn.execute("DELETE FROM task")
        conn.execute("UPDATE task_copy SET status = 'started' WHERE id = ?", (job_id,))
    return run_id, job_id


def _run(client: TestClient, run_id: int) -> dict:
    response = client.get(f"/api/v1/run/{run_id}")
    assert response.status_code == 200, response.text
    return response.json()


def _local_time(value: str) -> datetime:
    """Read a time the API sent as the server's naive local time.

    Parameters
    ----------
    value : str
        An ISO 8601 time, with or without the server offset.

    Returns
    -------
    datetime
        The same time in the server's time zone, without tzinfo.
    """
    time = datetime.fromisoformat(value)
    if time.tzinfo is not None:
        time = time.astimezone().replace(tzinfo=None)
    return time


def _last_seen(
    client: TestClient,
    queue: HueyJobQueue,
    run_id: int,
    job_id: str,
    started: datetime,
    modified: datetime,
    reported: datetime,
) -> None:
    with client.app.container["session_factory"]() as db:
        db.execute(
            update(Run)
            .where(Run.id == run_id)
            .values(start_time=started, last_modified=modified)
        )
        db.commit()
    reported_utc = reported.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.000")
    with sqlite3.connect(queue.db_path) as conn:
        conn.execute(
            "UPDATE task_copy SET last_update = ? WHERE id = ?", (reported_utc, job_id)
        )


@pytest.mark.parametrize(
    ("modified_hours_ago", "reported_hours_ago"),
    [(3, 2), (2, 3)],
    ids=["the_job_reported_last", "the_run_was_updated_last"],
)
def test_a_run_interrupted_by_a_restart_ends_when_last_known_to_run(
    client: TestClient,
    model_session_id: int,
    held_queue: HueyJobQueue,
    modified_hours_ago: int,
    reported_hours_ago: int,
):
    restart = datetime.now().replace(microsecond=0)
    run_id, job_id = _started_training(client, model_session_id, held_queue)
    _last_seen(
        client,
        held_queue,
        run_id,
        job_id,
        started=restart - timedelta(hours=4),
        modified=restart - timedelta(hours=modified_hours_ago),
        reported=restart - timedelta(hours=reported_hours_ago),
    )

    assert held_queue.reconcile_interrupted_jobs() == 1

    run = _run(client, run_id)
    assert run["status"] == RunStatus.ERROR.value
    assert _local_time(run["end_time"]) == restart - timedelta(hours=2)


def test_a_run_interrupted_with_no_sign_of_life_after_its_start_ends_at_its_start(
    client: TestClient, model_session_id: int, held_queue: HueyJobQueue
):
    restart = datetime.now().replace(microsecond=0)
    started = restart - timedelta(hours=2)
    run_id, job_id = _started_training(client, model_session_id, held_queue)
    _last_seen(
        client,
        held_queue,
        run_id,
        job_id,
        started=started,
        modified=restart - timedelta(hours=3),
        reported=restart - timedelta(hours=3),
    )

    assert held_queue.reconcile_interrupted_jobs() == 1

    run = _run(client, run_id)
    assert run["status"] == RunStatus.ERROR.value
    assert _local_time(run["end_time"]) == started


def test_a_cancelled_run_gets_an_end_time(
    client: TestClient, model_session_id: int, held_queue: HueyJobQueue
):
    run_id, job_id = _started_training(client, model_session_id, held_queue)
    before = datetime.now()

    assert client.delete(f"/api/v1/job/{job_id}").status_code == 204

    run = _run(client, run_id)
    assert run["status"] == RunStatus.CANCELLED.value
    assert run["end_time"] is not None
    assert _local_time(run["end_time"]) >= before


def test_resetting_a_cancelled_run_clears_its_end_time(
    client: TestClient, model_session_id: int, held_queue: HueyJobQueue
):
    run_id, job_id = _started_training(client, model_session_id, held_queue)
    assert client.delete(f"/api/v1/job/{job_id}").status_code == 204
    assert _run(client, run_id)["end_time"] is not None

    response = client.patch(f"/api/v1/run/{run_id}/reset")

    assert response.status_code == 200, response.text
    assert response.json()["end_time"] is None
    assert _run(client, run_id)["end_time"] is None
