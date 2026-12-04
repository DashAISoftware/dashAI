"""Generated media is served only from the images folder.

The file route takes a name and joins it to ``IMAGES_PATH``. On Windows a
name can carry "..\\" or a whole absolute path, which would let any
signed-in user read any file the server can reach: the database, the
session secret or another project's datasets.
"""

import uuid
from pathlib import Path
from urllib.parse import quote

import pytest


@pytest.fixture
def images_path(client):
    path = Path(client.app.container["config"]["IMAGES_PATH"])
    path.mkdir(parents=True, exist_ok=True)
    return path


@pytest.fixture
def outside_file(images_path):
    """A file next to the images folder, outside of it."""
    path = images_path.parent / f"outside_images_{uuid.uuid4().hex}.txt"
    path.write_text("secret")
    yield path
    path.unlink(missing_ok=True)


def _get(client, name):
    return client.get(f"/api/v1/generative-process/file/{quote(name, safe='')}")


def test_generated_files_are_served(client, images_path):
    image = images_path / f"{uuid.uuid4().hex}.png"
    image.write_bytes(b"\x89PNG")
    try:
        response = _get(client, image.name)
        assert response.status_code == 200, response.text
        assert response.content == b"\x89PNG"
        assert response.headers["content-type"] == "image/png"
    finally:
        image.unlink()


@pytest.mark.parametrize("relative", [True, False])
def test_files_outside_the_images_folder_are_not_served(client, outside_file, relative):
    name = f"..\\{outside_file.name}" if relative else str(outside_file.resolve())

    response = _get(client, name)

    assert response.status_code == 404, response.text
    assert b"secret" not in response.content
