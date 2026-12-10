"""Endpoints that serve files never read outside the folder they serve."""

import asyncio

import pytest
from fastapi import HTTPException

from DashAI.back.api.api_v1.endpoints.generative_process import get_generative_file


def test_a_generated_file_is_served(tmp_path):
    images = tmp_path / "images"
    images.mkdir()
    (images / "out.png").write_bytes(b"png")

    response = asyncio.run(get_generative_file("out.png", {"IMAGES_PATH": images}))

    assert str(response.path).endswith("out.png")


@pytest.mark.parametrize("name", ["../secret.txt", "{outside}"])
def test_a_generated_file_outside_the_images_folder_is_refused(tmp_path, name):
    images = tmp_path / "images"
    images.mkdir()
    secret = tmp_path / "secret.txt"
    secret.write_text("secret")
    name = name.format(outside=secret)

    with pytest.raises(HTTPException) as refused:
        asyncio.run(get_generative_file(name, {"IMAGES_PATH": images}))

    assert refused.value.status_code == 404


def test_a_component_image_outside_the_images_folder_gets_the_placeholder(
    client, monkeypatch
):
    registry = client.app.container["component_registry"]
    metadata = registry["LinearRegression"].setdefault("metadata", {})
    monkeypatch.setitem(metadata, "image_preview", "../../config.py")

    response = client.get("/api/v1/component/image/LinearRegression/")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/svg+xml")
    assert b"DefaultSettings" not in response.content
