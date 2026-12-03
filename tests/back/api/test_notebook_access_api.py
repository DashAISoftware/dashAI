"""Who may use a notebook and the explorers and converters inside it.

A notebook belongs to a project, and so do its explorers and converters.
Reading them needs ``notebooks.read`` there, changing them
``notebooks.write`` and deleting a notebook ``notebooks.delete``. Projects
the user cannot enter look missing; notebooks without a project are for
administrators only.
"""

import itertools
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from DashAI.back.dependencies.database.models import (
    Converter,
    Explorer,
    Notebook,
    Project,
    Role,
    UserRoleProject,
)
from tests.back.api.member_project import member_project_id

PASSWORD = "secret-pass-123"
_counter = itertools.count()

CONVERTER = {"converter": "DummyConverter", "parameters": {}}
EXPLORER = {"columns": [], "parameters": {}, "exploration_type": "DescribeExplorer"}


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


def _notebook(db, dataset_id, project_id, folder):
    """A notebook with one explorer and one converter."""
    notebook = Notebook(
        dataset_id=dataset_id,
        project_id=project_id,
        file_path=str(folder),
        name=f"access_notebook{next(_counter)}",
    )
    db.add(notebook)
    db.flush()
    explorer = Explorer(
        notebook_id=notebook.id,
        columns=[],
        exploration_type="DescribeExplorer",
        parameters={},
    )
    converter = Converter(notebook_id=notebook.id, converter="Dummy", parameters={})
    db.add_all([explorer, converter])
    db.flush()
    return SimpleNamespace(id=notebook.id, explorer=explorer.id, converter=converter.id)


@pytest.fixture(scope="module")
def notebooks(client, dataset_1, tmp_path_factory):
    """Notebooks of the default member's project, of another and of none.

    ``reader`` and ``collaborator`` are members of the default member's
    project with those roles; ``outsider`` belongs to no project.
    """
    project_id = member_project_id(client)
    people = SimpleNamespace(
        reader=_register(client, "nbreader"),
        collaborator=_register(client, "nbcollaborator"),
        outsider=_register(client, "nboutsider"),
    )
    folders = tmp_path_factory.mktemp("notebook_access")

    def folder():
        path = folders / f"notebook{next(_counter)}"
        path.mkdir()
        return path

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
        foreign = Project(name=f"Foreign notebooks {next(_counter)}")
        db.add(foreign)
        db.flush()

        n = SimpleNamespace(
            people=people,
            project_id=project_id,
            mine=_notebook(db, dataset_1.id, project_id, folder()),
            foreign=_notebook(db, dataset_1.id, foreign.id, folder()),
            legacy=_notebook(db, dataset_1.id, None, folder()),
        )
        db.commit()

    def new():
        with client.app.container["session_factory"]() as db:
            created = _notebook(db, dataset_1.id, project_id, folder())
            db.commit()
        return created

    n.new = new
    yield n
    _login(client, "testmember")


def _read_requests(nb):
    return [
        ("GET", f"/api/v1/notebook/{nb.id}", None),
        ("GET", f"/api/v1/notebook/{nb.id}/explorers", None),
        ("GET", f"/api/v1/notebook/{nb.id}/converters", None),
        ("GET", f"/api/v1/explorer/{nb.explorer}/", None),
        ("GET", f"/api/v1/converter/{nb.converter}", None),
        ("GET", f"/api/v1/converter/notebook/{nb.id}", None),
    ]


def _write_requests(nb):
    return [
        ("PATCH", f"/api/v1/notebook/{nb.id}", {"name": "renamed"}),
        ("POST", "/api/v1/explorer/", {**EXPLORER, "notebook_id": nb.id}),
        (
            "PATCH",
            f"/api/v1/explorer/{nb.explorer}/",
            {"columns": [], "parameters": {}},
        ),
        ("DELETE", f"/api/v1/explorer/{nb.explorer}/", None),
        ("PUT", f"/api/v1/explorer/{nb.explorer}/results/", {"index": 0, "figure": {}}),
        ("DELETE", f"/api/v1/explorer/{nb.explorer}/results/override/0", None),
        ("POST", "/api/v1/converter/", {**CONVERTER, "notebook_id": nb.id}),
        ("DELETE", f"/api/v1/converter/{nb.converter}", None),
    ]


