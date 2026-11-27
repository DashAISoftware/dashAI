"""Project discovery and access requests.

The cast: olga owns each project and mia is a manager in it ("Gestor", which
cannot manage members); rick and otto are outside. otto holds a global role
with ``requests.review`` but without administering projects, so he reviews
every request but cannot give the owner role.
"""

import itertools

import pytest
from sqlalchemy import select

from DashAI.back.dependencies.database.models import Permission, Project, Role, User

PASSWORD = "secret-pass-123"
PEOPLE = ["olga", "mia", "rick", "otto"]
_names = itertools.count()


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
def people(client):
    ids = {}
    for username in PEOPLE:
        response = client.post(
            "/api/v1/auth/register",
            json={
                "username": username,
                "email": f"{username}@example.com",
                "password": PASSWORD,
                "social_name": username.title(),
            },
        )
        assert response.status_code == 201, response.text
        ids[username] = response.json()["id"]

    session_factory = client.app.container["session_factory"]
    with session_factory() as db:
        member = db.execute(select(Role).where(Role.uid == "member")).scalar_one()
        review = db.execute(
            select(Permission).where(Permission.uid == "requests.review")
        ).scalar_one()
        reviewer = Role(
            uid="requestreviewer",
            name="Revisor de solicitudes",
            scope="global",
            permissions=[*member.permissions, review],
        )
        db.add(reviewer)
        db.flush()
        db.get(User, ids["otto"]).global_role_id = reviewer.id
        db.commit()
    return ids


@pytest.fixture
def project(client, people):
    """A fresh project owned by olga, with mia as manager."""
    _login(client, "olga")
    response = client.post("/api/v1/project/", json={"name": f"Project {next(_names)}"})
    assert response.status_code == 201, response.text
    project_id = response.json()["id"]
    response = client.post(
        f"/api/v1/project/{project_id}/members",
        json={"username": "mia", "role_uid": "manager"},
    )
    assert response.status_code == 201, response.text
    return project_id


def _ask(client, username, project_id, role_uid="reader", reason="I need it"):
    _login(client, username)
    return client.post(
        "/api/v1/request/",
        json={"project_id": project_id, "role_uid": role_uid, "reason": reason},
    )


def _decide(client, username, request_id, decision, note=None):
    if username == "admin":
        _login_as_admin(client)
    else:
        _login(client, username)
    return client.post(f"/api/v1/request/{request_id}/{decision}", json={"note": note})


def _queue(client, username, **params):
    if username == "admin":
        _login_as_admin(client)
    else:
        _login(client, username)
    response = client.get("/api/v1/request/", params=params)
    assert response.status_code == 200, response.text
    return {r["id"]: r for r in response.json()}


def _role_in(client, project_id, user_id):
    _login(client, "olga")
    members = client.get(f"/api/v1/project/{project_id}/members").json()
    return next((m["role"]["uid"] for m in members if m["user_id"] == user_id), None)


def _set_column(client, model, row_id, **values):
    session_factory = client.app.container["session_factory"]
    with session_factory() as db:
        row = db.get(model, row_id)
        for key, value in values.items():
            setattr(row, key, value)
        db.commit()


def _discover(client, username):
    _login(client, username)
    return {p["id"]: p for p in client.get("/api/v1/project/discover").json()}


# Discovery


def test_discover_lists_only_projects_the_user_is_not_in(client, project):
    found = _discover(client, "rick")

    assert found[project]["member_count"] == 2
    assert [o["username"] for o in found[project]["owners"]] == ["olga"]
    assert found[project]["pending_request_id"] is None
    # Nothing about what is inside the project
    assert set(found[project]) == {
        "id",
        "name",
        "description",
        "member_count",
        "owners",
        "pending_request_id",
    }
    assert project not in _discover(client, "mia")


def test_discover_hides_archived_projects(client, project):
    _set_column(client, Project, project, is_archived=True)

    assert project not in _discover(client, "rick")


def test_discover_shows_the_pending_request(client, project):
    request_id = _ask(client, "rick", project).json()["id"]

    assert _discover(client, "rick")[project]["pending_request_id"] == request_id


# Asking


def test_asking_creates_a_pending_request(client, project, people):
    response = _ask(client, "rick", project, reason="  For my report  ")

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "pending"
    assert body["requester"]["id"] == people["rick"]
    assert body["role"] == {"uid": "reader", "name": "Lector"}
    assert "datasets.read" in body["role_permissions"]
    assert body["current_role"] is None
    assert body["reason"] == "For my report"
    assert body["can_decide"] is False

    mine = client.get("/api/v1/request/mine").json()
    assert body["id"] in [r["id"] for r in mine]


def test_one_pending_request_per_project(client, project):
    _ask(client, "rick", project)

    assert _ask(client, "rick", project, role_uid="collaborator").status_code == 409


@pytest.mark.parametrize(
    ("role_uid", "reason"),
    [("nope", "Why"), ("admin", "Why"), ("reader", "   ")],
)
def test_rejects_invalid_requests(client, project, role_uid, reason):
    assert _ask(client, "rick", project, role_uid, reason).status_code == 422


def test_cannot_ask_for_unknown_or_archived_projects(client, project):
    assert _ask(client, "rick", 999999).status_code == 404

    _set_column(client, Project, project, is_archived=True)
    assert _ask(client, "rick", project).status_code == 404


def test_cannot_ask_for_access_already_held(client, project):
    # A manager already has everything a collaborator has
    assert _ask(client, "mia", project, role_uid="collaborator").status_code == 409


