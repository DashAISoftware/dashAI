"""Who may use generative sessions and what belongs to them.

Processes (the messages of a chat), the parameter history and RAG documents
belong to a generative session, so they follow the project of that session.
Sessions are read with ``generative.read``, configured with
``generative.write``, chatted with ``generative.execute`` and deleted with
``generative.delete``, which collaborators lack, so the history of a chat
stays as it was written. Documents use their own ``documents.*`` permissions,
and indexing them ``documents.index``. Prompt templates are administrators'
only.
"""

import itertools
import json
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from DashAI.back.dependencies.database.models import (
    Document,
    GenerativeProcess,
    GenerativeSession,
    ProcessData,
    Role,
    UserRoleProject,
)
from tests.back.api.member_project import member_project_id

PASSWORD = "secret-pass-123"
_counter = itertools.count()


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


def _upload(client, session_id):
    name = f"access_doc{next(_counter)}.txt"
    return client.post(
        f"/api/v1/document/session/{session_id}",
        files={"file": (name, f"Text of {name}.".encode(), "text/plain")},
        data={"metadata": json.dumps({"file_name": name, "optional_metadata": {}})},
    )


def _chat(client, project_id):
    """A RAG session of the project with a document and one message.

    Written straight to the database, except the document, which is
    uploaded by the default member (who owns the project) or, for a session
    without a project, the administrator.
    """
    with client.app.container["session_factory"]() as db:
        session = GenerativeSession(
            project_id=project_id,
            task_name="RAGTask",
            model_name="RAGPipeline",
            parameters={"documents": []},
            name=f"access_chat{next(_counter)}",
        )
        db.add(session)
        db.flush()
        process = GenerativeProcess(session_id=session.id)
        db.add(process)
        db.flush()
        db.add(
            ProcessData(
                data="Hello", data_type="str", process_id=process.id, is_input=True
            )
        )
        db.commit()
        session_id, process_id = session.id, process.id

    if project_id is None:
        _login_as_admin(client)
    else:
        _login(client, "testmember")
    response = _upload(client, session_id)
    assert response.status_code == 201, response.text
    return SimpleNamespace(
        session=session_id, process=process_id, document=response.json()["id"]
    )


