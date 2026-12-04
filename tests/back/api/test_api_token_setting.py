"""The API_TOKEN setting fixes the API secret for scripts and server setups.

Kept in its own module: building a second app replaces the global ``di``
services, which would leak into the other tests of a shared module.
"""

from fastapi.testclient import TestClient

from DashAI.back.app import create_app


def test_api_token_setting_authorizes_bearer_requests(tmp_path, monkeypatch):
    monkeypatch.setenv("API_TOKEN", "change-me")
    app = create_app(local_path=tmp_path, logging_level="ERROR", enable_seeding=False)
    try:
        scripts = TestClient(app)
        endpoint = "/api/v1/dataset/"
        assert scripts.get(endpoint).status_code == 401
        wrong = {"Authorization": "Bearer something-else"}
        assert scripts.get(endpoint, headers=wrong).status_code == 401
        right = {"Authorization": "Bearer change-me"}
        assert scripts.get(endpoint, headers=right).status_code == 200
    finally:
        app.container._services["engine"].dispose()
