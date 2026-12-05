"""The kwargs a client sends with a job cannot point at the server's files.

Some kwargs name paths on the server's disk that jobs read (``file_path``) or
delete (``temp_dir``). Only the server may set them, after saving an upload.
"""

import itertools
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

_counter = itertools.count()


@pytest.fixture
def dataset_id(client, admin_project):
    response = client.post(
        f"/api/v1/dataset/?project_id={admin_project}",
        json={"name": f"kwargs_dataset_{next(_counter)}"},
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


@pytest.fixture
def enqueued(client, monkeypatch):
    """Capture the jobs put in the queue instead of running them."""
    jobs = []
    queue = client.app.container["job_queue"]

    def put(job):
        jobs.append(job)
        return SimpleNamespace(id="captured")

    monkeypatch.setattr(queue, "put", put)
    return jobs


def _enqueue(client, kwargs, job_type="DatasetJob"):
    return client.post(
        "/api/v1/job/", data={"job_type": job_type, "kwargs": json.dumps(kwargs)}
    )


def test_a_client_temp_dir_is_not_deleted(client, dataset_id, tmp_path):
    victim = tmp_path / "victim"
    victim.mkdir()
    (victim / "keep.txt").write_text("keep", encoding="utf-8")

    # The job runs right away in test mode and fails, since there is no data;
    # its cleanup is what used to delete the directory
    _enqueue(
        client,
        {"dataset_id": dataset_id, "url": "", "params": {}, "temp_dir": str(victim)},
    )

    assert (victim / "keep.txt").exists()


@pytest.mark.parametrize("key", ["file_path", "temp_dir", "filename", "n_sample"])
def test_the_server_only_kwargs_are_dropped(client, dataset_id, enqueued, key):
    response = _enqueue(client, {"dataset_id": dataset_id, key: "C:/elsewhere"})

    assert response.status_code == 201, response.text
    assert key not in enqueued[0].kwargs


def test_an_upload_keeps_the_path_the_server_saved(client, dataset_id, enqueued):
    response = client.post(
        "/api/v1/job/",
        headers={"filename": "data.csv"},
        data={
            "job_type": "DatasetJob",
            "kwargs": json.dumps({"dataset_id": dataset_id, "file_path": "C:/x"}),
        },
        files={"file": ("data.csv", b"a,b\n1,2\n", "text/csv")},
    )

    assert response.status_code == 201, response.text
    saved = Path(enqueued[0].kwargs["file_path"])
    assert saved.name == "data.csv"
    assert saved.read_bytes() == b"a,b\n1,2\n"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"manual_input_data": [{"image": {"__image_file__": "C:/photo.png"}}]},
        {"nested": {"deeper": [{"__image_file__": "C:/photo.png"}]}},
    ],
)
def test_a_client_image_file_marker_is_refused(client, enqueued, kwargs):
    response = _enqueue(client, {"prediction_id": 1, **kwargs}, "PredictJob")

    assert response.status_code == 422
    assert enqueued == []


def test_kwargs_must_be_an_object(client, enqueued):
    response = client.post(
        "/api/v1/job/", data={"job_type": "DatasetJob", "kwargs": "[1, 2]"}
    )

    assert response.status_code == 422
    assert enqueued == []


def test_nested_kwargs_are_filtered_too(client, dataset_id, enqueued):
    # BaseJob merges the kwargs nested under "kwargs" over the others
    response = _enqueue(
        client, {"dataset_id": dataset_id, "kwargs": {"temp_dir": "C:/elsewhere"}}
    )

    assert response.status_code == 201, response.text
    assert "temp_dir" not in enqueued[0].kwargs


def test_nested_kwargs_are_what_is_checked(client, dataset_id, enqueued):
    # A nested id replaces the outer one in the job, so it is the one checked
    response = _enqueue(
        client, {"dataset_id": dataset_id, "kwargs": {"dataset_id": 10**9}}
    )

    assert response.status_code == 404, response.text
    assert enqueued == []


def test_nested_kwargs_must_be_an_object(client, dataset_id, enqueued):
    response = _enqueue(client, {"dataset_id": dataset_id, "kwargs": [1]})

    assert response.status_code == 422
    assert enqueued == []