@pytest.fixture(scope="module")
def chats(client):
    """Chats in the default member's project and without a project.

    ``reader`` and ``collaborator`` are members of the default member's
    project with those roles; ``outsider`` belongs to no project.
    """
    project_id = member_project_id(client)
    people = SimpleNamespace(
        reader=_register(client, "genreader"),
        collaborator=_register(client, "gencollaborator"),
        outsider=_register(client, "genoutsider"),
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
        db.commit()

    c = SimpleNamespace(
        people=people,
        mine=_chat(client, project_id),
        legacy=_chat(client, None),
        new=lambda: _chat(client, project_id),
    )
    yield c
    _login(client, "testmember")


def _send(client, method, url, **kwargs):
    return client.request(method, url, **kwargs)


def _read_requests(c):
    return [
        ("GET", f"/api/v1/generative-session/{c.session}"),
        ("GET", f"/api/v1/generative-session/{c.session}/parameters-history"),
        ("GET", f"/api/v1/generative-session/parameters-history/{c.session}"),
        ("GET", f"/api/v1/generative-process/{c.process}"),
        ("GET", f"/api/v1/generative-process/session/{c.session}"),
        ("GET", f"/api/v1/document/{c.document}"),
        ("GET", f"/api/v1/document/{c.document}/view"),
        ("GET", f"/api/v1/document/session/{c.session}"),
        ("GET", f"/api/v1/rag/sessions/{c.session}/configuration"),
        ("GET", f"/api/v1/rag/sessions/{c.session}/index-status"),
    ]


def _write_requests(c):
    """Configuring the session and its documents, chatting and indexing."""
    return [
        (
            "PATCH",
            f"/api/v1/generative-session/{c.session}",
            {"params": {"description": "edited"}},
        ),
        ("PUT", f"/api/v1/generative-session/{c.session}/parameters", {"json": {}}),
        (
            "PUT",
            f"/api/v1/document/{c.document}",
            {"data": {"metadata": json.dumps({"optional_metadata": {"a": 1}})}},
        ),
        ("POST", f"/api/v1/document/{c.document}/extract", {"json": {}}),
        (
            "PUT",
            f"/api/v1/document/{c.document}/extractor",
            {"json": {"extractor": {"component": "PlainTextExtractor", "params": {}}}},
        ),
        (
            "POST",
            "/api/v1/generative-process/",
            {"data": {"session_id": c.session, "text_0": "Hi"}},
        ),
        (*_index_request(c), {}),
    ]


def _index_request(c):
    return ("POST", f"/api/v1/rag/sessions/{c.session}/index")


def _export_and_delete_requests(c):
    return [
        ("GET", f"/api/v1/document/{c.document}/download", {}),
        ("DELETE", f"/api/v1/generative-process/{c.process}", {}),
        ("DELETE", f"/api/v1/document/{c.document}", {}),
        ("DELETE", f"/api/v1/generative-session/{c.session}", {}),
    ]


# Projects the user cannot enter


def test_chats_of_other_projects_look_missing(client, chats):
    c = chats.mine
    _login(client, chats.people.outsider["username"])

    for method, url in _read_requests(c):
        response = _send(client, method, url)
        assert response.status_code == 404, (method, url, response.text)
    for method, url, kwargs in [
        *_write_requests(c),
        *_export_and_delete_requests(c),
    ]:
        response = _send(client, method, url, **kwargs)
        assert response.status_code == 404, (method, url, response.text)

    response = _upload(client, c.session)
    assert response.status_code == 404, response.text


# By role


def test_readers_read_but_do_not_change_chat_or_delete(client, chats):
    c = chats.mine
    _login(client, chats.people.reader["username"])

    for method, url in _read_requests(c):
        response = _send(client, method, url)
        assert response.status_code == 200, (method, url, response.text)
    for method, url, kwargs in [
        *_write_requests(c),
        *_export_and_delete_requests(c),
    ]:
        response = _send(client, method, url, **kwargs)
        assert response.status_code == 403, (method, url, response.text)

    response = _upload(client, c.session)
    assert response.status_code == 403, response.text


def test_collaborators_configure_and_chat_but_do_not_export_or_delete(client, chats):
    c = chats.new()
    _login(client, chats.people.collaborator["username"])

    for method, url, kwargs in _write_requests(c):
        response = _send(client, method, url, **kwargs)
        if (method, url) == _index_request(c):
            # Allowed: the session has no pipeline configured, so it is
            # refused for that reason, not for the role
            assert response.status_code == 409, response.text
        else:
            assert response.status_code in (200, 201), (method, url, response.text)
    response = _upload(client, c.session)
    assert response.status_code == 201, response.text

    for method, url, kwargs in _export_and_delete_requests(c):
        response = _send(client, method, url, **kwargs)
        assert response.status_code == 403, (method, url, response.text)


def test_owners_export_and_delete(client, chats):
    c = chats.new()
    _login(client, "testmember")

    for method, url, kwargs in _export_and_delete_requests(c):
        response = _send(client, method, url, **kwargs)
        assert response.status_code in (200, 204), (method, url, response.text)


# Deleting several sessions


def test_bulk_delete_is_all_or_nothing(client, chats):
    first, second = chats.new(), chats.new()
    ids = [first.session, second.session]

    _login(client, chats.people.collaborator["username"])
    response = client.request(
        "DELETE", "/api/v1/generative-session/", json={"ids": ids}
    )
    assert response.status_code == 403, response.text
    with client.app.container["session_factory"]() as db:
        assert all(db.get(GenerativeSession, i) is not None for i in ids)

    # Sessions the user cannot see are skipped, as missing ones are
    _login(client, chats.people.outsider["username"])
    response = client.request(
        "DELETE", "/api/v1/generative-session/", json={"ids": ids}
    )
    assert response.status_code == 204, response.text
    with client.app.container["session_factory"]() as db:
        assert all(db.get(GenerativeSession, i) is not None for i in ids)

    _login(client, "testmember")
    response = client.request(
        "DELETE", "/api/v1/generative-session/", json={"ids": ids}
    )
    assert response.status_code == 204, response.text
    with client.app.container["session_factory"]() as db:
        assert all(db.get(GenerativeSession, i) is None for i in ids)
        assert db.get(Document, first.document) is None


# Without a project


def test_chats_without_a_project_are_for_administrators(client, chats):
    c = chats.legacy

    _login(client, "testmember")
    for method, url in _read_requests(c):
        response = _send(client, method, url)
        assert response.status_code == 403, (method, url, response.text)

    _login_as_admin(client)
    for method, url in _read_requests(c):
        response = _send(client, method, url)
        assert response.status_code == 200, (method, url, response.text)


# Prompt templates


def test_only_administrators_use_prompt_templates(client, chats):
    _login(client, "testmember")
    assert client.get("/api/v1/prompt/").status_code == 403
    assert client.post("/api/v1/prompt/", json={}).status_code == 403

    _login_as_admin(client)
    assert client.get("/api/v1/prompt/").status_code == 200
