"""Who may read or download data the routes reach by its folder on disk.

The path routes of ``/dataset`` take the folder of a dataset, a notebook or
a prediction's results. The folder is looked up among those rows, and the
row's project gives the permission.
"""

import itertools
import os
import shutil
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from DashAI.back.dependencies.database.models import (
    Dataset,
    ModelSession,
    Notebook,
    Prediction,
    Role,
    Run,
    UserRoleProject,
)
from tests.back.api.member_project import member_project_id

PASSWORD = "secret-pass-123"
_counter = itertools.count()

READ_ROUTES = ["/filter/", "/sample/file", "/file/info", "/types/file", "/file/"]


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


@pytest.fixture(scope="module")
def paths(client, dataset_1, tmp_path_factory):
    """Real data folders owned by each kind of row.

    The default member owns the project; ``reader`` and ``collaborator`` are
    members with those roles and ``outsider`` belongs to no project.
    """
    project_id = member_project_id(client)
    people = SimpleNamespace(
        reader=_register(client, "pathreader"),
        collaborator=_register(client, "pathcollaborator"),
        outsider=_register(client, "pathoutsider"),
    )
    copies = tmp_path_factory.mktemp("path_access")

    def copy():
        folder = copies / f"copy{next(_counter)}"
        shutil.copytree(dataset_1.file_path, folder)
        return str(folder)

    p = SimpleNamespace(people=people, universal=dataset_1.file_path)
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

        p.dataset = copy()
        db.add(Dataset(name="path_dataset", file_path=p.dataset, project_id=project_id))

        p.notebook = copy()
        p.legacy_notebook = copy()
        for folder, owner in ((p.notebook, project_id), (p.legacy_notebook, None)):
            db.add(
                Notebook(dataset_id=dataset_1.id, project_id=owner, file_path=folder)
            )

        session = ModelSession(
            dataset_id=dataset_1.id,
            project_id=project_id,
            name=f"path_session{next(_counter)}",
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
            model_name="DummyModel",
            parameters={},
            optimizer_name="",
            optimizer_parameters={},
            goal_metric="",
            name="path_run",
        )
        db.add(run)
        db.flush()
        p.prediction = copy()
        db.add(Prediction(run_id=run.id, results_path=p.prediction))
        db.commit()

    yield p
    _login(client, "testmember")


def _get(client, route, path):
    return client.get(f"/api/v1/dataset{route}", params={"path": path})


# Paths that are not data of any row


@pytest.mark.parametrize("route", [*READ_ROUTES, "/export/csv"])
def test_a_path_of_no_row_looks_missing(client, paths, route):
    _login(client, "testmember")
    # The same folder, written another way
    disguised = os.path.join(paths.notebook, "..", os.path.basename(paths.notebook))
    inside = os.path.join(paths.notebook, "dataset")

    for path in (os.path.abspath(os.sep), inside, disguised):
        assert _get(client, route, path).status_code == 404


# Reading


@pytest.mark.parametrize("route", READ_ROUTES)
@pytest.mark.parametrize("owner", ["dataset", "notebook", "prediction"])
def test_members_who_read_the_owner_read_its_data(client, paths, route, owner):
    path = getattr(paths, owner)

    _login(client, paths.people.reader["username"])
    assert _get(client, route, path).status_code == 200
    _login(client, paths.people.outsider["username"])
    assert _get(client, route, path).status_code == 404


def test_anyone_reads_universal_data(client, paths):
    _login(client, paths.people.outsider["username"])

    assert _get(client, "/sample/file", paths.universal).status_code == 200
    assert _get(client, "/export/csv", paths.universal).status_code == 200


def test_notebooks_without_a_project_are_for_administrators(client, paths):
    _login(client, "testmember")
    assert _get(client, "/sample/file", paths.legacy_notebook).status_code == 403

    _login_as_admin(client)
    assert _get(client, "/sample/file", paths.legacy_notebook).status_code == 200


# Downloading


@pytest.mark.parametrize("owner", ["dataset", "notebook", "prediction"])
def test_downloading_needs_export(client, paths, owner):
    path = getattr(paths, owner)

    _login(client, "testmember")
    assert _get(client, "/export/csv", path).status_code == 200
    for role in ("reader", "collaborator"):
        _login(client, getattr(paths.people, role)["username"])
        assert _get(client, "/export/csv", path).status_code == 403
