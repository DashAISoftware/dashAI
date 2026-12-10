"""``POST /api/v1/job/`` builds only the jobs the app creates.

The job name comes from the request. Looking it up in the whole component
registry let a client build any registered class (internal jobs, models,
converters) with its own arguments, running its constructor before anything
failed. Only the app's jobs are accepted now, refused before they are built.
"""

import json

import pytest
from fastapi.testclient import TestClient

from DashAI.back.job.update_download_job import UpdateDownloadJob


@pytest.fixture
def built(monkeypatch):
    """Record every time ``UpdateDownloadJob`` is built."""
    calls = []
    original = UpdateDownloadJob.__init__

    def record(self, *args, **kwargs):
        calls.append(kwargs)
        original(self, *args, **kwargs)

    monkeypatch.setattr(UpdateDownloadJob, "__init__", record)
    return calls


def _post(client, job_type, kwargs):
    return client.post(
        "/api/v1/job/",
        data={"job_type": job_type, "kwargs": json.dumps(kwargs)},
    )


def test_an_internal_job_is_refused_before_it_is_built(client: TestClient, built):
    response = _post(client, "UpdateDownloadJob", {"directory": "/tmp/anything"})

    assert response.status_code == 400
    assert built == []


def test_a_component_that_is_not_a_job_is_refused(client: TestClient):
    response = _post(client, "LinearRegression", {})

    assert response.status_code == 400


def test_an_unknown_name_is_refused(client: TestClient):
    response = _post(client, "NotAJobAtAll", {})

    assert response.status_code == 400


def test_an_upload_for_an_internal_job_is_refused(client: TestClient, built):
    response = client.post(
        "/api/v1/job/",
        files={"file": ("data.csv", b"a,b\n1,2\n")},
        data={"job_type": "UpdateDownloadJob", "kwargs": json.dumps({})},
        headers={"filename": "data.csv"},
    )

    assert response.status_code == 400
    assert built == []


# --------------------------------------------------------------------------- #
# Paths are set by the server, never taken from the request
# --------------------------------------------------------------------------- #


@pytest.fixture
def dataset_job_kwargs(monkeypatch):
    """Record what ``DatasetJob`` is built with, and stop it there.

    Delivery fails on purpose, so the job is never queued or run.
    """
    from DashAI.back.job.base_job import JobError
    from DashAI.back.job.dataset_job import DatasetJob

    calls = []
    original = DatasetJob.__init__

    def record(self, *args, **kwargs):
        calls.append(kwargs)
        original(self, *args, **kwargs)

    def refuse(self):
        raise JobError("stopped by the test")

    monkeypatch.setattr(DatasetJob, "__init__", record)
    monkeypatch.setattr(DatasetJob, "set_status_as_delivered", refuse)
    return calls


def _flatten(kwargs):
    return {**kwargs, **kwargs.get("kwargs", {})}


def test_client_paths_are_dropped(client: TestClient, dataset_job_kwargs, tmp_path):
    keep = tmp_path / "keep"
    keep.mkdir()
    kwargs = {
        "dataset_id": 1,
        "file_path": "/etc/hosts",
        "temp_dir": str(keep),
        "filename": "hosts",
        "kwargs": {"file_path": "/etc/hosts", "temp_dir": str(keep)},
    }

    _post(client, "DatasetJob", kwargs)

    [received] = dataset_job_kwargs
    seen = _flatten(received)
    assert not {"file_path", "temp_dir", "filename"} & set(seen)
    assert keep.exists()


def test_an_upload_uses_the_server_path_not_the_client_one(
    client: TestClient, dataset_job_kwargs
):
    client.post(
        "/api/v1/job/",
        files={"file": ("data.csv", b"a,b\n1,2\n")},
        data={
            "job_type": "DatasetJob",
            "kwargs": json.dumps({"dataset_id": 1, "file_path": "/etc/hosts"}),
        },
        headers={"filename": "data.csv"},
    )

    [received] = dataset_job_kwargs
    assert received["file_path"] != "/etc/hosts"
    assert received["file_path"].startswith(received["temp_dir"])


@pytest.mark.parametrize("url", ["/etc/hosts", "file:///etc/hosts", "C:\\secret.csv"])
def test_a_url_that_is_not_http_is_refused(client: TestClient, dataset_job_kwargs, url):
    response = _post(client, "DatasetJob", {"dataset_id": 1, "url": url})

    assert response.status_code == 400
    assert dataset_job_kwargs == []


def test_an_http_url_is_accepted(client: TestClient, dataset_job_kwargs):
    _post(client, "DatasetJob", {"dataset_id": 1, "url": "https://example.com/d.csv"})

    [received] = dataset_job_kwargs
    assert received["url"] == "https://example.com/d.csv"


def test_manual_input_cannot_name_a_file(client: TestClient):
    kwargs = {
        "prediction_id": 1,
        "manual_input_data": [{"image": {"__image_file__": "/etc/hosts"}}],
    }

    response = _post(client, "PredictJob", kwargs)

    assert response.status_code == 400


@pytest.mark.parametrize("selected", ["../outside.txt", "/etc/hosts"])
def test_a_selected_file_outside_the_download_is_refused(tmp_path, selected):
    from DashAI.back.job.base_job import JobError
    from DashAI.back.units.datafile_source import resolve_source_file

    download = tmp_path / "download"
    download.mkdir()

    with pytest.raises(JobError):
        resolve_source_file(str(download), selected)


def test_a_selected_file_inside_the_download_is_kept(tmp_path):
    from DashAI.back.units.datafile_source import resolve_source_file

    download = tmp_path / "download"
    (download / "docs").mkdir(parents=True)

    chosen = resolve_source_file(str(download), "docs/notes.txt")

    assert chosen == str(download / "docs" / "notes.txt")
