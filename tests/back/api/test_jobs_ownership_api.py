"""Who can enqueue which jobs, and who sees and cancels them.

Jobs are inserted straight into the queue's ``task_copy`` table with an
owner, so the tests do not need to run real jobs.
"""

import itertools
import json
import sqlite3
import uuid

import pytest

PASSWORD = "secret-pass-123"
_counter = itertools.count()


def _register(client):
    username = f"jobuser{next(_counter)}"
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
    return {"id": response.json()["id"], "username": username}


def _login(client, username, password=PASSWORD):
    client.cookies.clear()
    response = client.post(
        "/api/v1/auth/login", json={"identifier": username, "password": password}
    )
    assert response.status_code == 200, response.text


def _login_as_admin(client):
    config = client.app.container["config"]
    password = config["ADMIN_PASSWORD_PATH"].read_text(encoding="utf-8").strip()
    _login(client, config["ADMIN_USERNAME"], password)


def _add_job(client, owner_id, status="finished"):
    """Insert a job row owned by ``owner_id`` (None: enqueued before owners)."""
    job_id = str(uuid.uuid4())
    queue = client.app.container["job_queue"]
    with sqlite3.connect(queue.db_path) as conn:
        conn.execute(
            "INSERT INTO task_copy (id, task_type, job_name, status, owner_user_id) "
            "VALUES (?, ?, ?, ?, ?)",
            (job_id, "DummyJob", "Dummy", status, owner_id),
        )
    return job_id


@pytest.fixture
def people(client):
    alice, bob = _register(client), _register(client)
    yield alice, bob
    client.cookies.clear()


def _listed(client):
    return {job["id"] for job in client.get("/api/v1/job/").json()}


# Enqueuing


@pytest.mark.parametrize(
    "job_type", ["SyncComponentsJob", "UpdateDownloadJob", "HoldoutSplitter", "Nope"]
)
def test_only_the_jobs_the_app_uses_can_be_enqueued(client, people, job_type):
    _login(client, people[0]["username"])

    response = client.post(
        "/api/v1/job/", data={"job_type": job_type, "kwargs": json.dumps({})}
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "Unknown job type"


# Seeing jobs


def test_users_only_see_their_jobs(client, people):
    alice, bob = people
    mine = _add_job(client, alice["id"])
    theirs = _add_job(client, bob["id"])
    old = _add_job(client, None)

    _login(client, alice["username"])
    listed = _listed(client)
    changed = {j["id"] for j in client.get("/api/v1/job/changes").json()["jobs"]}

    for jobs in (listed, changed):
        assert mine in jobs
        assert theirs not in jobs
        assert old not in jobs


@pytest.mark.parametrize("path", ["/api/v1/job/status/{}", "/api/v1/job/{}/details"])
def test_another_users_job_looks_missing(client, people, path):
    alice, bob = people
    theirs = _add_job(client, bob["id"])
    mine = _add_job(client, alice["id"])

    _login(client, alice["username"])

    assert client.get(path.format(theirs)).status_code == 404
    assert client.get(path.format(mine)).status_code == 200


def test_administrators_see_every_job(client, people):
    alice, bob = people
    jobs = {_add_job(client, alice["id"]), _add_job(client, bob["id"])}
    old = _add_job(client, None)

    _login_as_admin(client)

    assert jobs | {old} <= _listed(client)
    assert client.get(f"/api/v1/job/status/{old}").status_code == 200


# Cancelling


def test_users_cannot_cancel_another_users_job(client, people):
    alice, bob = people
    theirs = _add_job(client, bob["id"], status="not_started")

    _login(client, alice["username"])

    assert client.delete(f"/api/v1/job/{theirs}").status_code == 404
    _login(client, bob["username"])
    assert client.get(f"/api/v1/job/status/{theirs}").json()["status"] == (
        "not_started"
    )


def test_cancelling_all_only_reaches_the_users_jobs(client, people, monkeypatch):
    alice, bob = people
    mine = _add_job(client, alice["id"], status="not_started")
    theirs = _add_job(client, bob["id"], status="not_started")
    cancelled = []
    queue = client.app.container["job_queue"]
    monkeypatch.setattr(queue, "cancel", lambda job_id, **_: cancelled.append(job_id))

    _login(client, alice["username"])
    response = client.delete("/api/v1/job/all")

    assert response.status_code == 200
    assert mine in cancelled
    assert theirs not in cancelled
