"""Security test for the static-file endpoint.

``GET /{file:path}`` serves the compiled frontend. It used to join the raw
request path onto the build dir with ``Path(...).absolute()``, which does not
collapse ``..`` segments, so a crafted path escaped the build dir and let the
server read arbitrary files (path traversal). The endpoint must refuse any
target that does not resolve inside the build dir.
"""

import os
from pathlib import Path


def _build_path(client) -> Path:
    config = client.app.container._services["config"]
    return Path(config["FRONT_BUILD_PATH"]).resolve()


def test_static_file_cannot_escape_build_dir(client, tmp_path):
    """A ``..`` traversal must not expose a file outside the build dir."""
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP_SECRET_FRONT_TRAVERSAL")

    base = _build_path(client)
    rel = os.path.relpath(secret, base)
    # Encode the slashes so the HTTP client does not collapse the ".."
    # segments before they reach the server (the raw ".." vector gets
    # normalized away client-side).
    encoded = rel.replace(os.sep, "/").replace("/", "%2F")

    response = client.get(f"/{encoded}")

    assert "TOP_SECRET_FRONT_TRAVERSAL" not in response.text


def test_static_file_inside_build_dir_is_served(client):
    """A legitimate file inside the build dir is still served normally."""
    base = _build_path(client)
    base.mkdir(parents=True, exist_ok=True)
    asset = base / "probe.txt"
    asset.write_text("LEGIT_ASSET_BODY")
    try:
        response = client.get("/probe.txt")
        assert response.status_code == 200
        assert response.text == "LEGIT_ASSET_BODY"
    finally:
        asset.unlink(missing_ok=True)
