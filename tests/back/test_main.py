from fastapi.testclient import TestClient

from DashAI.back.app import create_app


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
