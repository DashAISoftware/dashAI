import os
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from DashAI.back.dependencies.database.models import LoadedModel

ENQUEUED_AT = datetime(2024, 3, 5, 7, 33, 33, tzinfo=timezone.utc)
LAST_UPDATE = datetime(2024, 3, 5, 7, 33, 34, 889000, tzinfo=timezone.utc)


def _stored(instant: datetime) -> str:
    return instant.strftime(f"%Y-%m-%d %H:%M:%S.{instant.microsecond // 1000:03d}")


def _as_utc(value: str) -> datetime:
    assert value.endswith("Z"), value
    return datetime.fromisoformat(value)


def _write_task_row(
    client: TestClient,
    last_update: str,
    enqueued_at: str = "2024-03-05 07:33:33",
) -> str:
    job_id = uuid.uuid4().hex
    queue = client.app.container["job_queue"]
    with sqlite3.connect(queue.db_path) as conn:
        conn.execute(
            "INSERT INTO task_copy "
            "(id, task_type, job_name, enqueued_at, status, last_update) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (job_id, "ModelJob", "utc test", enqueued_at, "finished", last_update),
        )
    return job_id


@pytest.mark.parametrize("path", ["/api/v1/job/", "/api/v1/job/changes"])
def test_job_lists_send_queue_times_in_utc_with_z(client: TestClient, path: str):
    job_id = _write_task_row(client, last_update=_stored(LAST_UPDATE))

    body = client.get(path).json()
    jobs = body["jobs"] if isinstance(body, dict) else body
    job = next(job for job in jobs if job["id"] == job_id)

    assert _as_utc(job["enqueued_at"]) == ENQUEUED_AT
    assert _as_utc(job["last_update"]) == LAST_UPDATE


def test_job_status_sends_its_last_update_in_utc_with_z(client: TestClient):
    job_id = _write_task_row(client, last_update=_stored(LAST_UPDATE))

    job_status = client.get(f"/api/v1/job/status/{job_id}").json()

    assert _as_utc(job_status["updated"]) == LAST_UPDATE


def test_job_changes_cursor_is_the_current_utc_time_with_z(client: TestClient):
    before = datetime.now(timezone.utc) - timedelta(milliseconds=1)
    body = client.get("/api/v1/job/changes").json()
    after = datetime.now(timezone.utc)

    assert before <= _as_utc(body["cursor"]) <= after
    assert before <= _as_utc(body["server_now"]) <= after


@pytest.mark.parametrize(
    "sent_back",
    [
        lambda cursor: cursor,
        lambda cursor: cursor.removesuffix("Z").replace("T", " "),
    ],
    ids=["with_z", "without_z"],
)
def test_job_changes_cursor_sent_back_returns_only_later_jobs(
    client: TestClient, sent_back
):
    cursor = client.get("/api/v1/job/changes").json()["cursor"]
    instant = _as_utc(cursor)
    earlier = _write_task_row(
        client, last_update=_stored(instant - timedelta(seconds=1))
    )
    later = _write_task_row(client, last_update=_stored(instant + timedelta(seconds=1)))

    jobs = client.get(
        "/api/v1/job/changes", params={"since": sent_back(cursor)}
    ).json()["jobs"]
    job_ids = {job["id"] for job in jobs}

    assert later in job_ids
    assert earlier not in job_ids


def test_loaded_models_send_their_times_in_utc_with_z(client: TestClient):
    loaded_at = datetime(2024, 3, 5, 7, 30, 0, 123456)
    last_used_at = datetime(2024, 3, 5, 7, 33, 34, 889000)
    with client.app.container["session_factory"]() as db:
        db.add(
            LoadedModel(
                worker_pid=os.getpid(),
                slot="model",
                key=uuid.uuid4().hex,
                label="utc test",
                loaded_at=loaded_at,
                last_used_at=last_used_at,
            )
        )
        db.commit()

    models = client.get("/api/v1/loaded-models/").json()
    model = next(model for model in models if model["label"] == "utc test")

    assert _as_utc(model["loaded_at"]) == loaded_at.replace(tzinfo=timezone.utc)
    assert _as_utc(model["last_used_at"]) == last_used_at.replace(tzinfo=timezone.utc)
