"""Security tests for the per-launch API secret.

CORS only hides responses, so a foreign page could still send simple requests
(form posts, uploads, plain GETs) that take effect. Every API request must now
carry this launch's secret, which the browser only gets from dashAI itself in
an HttpOnly, SameSite=Strict cookie.
"""

import pytest
from fastapi.testclient import TestClient
from kink import di
from starlette.websockets import WebSocketDisconnect

from DashAI.back.api.launch_secret import COOKIE_NAME, ERROR_CODE, new_launch_secret

ENDPOINT = "/api/v1/credential/"
LAUNCH = "/api/v1/auth/launch"


@pytest.fixture(name="stranger")
def fixture_stranger(client):
    """A client on the same app that never got the launch cookie."""
    return TestClient(client.app)


def test_request_without_secret_is_refused(stranger):
    response = stranger.get(ENDPOINT)
    assert response.status_code == 401
    assert response.json()["code"] == ERROR_CODE


def test_simple_form_post_without_secret_is_refused(stranger):
    """A cross-site form post (no preflight) must not reach the endpoint."""
    response = stranger.post(
        "/api/v1/job/", data={"job_type": "DatasetJob", "kwargs": "{}"}
    )
    assert response.status_code == 401


def test_wrong_secret_is_refused(stranger):
    stranger.cookies.set(COOKIE_NAME, "not-the-secret")
    assert stranger.get(ENDPOINT).status_code == 401


def test_launch_endpoint_hands_out_a_strict_httponly_cookie(stranger):
    response = stranger.get(LAUNCH)
    assert response.status_code == 200
    set_cookie = response.headers["set-cookie"].lower()
    assert f"{COOKIE_NAME}=" in set_cookie
    assert "httponly" in set_cookie
    assert "samesite=strict" in set_cookie
    assert stranger.get(ENDPOINT).status_code == 200


def test_opening_the_app_hands_out_the_cookie(stranger):
    config = stranger.app.container._services["config"]
    build = config["FRONT_BUILD_PATH"]
    build.mkdir(parents=True, exist_ok=True)
    index = build / "index.html"
    created = not index.exists()
    if created:
        index.write_text("<html></html>")
    try:
        response = stranger.get("/app/")
        assert response.status_code == 200
        assert COOKIE_NAME in response.headers["set-cookie"]
        assert stranger.get(ENDPOINT).status_code == 200
    finally:
        if created:
            index.unlink(missing_ok=True)


def test_bearer_header_is_accepted(stranger):
    headers = {"Authorization": f"Bearer {di['launch_secret']}"}
    assert stranger.get(ENDPOINT, headers=headers).status_code == 200


def test_websocket_without_secret_is_refused(stranger):
    with (
        pytest.raises(WebSocketDisconnect),
        stranger.websocket_connect("/api/v1/hardware/ws"),
    ):
        pass


def test_api_token_setting_fixes_the_secret():
    assert new_launch_secret("my-fixed-token") == "my-fixed-token"
    assert new_launch_secret("") != new_launch_secret("")
