"""Times stored as naive server local time are sent with the server's offset.

Rows keep naive local times, so a browser in another zone reads them as its own
local time. The API labels them with the server offset for that date, keeps
aware values and strings as they are, and sends naive UTC sources as UTC.
"""

import os
import sqlite3
import time
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.encoders import jsonable_encoder
from fastapi.testclient import TestClient

from DashAI.back.core.enums.metrics import LevelEnum, SplitEnum
from DashAI.back.core.enums.status import DatafileStatus, RunStatus
from DashAI.back.dependencies.database.models import (
    Datafile,
    GenerativeProcess,
    GenerativeSession,
    LoadedModel,
    Metric,
    ModelSession,
    Prediction,
    Run,
)

LOCAL = datetime(2024, 7, 5, 10, 30, 15, 123456)
TIMES = ("created", "last_modified", "delivery_time", "start_time", "end_time")


@pytest.fixture(autouse=True)
def _server_outside_utc(monkeypatch):
    if not hasattr(time, "tzset"):
        yield
        return
    monkeypatch.setenv("TZ", "America/Santiago")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def _assert_server_time(value: str, naive: datetime) -> None:
    sent = datetime.fromisoformat(value)
    assert sent.utcoffset() == naive.astimezone().utcoffset(), value
    assert sent == naive.astimezone(), value


def _add(client: TestClient, row):
    with client.app.container["session_factory"]() as db:
        db.add(row)
        db.commit()
        return row.id


def _model_session(client: TestClient) -> int:
    return _add(
        client,
        ModelSession(
            dataset_id=0,
            name=f"time zone {uuid.uuid4().hex[:8]}",
            task_name="TabularClassificationTask",
            evaluation_strategy="HoldoutEvaluationStrategy",
            splits="{}",
            column_roles={},
            created=LOCAL,
            last_modified=LOCAL,
        ),
    )


def _run(client: TestClient, huey_id: str | None = None) -> int:
    return _add(
        client,
        Run(
            model_session_id=_model_session(client),
            huey_id=huey_id,
            model_name="DummyClassifier",
            parameters={},
            optimizer_name="",
            optimizer_parameters={},
            goal_metric="Accuracy",
            name=f"time zone {uuid.uuid4().hex[:8]}",
            status=RunStatus.FINISHED,
            **dict.fromkeys(TIMES, LOCAL),
        ),
    )


def _generative_session(client: TestClient) -> int:
    return _add(
        client,
        GenerativeSession(
            task_name="TextToTextGenerationTask",
            model_name="time zone model",
            parameters={},
            name=f"time zone {uuid.uuid4().hex[:8]}",
            created=LOCAL,
            last_modified=LOCAL,
        ),
    )


def _chat_turn(client: TestClient) -> int:
    return _add(
        client,
        GenerativeProcess(
            session_id=_generative_session(client),
            status=RunStatus.FINISHED,
            **dict.fromkeys(TIMES, LOCAL),
        ),
    )


def _prediction(client: TestClient) -> int:
    return _add(client, Prediction(run_id=_run(client), **dict.fromkeys(TIMES, LOCAL)))


def _datafile(client: TestClient) -> int:
    return _add(
        client,
        Datafile(
            source_name="time zone source",
            dataset_id=uuid.uuid4().hex,
            name="time zone datafile",
            status=DatafileStatus.READY,
            created=LOCAL,
            last_modified=LOCAL,
        ),
    )


@pytest.mark.parametrize(
    ("make", "path", "fields"),
    [
        (_run, "/api/v1/run/{id}", TIMES),
        (_chat_turn, "/api/v1/generative-process/{id}", TIMES),
        (_generative_session, "/api/v1/generative-session/{id}", TIMES[:2]),
        (_model_session, "/api/v1/model-session/{id}", TIMES[:2]),
        (_prediction, "/api/v1/predict/?prediction_id={id}", TIMES),
        (_datafile, "/api/v1/datafile/{id}", TIMES[:2]),
    ],
    ids=[
        "run",
        "chat_turn",
        "generative_session",
        "model_session",
        "prediction",
        "datafile",
    ],
)
def test_stored_local_times_are_sent_with_the_server_offset(
    client: TestClient, make, path: str, fields: tuple
):
    response = client.get(path.format(id=make(client)))

    assert response.status_code == 200, response.text
    body = response.json()
    entity = body[0] if isinstance(body, list) else body
    for field in fields:
        _assert_server_time(entity[field], LOCAL)


def test_job_details_send_entity_times_with_offset_and_queue_time_in_utc(
    client: TestClient,
):
    huey_id = uuid.uuid4().hex
    _run(client, huey_id=huey_id)
    with sqlite3.connect(client.app.container["job_queue"].db_path) as conn:
        conn.execute(
            "INSERT INTO task_copy (id, task_type, job_name, status, last_update) "
            "VALUES (?, ?, ?, ?, ?)",
            (huey_id, "ModelJob", "time zone", "finished", "2024-07-05 13:30:15.123"),
        )

    details = client.get(f"/api/v1/job/{huey_id}/details").json()

    _assert_server_time(details["created_at"], LOCAL)
    _assert_server_time(details["last_modified"], LOCAL)
    updated = datetime.fromisoformat(details["updated"])
    if updated.tzinfo is None:
        updated = updated.replace(tzinfo=timezone.utc)
    assert updated == datetime(2024, 7, 5, 13, 30, 15, 123000, tzinfo=timezone.utc)


def test_live_metric_times_are_sent_with_the_server_offset(client: TestClient):
    run_id = _run(client)
    _add(
        client,
        Metric(
            run_id=run_id,
            split=SplitEnum.TRAIN,
            level=LevelEnum.LAST,
            name="Accuracy",
            value=1.0,
            step=1,
            timestamp=LOCAL,
        ),
    )

    with client.websocket_connect(f"/api/v1/metrics/ws/{run_id}") as websocket:
        payload = websocket.receive_json()

    [point] = payload["TRAIN"]["LAST"]["Accuracy"]
    _assert_server_time(point["timestamp"], LOCAL)


def test_loaded_model_utc_times_keep_their_instant(client: TestClient):
    stored_utc = datetime(2024, 7, 5, 13, 30, 15, 123456)
    label = f"time zone {uuid.uuid4().hex[:8]}"
    _add(
        client,
        LoadedModel(
            worker_pid=os.getpid(),
            slot="model",
            key=uuid.uuid4().hex,
            label=label,
            loaded_at=stored_utc,
            last_used_at=stored_utc,
        ),
    )

    models = client.get("/api/v1/loaded-models/").json()

    model = next(model for model in models if model["label"] == label)
    for field in ("loaded_at", "last_used_at"):
        sent = datetime.fromisoformat(model[field])
        assert sent.utcoffset() is not None, model[field]
        assert sent == stored_utc.replace(tzinfo=timezone.utc), model[field]


def test_encoder_labels_naive_times_and_keeps_aware_times_and_strings(
    client: TestClient,
):
    aware = datetime(2024, 7, 5, 10, 30, 15, tzinfo=timezone(timedelta(hours=9)))

    encoded = jsonable_encoder(
        {"naive": LOCAL, "aware": aware, "text": "2024-07-05T10:30:15"}
    )

    _assert_server_time(encoded["naive"], LOCAL)
    assert encoded["aware"] == "2024-07-05T10:30:15+09:00"
    assert encoded["text"] == "2024-07-05T10:30:15"
