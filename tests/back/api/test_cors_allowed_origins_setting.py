"""The CORS_ALLOWED_ORIGINS setting lets the pages of a proxy save.

Kept in its own module: building a second app replaces the global ``di``
services, which would leak into the other tests of a shared module.
"""

from fastapi.testclient import TestClient

from DashAI.back.app import create_app


def test_a_listed_origin_can_save_through_a_proxy_that_changes_the_host(
    tmp_path, monkeypatch
):
    monkeypatch.setenv(
        "CORS_ALLOWED_ORIGINS", "http://localhost:3000, https://dashai.example.org"
    )
    app = create_app(local_path=tmp_path, logging_level="ERROR", enable_seeding=False)
    try:
        client = TestClient(app)
        client.get("/api/v1/auth/launch")

        def save(name, origin):
            return client.post(
                "/api/v1/folder/",
                json={"name": name},
                headers={"Host": "127.0.0.1:8000", "Origin": origin},
            ).status_code

        assert save("listed", "https://dashai.example.org") == 201
        assert save("not listed", "https://other.example.org") == 403
        assert save("other port", "https://dashai.example.org:8443") == 403
    finally:
        app.container._services["engine"].dispose()
