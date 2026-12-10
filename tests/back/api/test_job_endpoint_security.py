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
