"""Security tests for requests that a page of another origin sends.

Browsers take every port of a host as the same site, so the launch cookie also
travels with the requests of a page that another program serves on another port
of the same computer. The API has to refuse those by their origin.
"""

import uuid

import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient
from kink import di
from starlette.websockets import WebSocketDisconnect

FOLDERS = "/api/v1/folder/"
HARDWARE = "/api/v1/hardware/ws"
HOST = "localhost:8000"

FOREIGN = [
    ("http://localhost:9999", HOST),
    ("http://127.0.0.1:9999", "127.0.0.1:8000"),
    ("http://127.0.0.1:8000", HOST),
    ("http://localhost", HOST),
    ("https://example.org", HOST),
    ("http://localhost:3001", HOST),
    ("null", HOST),
    ("", HOST),
    ("http://localhost:port", HOST),
    ("https://dashai.example.org", HOST),
]
OWN = [
    ("http://localhost:8000", HOST),
    ("http://127.0.0.1:8000", "127.0.0.1:8000"),
    ("http://localhost:3000", HOST),
    ("http://127.0.0.1:3000", HOST),
    ("https://localhost", "localhost"),
    ("https://localhost", "localhost:443"),
    ("http://localhost", "localhost:80"),
    (None, HOST),
]


def _headers(origin, host, **others):
    headers = {"Host": host, **others}
    if origin is not None:
        headers["Origin"] = origin
    return headers


def _create_folder(client, origin, host, **others):
    name = f"folder_{uuid.uuid4().hex}"
    response = client.post(
        FOLDERS, json={"name": name}, headers=_headers(origin, host, **others)
    )
    stored = name in [folder["name"] for folder in client.get(FOLDERS).json()]
    return response, stored


@pytest.mark.parametrize(("origin", "host"), FOREIGN)
def test_write_from_another_origin_is_refused(client, origin, host):
    response, stored = _create_folder(client, origin, host)
    assert response.status_code == 403
    assert response.json()["code"] == "other_origin"
    assert not stored


@pytest.mark.parametrize(("origin", "host"), OWN)
def test_write_from_the_app_or_a_script_is_accepted(client, origin, host):
    response, stored = _create_folder(client, origin, host)
    assert response.status_code == 201, response.text
    assert stored


def test_form_from_another_origin_does_not_reach_the_endpoint(client):
    response = client.post(
        "/api/v1/job/",
        data={"job_type": "NoSuchJob", "kwargs": "{}"},
        headers=_headers("http://localhost:9999", HOST),
    )
    assert response.status_code == 403


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_an_endpoint_added_later_is_covered(client, method):
    calls = []
    router = APIRouter()
    path = f"/added-later-{method.lower()}"
    router.add_api_route(path, lambda: calls.append(method), methods=[method])
    mount = next(
        route
        for route in client.app.routes
        if getattr(route, "path", None) == di["config"]["API_V1_STR"]
    )
    mount.app.include_router(router)
    url = f"{mount.path}{path}"

    refused = client.request(
        method, url, headers=_headers("http://localhost:9999", HOST)
    )
    assert refused.status_code == 403
    assert calls == []

    accepted = client.request(
        method, url, headers=_headers("http://localhost:8000", HOST)
    )
    assert accepted.status_code == 200
    assert calls == [method]


def test_read_from_another_origin_is_not_refused(client):
    headers = _headers("http://localhost:9999", HOST)
    response = client.get(FOLDERS, headers=headers)
    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


def test_script_with_the_token_and_no_origin_is_accepted(client):
    script = TestClient(client.app)
    token = {"Authorization": f"Bearer {di['launch_secret']}"}
    response = script.post(
        FOLDERS, json={"name": f"folder_{uuid.uuid4().hex}"}, headers=token
    )
    assert response.status_code == 201


@pytest.mark.parametrize(
    ("language", "words"),
    [
        ("en", "did not accept"),
        ("es", "no aceptó"),
        ("pt", "não aceitou"),
        ("de", "nicht angenommen"),
        ("zh", "没有接受"),
        ("fr", "did not accept"),
    ],
)
def test_the_refusal_says_what_to_do(client, language, words):
    origin = "https://dashai.example.org"
    response, _ = _create_folder(client, origin, HOST, **{"Accept-Language": language})
    detail = response.json()["detail"]
    assert words in detail
    assert origin in detail
    assert HOST in detail
    assert "CORS_ALLOWED_ORIGINS" in detail


def test_dev_frontend_can_read_the_answer(client):
    response, _ = _create_folder(client, "http://localhost:3000", HOST)
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


@pytest.mark.parametrize(("origin", "host"), FOREIGN)
def test_websocket_from_another_origin_is_refused(client, origin, host):
    with (
        pytest.raises(WebSocketDisconnect) as refused,
        client.websocket_connect(HARDWARE, headers=_headers(origin, host)),
    ):
        pass
    assert refused.value.code == 1008


@pytest.mark.parametrize(("origin", "host"), OWN)
def test_websocket_from_the_app_is_accepted(client, origin, host):
    with client.websocket_connect(HARDWARE, headers=_headers(origin, host)) as socket:
        assert "cpu" in socket.receive_json()
