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
