import logging
import os
import sqlite3
import sys
from types import SimpleNamespace

from alembic import command
from fastapi.testclient import TestClient
from kink import di
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from DashAI.__main__ import _start_backend_server, main
from DashAI.back.app import create_app
from DashAI.back.core.enums.logging_levels import LoggingLevel
from DashAI.back.dependencies.database.migrate import alembic_config
from DashAI.back.dependencies.job_queues.huey_job_queue import HueyJobQueue
from DashAI.back.job.model_job import ModelJob


def test_app_front(tmp_path):
    # Without local_path the app opens, and migrates, the ~/.DashAI of
    # whoever runs the suite.
    client = TestClient(
        create_app(local_path=tmp_path, logging_level="ERROR", enable_seeding=False)
    )

    response = client.get("/app/")
    assert response.status_code == 200


def test_hashed_assets_are_cached_as_immutable(tmp_path, monkeypatch):
    """Vite names every file under ``assets/`` after its content hash.

    A new build writes new names, so the browser can keep those files for good
    and skip revalidating them on every launch. Other files keep their
    default headers, since their names do not change between builds.
    """
    build = tmp_path / "build"
    (build / "assets").mkdir(parents=True)
    (build / "index.html").write_text("<html></html>")
    (build / "assets" / "index-abc123.js").write_text("console.log(1);")
    (build / "manifest.json").write_text("{}")
    monkeypatch.setenv("FRONT_BUILD_PATH", str(build))
    client = TestClient(
        create_app(
            local_path=tmp_path / "data",
            logging_level="ERROR",
            enable_seeding=False,
        )
    )

    asset = client.get("/assets/index-abc123.js")
    assert asset.status_code == 200
    assert asset.headers["cache-control"] == "public, max-age=31536000, immutable"

    manifest = client.get("/manifest.json")
    assert manifest.status_code == 200
    assert "cache-control" not in manifest.headers

    index = client.get("/app/")
    assert index.headers["cache-control"] == "no-cache"


def test_asset_scripts_and_styles_are_gzipped_when_accepted(tmp_path, monkeypatch):
    """FastAPI serves the build without compression of its own.

    Scripts and styles under ``assets/`` are sent gzip compressed to clients
    that accept it and as they are to clients that do not; other asset types
    such as fonts are already compressed and are never gzipped again.
    """
    script = b"export const value = 1;\n" * 200
    build = tmp_path / "build"
    (build / "assets").mkdir(parents=True)
    (build / "index.html").write_text("<html></html>")
    (build / "assets" / "index-abc123.js").write_bytes(script)
    (build / "assets" / "font-abc123.woff2").write_bytes(b"woff2")
    monkeypatch.setenv("FRONT_BUILD_PATH", str(build))
    client = TestClient(
        create_app(
            local_path=tmp_path / "data",
            logging_level="ERROR",
            enable_seeding=False,
        )
    )

    gzipped = client.get("/assets/index-abc123.js", headers={"Accept-Encoding": "gzip"})
    assert gzipped.status_code == 200
    assert gzipped.headers["content-encoding"] == "gzip"
    assert gzipped.headers["content-type"].startswith("text/javascript")
    assert gzipped.headers["vary"] == "Accept-Encoding"
    assert int(gzipped.headers["content-length"]) < len(script)
    assert gzipped.content == script

    plain = client.get(
        "/assets/index-abc123.js", headers={"Accept-Encoding": "identity"}
    )
    assert "content-encoding" not in plain.headers
    assert plain.content == script

    font = client.get("/assets/font-abc123.woff2", headers={"Accept-Encoding": "gzip"})
    assert "content-encoding" not in font.headers
    assert font.content == b"woff2"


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


def test_a_run_interrupted_before_an_upgrade_is_closed_on_the_first_start(
    monkeypatch, tmp_path
):
    """The external consumer must find the database already migrated.

    It closes the jobs the previous version left running as soon as it starts,
    and that fails on the old schema, which left their runs started forever
    (#1156). Here the consumer process is replaced by that closing step, run
    at the moment the process would be spawned.
    """
    # main() exports the data folder and the plugins directory
    monkeypatch.setattr(os, "environ", os.environ.copy())
    monkeypatch.setattr(sys, "path", sys.path.copy())
    for name in ("DATABASE_URL", "APPIMAGE", "APPDIR"):
        monkeypatch.delenv(name, raising=False)

    db_url = f"sqlite:///{tmp_path / 'db.sqlite'}"
    # The revision before the one that added run.resolved_parameters
    command.upgrade(alembic_config(db_url), "b5d7e9f1a3c6")
    engine = create_engine(db_url)
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "INSERT INTO run (id, created, last_modified, model_name, parameters,"
            " optimizer_name, optimizer_parameters, goal_metric, name, status,"
            " model_session_id) VALUES (1, '2026-01-01 00:00:00',"
            " '2026-01-01 00:00:00', 'SVC', '{}', '', '{}', '', 'run',"
            " 'STARTED', 1)"
        )
    monkeypatch.setitem(di._services, "session_factory", sessionmaker(engine))

    queue = HueyJobQueue("job_queue", path_db=str(tmp_path))
    queue.put(ModelJob(run_id=1))
    with sqlite3.connect(queue.db_path) as conn:
        conn.execute("UPDATE task_copy SET status = 'started'")

    closed = []

    def start_consumer(*args, **kwargs):
        closed.append(queue.reconcile_interrupted_jobs())
        return SimpleNamespace(pid=0, terminate=lambda: None, wait=lambda timeout: None)

    monkeypatch.setattr("DashAI.__main__.subprocess.Popen", start_consumer)
    monkeypatch.setattr("DashAI.__main__._start_backend_server", lambda **kwargs: None)

    main(local_path=tmp_path, logging_level=LoggingLevel.ERROR, no_browser=True)

    with engine.connect() as conn:
        status = conn.exec_driver_sql("SELECT status FROM run").scalar_one()
    engine.dispose()
    assert closed == [1]
    assert status == "ERROR"
