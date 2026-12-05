"""Folders belong to the project they are created in, as datasets do.

They are listed with the universal ones, which predate projects: every
project lists them and only administrators change them. Creating, renaming
and deleting a folder needs ``datasets.write``. A dataset goes into a folder
of its own project or a universal one.
"""

import itertools

import pytest
from sqlalchemy import select

from DashAI.back.dependencies.database.models import (
    Dataset,
    Folder,
    Project,
    Role,
    User,
    UserRoleProject,
)
from tests.back.api.member_project import member_project_id

PASSWORD = "secret-pass-123"
URL = "/api/v1/folder/"
_counter = itertools.count()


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


def _add(client, obj):
    with client.app.container["session_factory"]() as db:
        db.add(obj)
        db.commit()
        return obj.id


@pytest.fixture(scope="module")
def world(client):
    """The member's project with a reader, a foreign project and an outsider."""
    project_id = member_project_id(client)
    reader = _register(client, "folderreader")
    outsider = _register(client, "folderoutsider")
    with client.app.container["session_factory"]() as db:
        user = db.execute(select(User).where(User.username == reader)).scalar_one()
        role = db.execute(select(Role).where(Role.uid == "reader")).scalar_one()
        db.add(UserRoleProject(user_id=user.id, project_id=project_id, role_id=role.id))
        db.commit()
    foreign = _add(client, Project(name=f"Foreign folders {next(_counter)}"))
    _login(client, "testmember")
    yield {
        "project": project_id,
        "foreign": foreign,
        "reader": reader,
        "outsider": outsider,
    }
    _login(client, "testmember")


def _folder(client, project_id, name=None):
    return _add(
        client,
        Folder(name=name or f"folder{next(_counter)}", project_id=project_id),
    )


def _listed(client, project_id):
    response = client.get(URL, params={"project_id": project_id})
    assert response.status_code == 200, response.text
    return {folder["id"] for folder in response.json()}


def test_a_project_lists_its_folders_and_the_universal_ones(client, world):
    response = client.post(
        URL, params={"project_id": world["project"]}, json={"name": "mine"}
    )
    assert response.status_code == 201, response.text
    mine = response.json()["id"]
    assert response.json()["project_id"] == world["project"]
    universal = _folder(client, None)
    foreign = _folder(client, world["foreign"])

    listed = _listed(client, world["project"])
    assert {mine, universal} <= listed
    assert foreign not in listed

    response = client.get(URL)
    assert response.status_code == 200, response.text
    assert {f["id"] for f in response.json()} & {mine, foreign} == set()


def test_creating_needs_a_project(client, world):
    assert client.post(URL, json={"name": "nowhere"}).status_code == 422


def test_names_are_unique_in_what_a_project_lists(client, world):
    name = f"shared{next(_counter)}"
    _folder(client, world["foreign"], name)
    response = client.post(
        URL, params={"project_id": world["project"]}, json={"name": name}
    )
    assert response.status_code == 201, response.text

    response = client.post(
        URL, params={"project_id": world["project"]}, json={"name": name}
    )
    assert response.status_code == 409, response.text

    # A universal folder is listed in every project, so its name is taken
    universal_name = f"universal{next(_counter)}"
    _folder(client, None, universal_name)
    response = client.post(
        URL, params={"project_id": world["project"]}, json={"name": universal_name}
    )
    assert response.status_code == 409, response.text


def test_readers_list_but_do_not_change_folders(client, world):
    folder = _folder(client, world["project"])
    _login(client, world["reader"])
    try:
        assert folder in _listed(client, world["project"])
        response = client.post(
            URL, params={"project_id": world["project"]}, json={"name": "nope"}
        )
        assert response.status_code == 403, response.text
        assert client.patch(f"{URL}{folder}", json={"name": "x"}).status_code == 403
        assert client.delete(f"{URL}{folder}").status_code == 403
    finally:
        _login(client, "testmember")


def test_folders_of_other_projects_look_missing(client, world):
    folder = _folder(client, world["foreign"])

    assert client.patch(f"{URL}{folder}", json={"name": "x"}).status_code == 404
    assert client.delete(f"{URL}{folder}").status_code == 404

    _login(client, world["outsider"])
    try:
        response = client.get(URL, params={"project_id": world["project"]})
        assert response.status_code == 404, response.text
    finally:
        _login(client, "testmember")


def test_owners_rename_and_delete_their_folders(client, world):
    folder = _folder(client, world["project"])

    response = client.patch(f"{URL}{folder}", json={"name": f"renamed{folder}"})
    assert response.status_code == 200, response.text
    assert client.delete(f"{URL}{folder}").status_code == 204


def test_only_administrators_change_universal_folders(client, world):
    folder = _folder(client, None)

    assert client.patch(f"{URL}{folder}", json={"name": "x"}).status_code == 403
    assert client.delete(f"{URL}{folder}").status_code == 403

    _login_as_admin(client)
    try:
        response = client.patch(f"{URL}{folder}", json={"name": f"admin{folder}"})
        assert response.status_code == 200, response.text
        assert client.delete(f"{URL}{folder}").status_code == 204
    finally:
        _login(client, "testmember")


def test_datasets_go_into_folders_of_their_project_or_universal(client, world):
    dataset = _add(
        client,
        Dataset(
            name=f"foldered{next(_counter)}", file_path="", project_id=world["project"]
        ),
    )

    def move(folder_id):
        return client.patch(f"/api/v1/dataset/{dataset}", json={"folder_id": folder_id})

    assert move(_folder(client, world["project"])).status_code == 200
    assert move(_folder(client, None)).status_code == 200
    assert move(_folder(client, world["foreign"])).status_code == 404
    assert move(None).status_code == 200


def test_universal_datasets_go_only_into_universal_folders(client, world):
    dataset = _add(client, Dataset(name=f"universal_ds{next(_counter)}", file_path=""))
    _login_as_admin(client)
    try:

        def move(folder_id):
            return client.patch(
                f"/api/v1/dataset/{dataset}", json={"folder_id": folder_id}
            )

        assert move(_folder(client, None)).status_code == 200
        assert move(_folder(client, world["project"])).status_code == 404
    finally:
        _login(client, "testmember")