def _send(client, method, url, body):
    return client.request(method, url, json=body)


# Projects the user cannot enter


def test_notebooks_of_other_projects_look_missing(client, notebooks):
    _login(client, notebooks.people.outsider["username"])
    nb = notebooks.mine

    requests = [
        *_read_requests(nb),
        *_write_requests(nb),
        ("POST", f"/api/v1/explorer/{nb.explorer}/results/", {}),
        ("DELETE", f"/api/v1/notebook/{nb.id}", None),
    ]
    for method, url, body in requests:
        response = _send(client, method, url, body)
        assert response.status_code == 404, (method, url, response.text)


# Reading


def test_readers_read_notebooks_but_do_not_change_them(client, notebooks):
    _login(client, notebooks.people.reader["username"])
    nb = notebooks.mine

    for method, url, body in _read_requests(nb):
        response = _send(client, method, url, body)
        assert response.status_code == 200, (method, url, response.text)
    # It gets past the permission: the explorer has not run yet
    response = client.post(f"/api/v1/explorer/{nb.explorer}/results/", json={})
    assert response.status_code == 400, response.text

    for method, url, body in [
        *_write_requests(nb),
        ("DELETE", f"/api/v1/notebook/{nb.id}", None),
    ]:
        response = _send(client, method, url, body)
        assert response.status_code == 403, (method, url, response.text)


# Changing and deleting


def test_collaborators_change_notebooks_but_do_not_delete_them(client, notebooks):
    _login(client, notebooks.people.collaborator["username"])
    nb = notebooks.mine

    response = client.patch(f"/api/v1/notebook/{nb.id}", json={"name": "renamed"})
    assert response.status_code == 200, response.text
    response = client.put(
        f"/api/v1/explorer/{nb.explorer}/results/", json={"index": 0, "figure": {}}
    )
    assert response.status_code == 200, response.text
    response = client.post(
        "/api/v1/converter/", json={**CONVERTER, "notebook_id": nb.id}
    )
    assert response.status_code == 201, response.text

    response = client.delete(f"/api/v1/notebook/{nb.id}")
    assert response.status_code == 403, response.text


def test_owners_delete_notebooks(client, notebooks):
    nb = notebooks.new()
    _login(client, "testmember")

    assert client.delete(f"/api/v1/notebook/{nb.id}").status_code == 204
    assert client.get(f"/api/v1/notebook/{nb.id}").status_code == 404


def test_bulk_delete_needs_delete_on_every_notebook(client, notebooks):
    nb = notebooks.new()
    _login(client, notebooks.people.collaborator["username"])

    response = client.request("DELETE", "/api/v1/notebook/", json={"ids": [nb.id]})
    assert response.status_code == 403, response.text

    _login(client, "testmember")
    assert client.get(f"/api/v1/notebook/{nb.id}").status_code == 200


def test_bulk_delete_skips_notebooks_of_other_projects(client, notebooks):
    nb = notebooks.new()
    _login(client, "testmember")

    response = client.request(
        "DELETE", "/api/v1/notebook/", json={"ids": [nb.id, notebooks.foreign.id]}
    )
    assert response.status_code == 204, response.text

    assert client.get(f"/api/v1/notebook/{nb.id}").status_code == 404
    with client.app.container["session_factory"]() as db:
        assert db.get(Notebook, notebooks.foreign.id) is not None


# Without a project


def test_notebooks_without_a_project_are_for_administrators(client, notebooks):
    nb = notebooks.legacy

    _login(client, "testmember")
    for method, url, body in _read_requests(nb):
        response = _send(client, method, url, body)
        assert response.status_code == 403, (method, url, response.text)

    _login_as_admin(client)
    for method, url, body in _read_requests(nb):
        response = _send(client, method, url, body)
        assert response.status_code == 200, (method, url, response.text)


# Explorers across projects


def test_only_administrators_list_every_explorer(client, notebooks):
    _login(client, "testmember")
    assert client.get("/api/v1/explorer/").status_code == 403

    _login_as_admin(client)
    response = client.get("/api/v1/explorer/")
    assert response.status_code == 200, response.text
    assert notebooks.foreign.explorer in {e["id"] for e in response.json()}
