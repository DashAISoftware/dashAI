"""Administration of accounts: listing them and changing their access."""

import pytest
from sqlalchemy import select

from DashAI.back.dependencies.database.models import Permission, Role, User

PASSWORD = "secret-pass-123"


def _register(client, username):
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
    return response.json()["id"]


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


def _admin_id(client):
    session_factory = client.app.container["session_factory"]
    with session_factory() as db:
        return db.execute(select(User.id).where(User.is_system)).scalar_one()


@pytest.fixture(scope="module")
def accounts(client):
    """Two members, one of them in a project, and the client as admin."""
    ids = {"alice": _register(client, "alice")}
    response = client.post("/api/v1/project/", json={"name": "Alice project"})
    assert response.status_code == 201, response.text
    ids["bob"] = _register(client, "bob")
    _login_as_admin(client)
    return ids


@pytest.fixture
def as_admin(client, accounts):
    _login_as_admin(client)
    return accounts


def _patch(client, user_id, **changes):
    return client.patch(f"/api/v1/user/{user_id}", json=changes)


# Roles


def test_any_session_lists_the_roles(client, accounts):
    _login(client, "bob")
    response = client.get("/api/v1/role/")

    assert response.status_code == 200
    roles = {role["uid"]: role for role in response.json()}
    assert set(roles) == {
        "admin",
        "member",
        "owner",
        "manager",
        "collaborator",
        "reader",
    }
    assert roles["admin"]["scope"] == "global"
    assert roles["admin"]["is_system"] is True
    assert "users.manage" in roles["admin"]["permissions"]
    assert roles["reader"]["permissions"] == sorted(
        uid for uid in roles["owner"]["permissions"] if uid.endswith(".read")
    )


def test_any_session_lists_the_permissions(client, accounts):
    _login(client, "bob")
    response = client.get("/api/v1/role/permissions")

    assert response.status_code == 200
    permissions = {p["uid"]: p for p in response.json()}
    assert permissions["datasets.read"]["category"] == "Datos"
    assert permissions["datasets.read"]["instance"] is False
    assert permissions["users.manage"]["instance"] is True
    # Every permission a role holds is in the catalog
    roles = client.get("/api/v1/role/").json()
    assert {uid for role in roles for uid in role["permissions"]} <= set(permissions)


# Listing


def test_members_cannot_manage_users(client, accounts):
    _login(client, "bob")

    assert client.get("/api/v1/user/").status_code == 403
    assert _patch(client, accounts["alice"], is_active=False).status_code == 403


def test_lists_every_account_with_its_projects(client, as_admin):
    response = client.get("/api/v1/user/")

    assert response.status_code == 200
    users = {user["username"]: user for user in response.json()}
    assert users["admin"]["is_system"] is True
    assert users["admin"]["global_role"]["uid"] == "admin"
    assert users["alice"]["is_system"] is False
    assert users["alice"]["projects"] == [
        {
            "id": users["alice"]["projects"][0]["id"],
            "name": "Alice project",
            "role": {"uid": "owner", "name": "Dueño"},
        }
    ]
    assert users["bob"]["projects"] == []
    assert "password_hash" not in users["bob"]


# Changing access


def test_promotes_and_demotes(client, as_admin):
    response = _patch(client, as_admin["bob"], global_role_uid="admin")
    assert response.status_code == 200, response.text
    assert response.json()["global_role"]["uid"] == "admin"

    _login(client, "bob")
    assert client.get("/api/v1/user/").status_code == 200

    _login_as_admin(client)
    response = _patch(client, as_admin["bob"], global_role_uid="member")
    assert response.json()["global_role"]["uid"] == "member"


def test_deactivating_ends_the_sessions_for_good(client, as_admin):
    _login(client, "bob")
    bob_cookies = dict(client.cookies)
    _login_as_admin(client)

    response = _patch(client, as_admin["bob"], is_active=False)
    assert response.status_code == 200
    assert response.json()["is_active"] is False
    _patch(client, as_admin["bob"], is_active=True)

    # The old session does not come back with the account
    client.cookies.clear()
    client.cookies.update(bob_cookies)
    assert client.get("/api/v1/auth/me").status_code == 401
    _login(client, "bob")
    assert client.get("/api/v1/auth/me").status_code == 200


def test_an_unchanged_request_changes_nothing(client, as_admin):
    response = _patch(client, _admin_id(client), global_role_uid="admin")

    assert response.status_code == 200
    assert response.json()["is_system"] is True


@pytest.mark.parametrize(
    "changes", [{"is_active": False}, {"global_role_uid": "member"}]
)
def test_the_administration_account_keeps_its_role_and_access(
    client, as_admin, changes
):
    _patch(client, as_admin["alice"], global_role_uid="admin")
    _login(client, "alice")

    response = _patch(client, _admin_id(client), **changes)

    assert response.status_code == 409
    _login_as_admin(client)
    _patch(client, as_admin["alice"], global_role_uid="member")


@pytest.mark.parametrize(
    "changes", [{"is_active": False}, {"global_role_uid": "member"}]
)
def test_nobody_changes_their_own_access(client, as_admin, changes):
    _patch(client, as_admin["alice"], global_role_uid="admin")
    _login(client, "alice")

    response = _patch(client, as_admin["alice"], **changes)

    assert response.status_code == 409
    _login_as_admin(client)
    _patch(client, as_admin["alice"], global_role_uid="member")


@pytest.mark.parametrize(
    ("user", "changes", "code"),
    [
        ("bob", {"global_role_uid": "nope"}, 422),
        # A project role cannot be a global role
        ("bob", {"global_role_uid": "owner"}, 422),
        ("bob", {}, 422),
        ("bob", {"is_active": False, "extra": 1}, 422),
        (None, {"is_active": False}, 404),
    ],
)
def test_rejects_invalid_changes(client, as_admin, user, changes, code):
    user_id = as_admin[user] if user else 999999

    assert _patch(client, user_id, **changes).status_code == code


# Reach


@pytest.fixture
def user_manager(client, accounts):
    """Gives alice a global role with users.manage but less than admin."""
    session_factory = client.app.container["session_factory"]
    with session_factory() as db:
        member = db.execute(select(Role).where(Role.uid == "member")).scalar_one()
        users_manage = db.execute(
            select(Permission).where(Permission.uid == "users.manage")
        ).scalar_one()
        role = Role(
            uid="usermanager",
            name="Gestor de usuarios",
            scope="global",
            permissions=[*member.permissions, users_manage],
        )
        db.add(role)
        db.flush()
        db.get(User, accounts["alice"]).global_role_id = role.id
        db.commit()
        role_id, member_id = role.id, member.id

    _login(client, "alice")
    yield accounts

    with session_factory() as db:
        db.get(User, accounts["alice"]).global_role_id = member_id
        db.delete(db.get(Role, role_id))
        db.commit()


def test_users_manage_alone_does_not_make_an_admin(client, user_manager):
    response = _patch(client, user_manager["bob"], global_role_uid="admin")

    assert response.status_code == 403


def test_users_manage_alone_does_not_touch_an_admin(client, user_manager):
    _login_as_admin(client)
    _patch(client, user_manager["bob"], global_role_uid="admin")
    _login(client, "alice")

    response = _patch(client, user_manager["bob"], is_active=False)

    assert response.status_code == 403
    _login_as_admin(client)
    _patch(client, user_manager["bob"], global_role_uid="member")


def test_users_manage_handles_accounts_within_reach(client, user_manager):
    response = _patch(client, user_manager["bob"], is_active=False)

    assert response.status_code == 200
    assert _patch(client, user_manager["bob"], is_active=True).status_code == 200
