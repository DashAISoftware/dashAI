"""Who may use a model session and its runs.

A model session belongs to a project, and so do its runs. Reading them
needs ``models.read`` there, creating and changing them ``models.write`` and
deleting them ``models.delete``. Projects the user cannot enter look
missing; sessions without a project are for administrators only.
"""

import itertools
from types import SimpleNamespace

import pytest
from sqlalchemy import select
from starlette.testclient import WebSocketDenialResponse

from DashAI.back.core.enums.status import RunStatus
from DashAI.back.dependencies.database.models import (
    Dataset,
    ModelSession,
    Project,
    Role,
    Run,
    UserRoleProject,
)
from tests.back.api.member_project import member_project_id

PASSWORD = "secret-pass-123"
_counter = itertools.count()

NEW_RUN = {
    "model_name": "KNeighborsClassifier",
    "name": "access_run",
    "parameters": {},
    "optimizer_name": "",
    "optimizer_parameters": {},
    "goal_metric": "",
}


def _register(client, prefix):
    username = f"{prefix}{next(_counter)}"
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


def _session(db, dataset_id, project_id):
    """A model session with one finished run."""
    session = ModelSession(
        dataset_id=dataset_id,
        project_id=project_id,
        name=f"access_session{next(_counter)}",
        task_name="TabularClassificationTask",
        input_columns=[],
        output_columns=[],
        evaluation_strategy="holdout",
        splits={},
    )
    db.add(session)
    db.flush()
    run = Run(
        model_session_id=session.id,
        model_name="KNeighborsClassifier",
        parameters={},
        optimizer_name="",
        optimizer_parameters={},
        goal_metric="",
        name=f"access_run{next(_counter)}",
        status=RunStatus.FINISHED,
    )
    db.add(run)
    db.flush()
    return SimpleNamespace(id=session.id, run=run.id)


@pytest.fixture(scope="module")
def sessions(client, dataset_1):
    """Sessions of the default member's project, of another and of none.

    ``reader`` and ``collaborator`` are members of the default member's
    project with those roles; ``outsider`` belongs to no project. The other
    project also has a dataset.
    """
    project_id = member_project_id(client)
    people = SimpleNamespace(
        reader=_register(client, "msreader"),
        collaborator=_register(client, "mscollaborator"),
        outsider=_register(client, "msoutsider"),
    )
    with client.app.container["session_factory"]() as db:
        roles = {r.uid: r.id for r in db.execute(select(Role)).scalars()}
        for name in ("reader", "collaborator"):
            db.add(
                UserRoleProject(
                    user_id=getattr(people, name)["id"],
                    project_id=project_id,
                    role_id=roles[name],
                )
            )
        foreign = Project(name=f"Foreign sessions {next(_counter)}")
        db.add(foreign)
        db.flush()
        foreign_dataset = Dataset(
            name=f"foreign_dataset{next(_counter)}",
            file_path=dataset_1.file_path,
            project_id=foreign.id,
        )
        db.add(foreign_dataset)
        db.flush()

        s = SimpleNamespace(
            people=people,
            project_id=project_id,
            universal_dataset=dataset_1.id,
            foreign_dataset=foreign_dataset.id,
            mine=_session(db, dataset_1.id, project_id),
            foreign=_session(db, dataset_1.id, foreign.id),
            legacy=_session(db, dataset_1.id, None),
        )
        db.commit()

    def new():
        with client.app.container["session_factory"]() as db:
            created = _session(db, dataset_1.id, project_id)
            db.commit()
        return created

    s.new = new
    yield s
    _login(client, "testmember")


def _read_requests(ms):
    return [
        ("GET", f"/api/v1/model-session/{ms.id}", None),
        ("GET", f"/api/v1/run/?model_session_id={ms.id}", None),
        ("GET", f"/api/v1/run/{ms.run}", None),
        ("GET", f"/api/v1/run/{ms.run}/operations/count", None),
    ]


def _write_requests(ms):
    return [
        ("PATCH", f"/api/v1/model-session/{ms.id}?name=renamed{ms.id}", None),
        ("POST", "/api/v1/run/", {**NEW_RUN, "model_session_id": ms.id}),
        ("PATCH", f"/api/v1/run/{ms.run}", {"run_name": "renamed"}),
        ("PATCH", f"/api/v1/run/{ms.run}/reset", None),
    ]


def _delete_requests(ms):
    return [
        ("DELETE", f"/api/v1/run/{ms.run}/operations", None),
        ("DELETE", f"/api/v1/run/{ms.run}", None),
        ("DELETE", f"/api/v1/model-session/{ms.id}", None),
    ]


def _send(client, method, url, body):
    return client.request(method, url, json=body)


# Projects the user cannot enter


def test_sessions_of_other_projects_look_missing(client, sessions):
    _login(client, sessions.people.outsider["username"])
    ms = sessions.mine

    requests = [
        *_read_requests(ms),
        *_write_requests(ms),
        *_delete_requests(ms),
        ("GET", f"/api/v1/run/plot/{ms.run}/1", None),
        ("GET", f"/api/v1/run/{ms.run}/fold-metrics", None),
        ("GET", f"/api/v1/run/{ms.run}/outer-averaged-metrics", None),
    ]
    for method, url, body in requests:
        response = _send(client, method, url, body)
        assert response.status_code == 404, (method, url, response.text)


# Reading


