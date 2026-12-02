"""Model sessions and notebooks belong to the project they are created in.

Both are created and listed with a ``project_id`` query parameter. Their
dataset must be of that project or universal, and session names are unique
inside a project, not across the instance.
"""

import itertools
import json

import pytest
from sqlalchemy import select

from DashAI.back.dependencies.database.models import (
    Dataset,
    Project,
    Role,
    User,
    UserRoleProject,
)

PASSWORD = "secret-pass-123"
_counter = itertools.count()

SESSION_PARAMS = {
    "task_name": "TabularClassificationTask",
    "input_columns": ["SepalLengthCm", "SepalWidthCm", "PetalLengthCm", "PetalWidthCm"],
    "output_columns": ["Species"],
    "train_metrics": [],
    "validation_metrics": [],
    "test_metrics": [],
    "evaluation_strategy": "HoldoutEvaluationStrategy",
    "splits": json.dumps(
        {
            "train": 0.5,
            "test": 0.2,
            "validation": 0.3,
            "is_random": True,
            "has_changed": True,
            "seed": 42,
            "shuffle": True,
            "stratify": False,
        }
    ),
}


def _login(client, username):
    client.cookies.clear()
    response = client.post(
        "/api/v1/auth/login", json={"identifier": username, "password": PASSWORD}
    )
    assert response.status_code == 200, response.text


def _project(db, members):
    """A project with ``members``, a list of (username, role uid) pairs."""
    project = Project(name=f"Scoped {next(_counter)}")
    db.add(project)
    db.flush()
    for username, role_uid in members:
        user = db.execute(select(User).where(User.username == username)).scalar_one()
        role = db.execute(select(Role).where(Role.uid == role_uid)).scalar_one()
        db.add(UserRoleProject(user_id=user.id, project_id=project.id, role_id=role.id))
    return project.id


@pytest.fixture(scope="module")
def projects(client):
    """Two projects owned by the default member; a reader in the first one.

    Also a dataset row in a third project nobody belongs to.
    """
    reader = f"scopedreader{next(_counter)}"
    client.cookies.clear()
    response = client.post(
        "/api/v1/auth/register",
        json={
            "username": reader,
            "email": f"{reader}@example.com",
            "password": PASSWORD,
            "social_name": reader,
        },
    )
    assert response.status_code == 201, response.text

    with client.app.container["session_factory"]() as db:
        first = _project(db, [("testmember", "owner"), (reader, "reader")])
        second = _project(db, [("testmember", "owner")])
        foreign = _project(db, [])
        foreign_dataset = Dataset(name="foreign", file_path="", project_id=foreign)
        db.add(foreign_dataset)
        db.commit()
        foreign_dataset_id = foreign_dataset.id

    _login(client, "testmember")
    yield {
        "first": first,
        "second": second,
        "reader": reader,
        "foreign_dataset": foreign_dataset_id,
    }
    _login(client, "testmember")


def _create_session(client, project_id, dataset_id, name=None):
    return client.post(
        "/api/v1/model-session/",
        params={"project_id": project_id},
        json={
            **SESSION_PARAMS,
            "dataset_id": dataset_id,
            "name": name or f"scoped_session{next(_counter)}",
        },
    )


def _create_notebook(client, project_id, dataset_id):
    return client.post(
        "/api/v1/notebook/",
        params={"project_id": project_id},
        json={"name": "scoped", "dataset_id": dataset_id},
    )


def _listed(client, path, project_id):
    response = client.get(path, params={"project_id": project_id})
    assert response.status_code == 200, response.text
    return {item["id"] for item in response.json()}


# Creating


@pytest.mark.parametrize("create", [_create_session, _create_notebook])
def test_created_in_the_given_project(client, projects, dataset_1, create):
    response = create(client, projects["first"], dataset_1.id)

    assert response.status_code == 201, response.text
    assert response.json()["project_id"] == projects["first"]


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/api/v1/model-session/", {**SESSION_PARAMS, "name": "no_project"}),
        ("/api/v1/notebook/", {"name": "no_project"}),
    ],
)
def test_a_project_is_required(client, projects, dataset_1, path, body):
    response = client.post(path, json={**body, "dataset_id": dataset_1.id})

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["query", "project_id"]


@pytest.mark.parametrize("create", [_create_session, _create_notebook])
def test_readers_cannot_create(client, projects, dataset_1, create):
    _login(client, projects["reader"])

    response = create(client, projects["first"], dataset_1.id)
    _login(client, "testmember")

    assert response.status_code == 403


@pytest.mark.parametrize("create", [_create_session, _create_notebook])
def test_another_projects_dataset_looks_missing(client, projects, create):
    response = create(client, projects["first"], projects["foreign_dataset"])

    assert response.status_code == 404
    assert response.json()["detail"] == "Dataset not found"


# Listing


@pytest.mark.parametrize(
    ("create", "path"),
    [
        (_create_session, "/api/v1/model-session/"),
        (_create_notebook, "/api/v1/notebook/"),
    ],
)
def test_lists_only_show_the_projects_own(client, projects, dataset_1, create, path):
    mine = create(client, projects["first"], dataset_1.id).json()["id"]
    theirs = create(client, projects["second"], dataset_1.id).json()["id"]

    listed = _listed(client, path, projects["first"])

    assert mine in listed
    assert theirs not in listed


@pytest.mark.parametrize("path", ["/api/v1/model-session/", "/api/v1/notebook/"])
def test_lists_need_a_project_the_user_enters(client, projects, path):
    _login(client, projects["reader"])

    response = client.get(path, params={"project_id": projects["second"]})
    _login(client, "testmember")

    assert response.status_code == 404


# Session names


def test_session_names_are_unique_inside_a_project(client, projects, dataset_1):
    name = f"shared_name{next(_counter)}"

    first = _create_session(client, projects["first"], dataset_1.id, name)
    again = _create_session(client, projects["first"], dataset_1.id, name)
    elsewhere = _create_session(client, projects["second"], dataset_1.id, name)

    assert first.status_code == 201, first.text
    assert again.status_code == 409
    assert elsewhere.status_code == 201, elsewhere.text


def test_renaming_only_clashes_inside_the_project(client, projects, dataset_1):
    taken = f"taken{next(_counter)}"
    _create_session(client, projects["second"], dataset_1.id, taken)
    sibling = f"sibling{next(_counter)}"
    _create_session(client, projects["first"], dataset_1.id, sibling)
    session_id = _create_session(client, projects["first"], dataset_1.id).json()["id"]

    renamed = client.patch(
        f"/api/v1/model-session/{session_id}", params={"name": taken}
    )
    clash = client.patch(
        f"/api/v1/model-session/{session_id}", params={"name": sibling}
    )

    assert renamed.status_code == 200, renamed.text
    assert clash.status_code == 409
