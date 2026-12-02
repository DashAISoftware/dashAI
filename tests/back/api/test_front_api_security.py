"""Security test for the static-file endpoint.

``GET /{file:path}`` serves the compiled frontend. It used to join the raw
request path onto the build dir with ``Path(...).absolute()``, which does not
collapse ``..`` segments, so a crafted path escaped the build dir and let the
server read arbitrary files (path traversal). The endpoint must refuse any
target that does not resolve inside the build dir.
"""

from pathlib import Path


def _build_path(client) -> Path:
    config = client.app.container._services["config"]
    return Path(config["FRONT_BUILD_PATH"]).resolve()


def test_static_file_cannot_escape_build_dir(client):
    """A ``..`` traversal must not expose a file outside the build dir."""
    base = _build_path(client)
    base.mkdir(parents=True, exist_ok=True)
    # Keep the sentinel on the same drive as the build dir, so the traversal is
    # expressible on Windows too (a ".." path cannot cross drives, and
    # os.path.relpath across drives raises).
    secret = base.parent / "secret_traversal_probe.txt"
    secret.write_text("TOP_SECRET_FRONT_TRAVERSAL")
    try:
        # Climb to the drive root with plenty of "..", then descend to the
        # sentinel by its path from the root. The slashes are encoded so the
        # HTTP client does not collapse the ".." segments before they reach
        # the server (the raw ".." vector gets normalized away client-side).
        from_root = secret.relative_to(secret.anchor).as_posix()
        traversal = "../" * 40 + from_root
        encoded = traversal.replace("/", "%2F")
        response = client.get(f"/{encoded}")
        assert "TOP_SECRET_FRONT_TRAVERSAL" not in response.text
    finally:
        secret.unlink(missing_ok=True)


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
