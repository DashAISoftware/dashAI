"""A cancelled training run ends as cancelled, a failed one still as error.

The application queue runs jobs inline in these tests, so it cannot hold a
job long enough to cancel it. The cancel tests swap in a queue that is not
immediate, where an enqueued job waits in the Huey table until it is taken.
"""

import json
import sqlite3
import uuid

import pytest
from fastapi.testclient import TestClient

from DashAI.back.core.enums.status import RunStatus
from DashAI.back.dependencies.database.models import Dataset, ModelSession, Run
from DashAI.back.dependencies.job_queues.huey_job_queue import HueyJobQueue
from tests.back.session_columns import xy_roles


@pytest.fixture(name="model_session_id", scope="module")
def create_model_session(client: TestClient, dataset_1: Dataset) -> int:
    with client.app.container["session_factory"]() as db:
        model_session = ModelSession(
            dataset_id=dataset_1.id,
            name=f"cancel_session_{uuid.uuid4().hex[:8]}",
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
        f"cancel_run_{uuid.uuid4().hex}", path_db=str(tmp_path)
    )
    yield services["job_queue"]
    services["job_queue"] = previous


def _create_run(client: TestClient, model_session_id: int, model_name: str) -> int:
    with client.app.container["session_factory"]() as db:
        run = Run(
            model_session_id=model_session_id,
            model_name=model_name,
            parameters={},
            optimizer_name="",
            optimizer_parameters={},
            goal_metric="",
            name=f"cancel_run_{uuid.uuid4().hex[:8]}",
        )
        db.add(run)
        db.commit()
        return run.id


def _enqueue_training(client: TestClient, run_id: int) -> str:
    response = client.post(
        "/api/v1/job/",
        data={"job_type": "ModelJob", "kwargs": json.dumps({"run_id": run_id})},
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _run_status(client: TestClient, run_id: int) -> int:
    response = client.get(f"/api/v1/run/{run_id}")
    assert response.status_code == 200, response.text
    return response.json()["status"]


def _take_from_the_queue(queue: HueyJobQueue, job_id: str) -> None:
    with sqlite3.connect(queue.db_path) as conn:
        conn.execute("DELETE FROM task")
        conn.execute("UPDATE task_copy SET status = 'started' WHERE id = ?", (job_id,))


def test_cancelling_a_queued_training_leaves_the_run_cancelled(
    client: TestClient, model_session_id: int, held_queue: HueyJobQueue
):
    run_id = _create_run(client, model_session_id, "SVC")
    job_id = _enqueue_training(client, run_id)
    assert _run_status(client, run_id) == RunStatus.DELIVERED.value

    assert client.delete(f"/api/v1/job/{job_id}").status_code == 204

    assert _run_status(client, run_id) == RunStatus.CANCELLED.value


def test_cancelling_a_running_training_leaves_the_run_cancelled(
    client: TestClient, model_session_id: int, held_queue: HueyJobQueue
):
    run_id = _create_run(client, model_session_id, "SVC")
    job_id = _enqueue_training(client, run_id)
    _take_from_the_queue(held_queue, job_id)

    assert client.delete(f"/api/v1/job/{job_id}").status_code == 204

    assert _run_status(client, run_id) == RunStatus.CANCELLED.value


def test_a_training_killed_without_a_cancel_leaves_the_run_in_error(
    client: TestClient, model_session_id: int, held_queue: HueyJobQueue
):
    run_id = _create_run(client, model_session_id, "SVC")
    job_id = _enqueue_training(client, run_id)
    _take_from_the_queue(held_queue, job_id)

    assert held_queue.cancel(job_id, reason="killed") is True

    assert _run_status(client, run_id) == RunStatus.ERROR.value


def test_a_failing_training_still_leaves_the_run_in_error(
    client: TestClient, model_session_id: int
):
    run_id = _create_run(client, model_session_id, "ThereIsNoSuchModel")

    _enqueue_training(client, run_id)

    assert _run_status(client, run_id) == RunStatus.ERROR.value