def test_readers_read_sessions_but_do_not_change_them(client, sessions):
    _login(client, sessions.people.reader["username"])
    ms = sessions.mine

    for method, url, body in _read_requests(ms):
        response = _send(client, method, url, body)
        assert response.status_code == 200, (method, url, response.text)

    for method, url, body in [*_write_requests(ms), *_delete_requests(ms)]:
        response = _send(client, method, url, body)
        assert response.status_code == 403, (method, url, response.text)


def test_live_metrics_follow_the_run_project(client, sessions):
    ms = sessions.mine
    path = f"/api/v1/metrics/ws/{ms.run}"

    _login(client, sessions.people.reader["username"])
    # The run is finished: its metrics are sent once and the socket closes
    with client.websocket_connect(path) as socket:
        assert socket.receive_json() == {"run_status": "FINISHED"}

    _login(client, sessions.people.outsider["username"])
    with (
        pytest.raises(WebSocketDenialResponse) as denied,
        client.websocket_connect(path),
    ):
        pass
    assert denied.value.status_code == 404


# Changing and deleting


def test_collaborators_change_sessions_but_do_not_delete_them(client, sessions):
    ms = sessions.new()
    _login(client, sessions.people.collaborator["username"])

    for method, url, body in _write_requests(ms):
        response = _send(client, method, url, body)
        assert response.status_code in (200, 201), (method, url, response.text)

    for method, url, body in _delete_requests(ms):
        response = _send(client, method, url, body)
        assert response.status_code == 403, (method, url, response.text)


def test_owners_delete_sessions_and_runs(client, sessions):
    ms = sessions.new()
    _login(client, "testmember")

    for method, url, body in _delete_requests(ms):
        response = _send(client, method, url, body)
        assert response.status_code in (200, 204), (method, url, response.text)
    assert client.get(f"/api/v1/model-session/{ms.id}").status_code == 404


def test_bulk_delete_needs_delete_on_every_session(client, sessions):
    ms = sessions.new()
    _login(client, sessions.people.collaborator["username"])

    response = client.request("DELETE", "/api/v1/model-session/", json={"ids": [ms.id]})
    assert response.status_code == 403, response.text

    _login(client, "testmember")
    assert client.get(f"/api/v1/model-session/{ms.id}").status_code == 200


def test_bulk_delete_skips_sessions_of_other_projects(client, sessions):
    ms = sessions.new()
    _login(client, "testmember")

    response = client.request(
        "DELETE", "/api/v1/model-session/", json={"ids": [ms.id, sessions.foreign.id]}
    )
    assert response.status_code == 204, response.text

    assert client.get(f"/api/v1/model-session/{ms.id}").status_code == 404
    with client.app.container["session_factory"]() as db:
        assert db.get(ModelSession, sessions.foreign.id) is not None


# The dataset of a session


def test_a_session_moves_only_to_its_project_or_universal_data(client, sessions):
    ms = sessions.new()
    _login(client, "testmember")
    url = f"/api/v1/model-session/{ms.id}"

    response = client.patch(url, params={"dataset_id": sessions.foreign_dataset})
    assert response.status_code == 404, response.text
    response = client.patch(url, params={"dataset_id": sessions.universal_dataset})
    assert response.status_code == 200, response.text


def test_the_wizard_checks_follow_the_rule_of_creation(client, sessions):
    bodies = {
        "/api/v1/model-session/validation": {
            "task_name": "TabularClassificationTask",
            "inputs_columns": [],
            "outputs_columns": [],
        },
        "/api/v1/model-session/preprocessing/structure": {
            "candidates": [],
            "output_columns": [],
            "steps": [],
        },
    }
    in_project = {"project_id": sessions.project_id}

    for url, body in bodies.items():
        _login(client, "testmember")
        response = client.post(
            url,
            params=in_project,
            json={**body, "dataset_id": sessions.foreign_dataset},
        )
        assert response.status_code == 404, (url, response.text)
        response = client.post(
            url, json={**body, "dataset_id": sessions.universal_dataset}
        )
        assert response.status_code == 422, (url, response.text)

        _login(client, sessions.people.reader["username"])
        response = client.post(
            url,
            params=in_project,
            json={**body, "dataset_id": sessions.universal_dataset},
        )
        assert response.status_code == 403, (url, response.text)


# Without a project


def test_sessions_without_a_project_are_for_administrators(client, sessions):
    ms = sessions.legacy
    requests = [
        *_read_requests(ms),
        ("GET", f"/api/v1/run/plot/{ms.run}/1", None),
        ("GET", f"/api/v1/run/{ms.run}/fold-metrics", None),
        ("GET", f"/api/v1/run/{ms.run}/outer-averaged-metrics", None),
    ]

    _login(client, "testmember")
    for method, url, body in requests:
        response = _send(client, method, url, body)
        assert response.status_code == 403, (method, url, response.text)

    _login_as_admin(client)
    for method, url, body in _read_requests(ms):
        response = _send(client, method, url, body)
        assert response.status_code == 200, (method, url, response.text)


def test_only_administrators_list_every_run(client, sessions):
    _login(client, "testmember")
    assert client.get("/api/v1/run/").status_code == 403

    _login_as_admin(client)
    response = client.get("/api/v1/run/")
    assert response.status_code == 200, response.text
    assert sessions.foreign.run in {run["id"] for run in response.json()}
