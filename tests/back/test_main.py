import logging

from fastapi.testclient import TestClient

from DashAI.__main__ import _start_backend_server
from DashAI.back.app import create_app
from DashAI.back.core.enums.logging_levels import LoggingLevel


def test_app_front(tmp_path):
    # Without local_path the app opens, and migrates, the ~/.DashAI of
    # whoever runs the suite.
    client = TestClient(
        create_app(local_path=tmp_path, logging_level="ERROR", enable_seeding=False)
    )

    response = client.get("/app/")
    assert response.status_code == 200


def test_startup_log_shows_the_host_and_port_uvicorn_binds(
    monkeypatch, caplog, tmp_path
):
    bound = {}
    monkeypatch.setenv("DASHAI_HOST", "0.0.0.0")
    monkeypatch.setattr("DashAI.back.app.create_app", lambda **kwargs: object())
    monkeypatch.setattr(
        "uvicorn.run", lambda app, host, port: bound.update(host=host, port=port)
    )

    with caplog.at_level(logging.INFO, logger="DashAI.__main__"):
        _start_backend_server(local_path=tmp_path, logging_level=LoggingLevel.ERROR)

    assert bound["host"] == "0.0.0.0"
    assert f"Starting Uvicorn server on http://0.0.0.0:{bound['port']}" in caplog.text
