"""Pipelines have no project yet, so only pipelines.manage lets users in.

The queue is replaced so the enqueued jobs are only captured, never run.
"""

import itertools
import json
from types import SimpleNamespace

import pytest

PASSWORD = "secret-pass-123"
_counter = itertools.count()


def _login_as_member(client):
    username = f"pipeline_member{next(_counter)}"
    client.cookies.clear()
    response = client.post(
        "/api/v1/auth/register",
        json={
            "username": username,
            "email": f"{username}@example.com",
            "password": PASSWORD,
            "social_name": username,
        },
    )
    assert response.status_code == 201, response.text
    client.cookies.clear()
    response = client.post(
        "/api/v1/auth/login", json={"identifier": username, "password": PASSWORD}
    )
    assert response.status_code == 200, response.text


def _login_as_admin(client):
    config = client.app.container["config"]
    password = config["ADMIN_PASSWORD_PATH"].read_text(encoding="utf-8").strip()
    client.cookies.clear()
    response = client.post(
        "/api/v1/auth/login",
        json={"identifier": config["ADMIN_USERNAME"], "password": password},
    )
    assert response.status_code == 200, response.text


@pytest.fixture(autouse=True)
def enqueued(client, monkeypatch):
    """Capture the jobs put in the queue instead of running them."""
    jobs = []
    queue = client.app.container["job_queue"]

    def put(job):
        jobs.append(job)
        return SimpleNamespace(id="captured")

    monkeypatch.setattr(queue, "put", put)
    yield jobs
    client.cookies.clear()


def _enqueue_pipeline(client):
    return client.post(
        "/api/v1/job/",
        data={"job_type": "PipelineJob", "kwargs": json.dumps({"pipeline_id": 1})},
    )


@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("get", "/api/v1/pipelines/"),
        ("get", "/api/v1/pipelines/1"),
        ("post", "/api/v1/pipelines/"),
        ("delete", "/api/v1/pipelines/1"),
    ],
)
def test_members_cannot_use_pipelines(client, method, url):
    _login_as_member(client)
    response = getattr(client, method)(url)
    assert response.status_code == 403, response.text


def test_members_cannot_run_pipelines(client, enqueued):
    _login_as_member(client)
    response = _enqueue_pipeline(client)
    assert response.status_code == 403, response.text
    assert enqueued == []


def test_administrators_use_and_run_pipelines(client, enqueued):
    _login_as_admin(client)
    assert client.get("/api/v1/pipelines/").status_code == 200
    response = _enqueue_pipeline(client)
    assert response.status_code == 201, response.text
    assert len(enqueued) == 1


def test_only_administrators_have_the_permission(client):
    _login_as_admin(client)
    permissions = {p["uid"]: p for p in client.get("/api/v1/role/permissions").json()}
    assert permissions["pipelines.manage"]["instance"] is True
    roles = {r["uid"]: r for r in client.get("/api/v1/role/").json()}
    assert "pipelines.manage" in roles["admin"]["permissions"]
    for uid in ("member", "owner", "manager", "collaborator", "reader"):
        assert "pipelines.manage" not in roles[uid]["permissions"]