def test_members_can_ask_for_a_bigger_role(client, project):
    response = _ask(client, "mia", project, role_uid="owner")

    assert response.status_code == 201
    assert response.json()["current_role"]["uid"] == "manager"


# Who reviews


def test_owners_review_their_projects(client, project, people):
    request_id = _ask(client, "rick", project).json()["id"]

    assert _queue(client, "olga")[request_id]["can_decide"] is True
    response = _decide(client, "olga", request_id, "approve", note="Welcome")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "approved"
    assert body["reviewer"]["username"] == "olga"
    assert body["review_note"] == "Welcome"
    assert body["reviewed_at"] is not None
    assert _role_in(client, project, people["rick"]) == "reader"


def test_members_without_projects_manage_do_not_review(client, project):
    request_id = _ask(client, "rick", project).json()["id"]

    assert request_id not in _queue(client, "mia")
    assert _decide(client, "mia", request_id, "approve").status_code == 404


def test_people_outside_the_project_do_not_see_its_requests(client, project):
    request_id = _ask(client, "rick", project).json()["id"]
    _ask(client, "mia", project, role_uid="owner")

    _login(client, "rick")
    assert client.get("/api/v1/request/").json() == []
    assert _decide(client, "rick", request_id, "reject").status_code == 404


def test_instance_reviewers_review_every_project(client, project, people):
    request_id = _ask(client, "rick", project).json()["id"]

    assert _queue(client, "otto")[request_id]["can_decide"] is True
    assert _decide(client, "otto", request_id, "approve").status_code == 200
    assert _role_in(client, project, people["rick"]) == "reader"


def test_administrators_review_every_project(client, project, people):
    request_id = _ask(client, "rick", project, role_uid="owner").json()["id"]

    assert _queue(client, "admin")[request_id]["can_decide"] is True
    assert _decide(client, "admin", request_id, "approve").status_code == 200
    assert _role_in(client, project, people["rick"]) == "owner"


def test_the_queue_filters_by_status(client, project):
    request_id = _ask(client, "rick", project).json()["id"]
    _decide(client, "olga", request_id, "reject")

    assert request_id not in _queue(client, "olga", status="pending")
    assert request_id in _queue(client, "olga", status="rejected")


# Deciding


def test_rejecting_keeps_the_note_and_changes_nothing(client, project, people):
    request_id = _ask(client, "rick", project).json()["id"]

    response = _decide(client, "olga", request_id, "reject", note="Not now")

    assert response.json()["status"] == "rejected"
    assert response.json()["review_note"] == "Not now"
    assert _role_in(client, project, people["rick"]) is None


def test_a_request_is_decided_once(client, project):
    request_id = _ask(client, "rick", project).json()["id"]
    _decide(client, "olga", request_id, "reject")

    assert _decide(client, "olga", request_id, "approve").status_code == 409


def test_only_owners_or_administrators_give_the_owner_role(client, project, people):
    request_id = _ask(client, "rick", project, role_uid="owner").json()["id"]

    assert _queue(client, "otto")[request_id]["can_decide"] is False
    assert _decide(client, "otto", request_id, "approve").status_code == 403

    assert _decide(client, "olga", request_id, "approve").status_code == 200
    assert _role_in(client, project, people["rick"]) == "owner"


def test_an_owner_request_can_still_be_rejected_by_a_reviewer(client, project):
    request_id = _ask(client, "rick", project, role_uid="owner").json()["id"]

    assert _decide(client, "otto", request_id, "reject").status_code == 200


def test_nobody_decides_their_own_request(client, project):
    request_id = _ask(client, "otto", project).json()["id"]

    assert _queue(client, "otto")[request_id]["can_decide"] is False
    assert _decide(client, "otto", request_id, "approve").status_code == 409


def test_approving_never_demotes(client, project, people):
    request_id = _ask(client, "rick", project).json()["id"]
    _login(client, "olga")
    client.post(
        f"/api/v1/project/{project}/members",
        json={"username": "rick", "role_uid": "manager"},
    )

    response = _decide(client, "olga", request_id, "approve")

    assert response.status_code == 200
    assert response.json()["status"] == "approved"
    assert _role_in(client, project, people["rick"]) == "manager"


def test_archived_projects_take_no_approvals(client, project):
    request_id = _ask(client, "rick", project).json()["id"]
    _set_column(client, Project, project, is_archived=True)

    assert _decide(client, "olga", request_id, "approve").status_code == 409


def test_disabled_accounts_are_not_approved(client, project, people):
    request_id = _ask(client, "rick", project).json()["id"]
    _set_column(client, User, people["rick"], is_active=False)
    try:
        assert _decide(client, "olga", request_id, "approve").status_code == 409
    finally:
        _set_column(client, User, people["rick"], is_active=True)


# Cancelling


def test_the_requester_cancels_a_pending_request(client, project):
    request_id = _ask(client, "rick", project).json()["id"]

    response = client.post(f"/api/v1/request/{request_id}/cancel")

    assert response.json()["status"] == "cancelled"
    assert client.post(f"/api/v1/request/{request_id}/cancel").status_code == 409
    # A new request can be made once the old one is closed
    assert _ask(client, "rick", project).status_code == 201


def test_only_the_requester_cancels(client, project):
    request_id = _ask(client, "rick", project).json()["id"]

    _login(client, "olga")
    assert client.post(f"/api/v1/request/{request_id}/cancel").status_code == 404
