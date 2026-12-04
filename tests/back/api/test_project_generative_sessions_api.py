"""Generative sessions belong to the project they are created in.

They are created and listed with a ``project_id`` query parameter, which
needs ``generative.write`` to create and ``generative.read`` to list.
Session names are unique inside a project, not across the instance.
"""

import itertools

import pytest
from sqlalchemy import select

from DashAI.back.dependencies.database.models import (
    GenerativeSession,
    Project,
    Role,
    User,
    UserRoleProject,
)

PASSWORD = "secret-pass-123"
URL = "/api/v1/generative-session/"
_counter = itertools.count()

SESSION_PARAMS = {
    "model_name": "StableDiffusion2",
    "task_name": "TextToImageGenerationTask",
    "parameters": {
        "num_inference_steps": 1,
        "model_name": "sd2-community/stable-diffusion-2",
        "guidance_scale": 6.0,
        "device": "CPU",
        "negative_prompt": "",
        "seed": 42,
        "width": 256,
        "height": 256,
        "num_images_per_prompt": 1,
    },
    "description": None,
}


def _login(client, username):
    client.cookies.clear()
    response = client.post(
        "/api/v1/auth/login", json={"identifier": username, "password": PASSWORD}
    )
    assert response.status_code == 200, response.text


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
    return username


def _project(db, members):
    """A project with ``members``, a list of (username, role uid) pairs."""
    project = Project(name=f"Generative {next(_counter)}")
    db.add(project)
    db.flush()
    for username, role_uid in members:
        user = db.execute(select(User).where(User.username == username)).scalar_one()
        role = db.execute(select(Role).where(Role.uid == role_uid)).scalar_one()
        db.add(UserRoleProject(user_id=user.id, project_id=project.id, role_id=role.id))
    return project.id


@pytest.fixture(scope="module")
def projects(client):
    """Two projects owned by the default member.

    The first also has a reader and a collaborator; ``outsider`` belongs to
    neither.
    """
    people = {
        "reader": _register(client, "genreader"),
        "collaborator": _register(client, "gencollaborator"),
        "outsider": _register(client, "genoutsider"),
    }
    with client.app.container["session_factory"]() as db:
        first = _project(
            db,
            [
                ("testmember", "owner"),
                (people["reader"], "reader"),
                (people["collaborator"], "collaborator"),
            ],
        )
        second = _project(db, [("testmember", "owner")])
        db.commit()

    _login(client, "testmember")
    yield {"first": first, "second": second, **people}
    _login(client, "testmember")


def _create(client, project_id, name=None):
    return client.post(
        URL,
        params={"project_id": project_id},
        json={**SESSION_PARAMS, "name": name or f"gen_session{next(_counter)}"},
    )


def _listed(client, project_id):
    response = client.get(URL, params={"project_id": project_id})
    assert response.status_code == 200, response.text
    return {session["id"] for session in response.json()}


def test_sessions_belong_to_the_project_they_are_created_in(client, projects):
    response = _create(client, projects["first"])
    assert response.status_code == 201, response.text
    session_id = response.json()["id"]

    with client.app.container["session_factory"]() as db:
        assert db.get(GenerativeSession, session_id).project_id == projects["first"]

    assert session_id in _listed(client, projects["first"])
    assert session_id not in _listed(client, projects["second"])


def test_creating_and_listing_need_a_project(client, projects):
    assert (
        client.post(URL, json={**SESSION_PARAMS, "name": "no_project"}).status_code
        == 422
    )
    assert client.get(URL).status_code == 422


def test_names_are_unique_inside_a_project(client, projects):
    name = f"shared_name{next(_counter)}"
    assert _create(client, projects["first"], name).status_code == 201
    assert _create(client, projects["second"], name).status_code == 201

    response = _create(client, projects["first"], name)
    assert response.status_code == 409, response.text


def test_renaming_checks_names_inside_the_project(client, projects):
    taken_here = f"taken_here{next(_counter)}"
    taken_elsewhere = f"taken_elsewhere{next(_counter)}"
    assert _create(client, projects["first"], taken_here).status_code == 201
    assert _create(client, projects["second"], taken_elsewhere).status_code == 201
    session_id = _create(client, projects["first"]).json()["id"]

    response = client.patch(f"{URL}{session_id}", params={"name": taken_here})
    assert response.status_code == 409, response.text

    response = client.patch(f"{URL}{session_id}", params={"name": taken_elsewhere})
    assert response.status_code == 200, response.text


def test_readers_list_but_do_not_create(client, projects):
    _login(client, projects["reader"])
    try:
        _listed(client, projects["first"])
        response = _create(client, projects["first"])
        assert response.status_code == 403, response.text
    finally:
        _login(client, "testmember")


def test_collaborators_create(client, projects):
    _login(client, projects["collaborator"])
    try:
        response = _create(client, projects["first"])
        assert response.status_code == 201, response.text
    finally:
        _login(client, "testmember")


def test_projects_the_user_cannot_enter_look_missing(client, projects):
    _login(client, projects["outsider"])
    try:
        assert _create(client, projects["first"]).status_code == 404
        response = client.get(URL, params={"project_id": projects["first"]})
        assert response.status_code == 404, response.text
    finally:
        _login(client, "testmember")
