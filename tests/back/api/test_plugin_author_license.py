from unittest.mock import Mock, patch

from fastapi.testclient import TestClient


def _pypi_info(name: str, **fields) -> dict:
    info = {
        "author": None,
        "author_email": None,
        "license": None,
        "license_expression": None,
        "classifiers": [],
        "version": "0.1.0",
        "keywords": "DashAI,Model",
        "description": "",
        "description_content_type": "text/markdown",
        "name": name,
        "summary": f"{name} summary",
    }
    info.update(fields)
    return info


def _pypi_responses(info: dict) -> list:
    index = Mock()
    index.status_code = 200
    index.json.return_value = {
        "meta": {"_last-serial": 0, "api-version": "1.0"},
        "projects": [{"_last-serial": 0, "name": info["name"]}],
    }
    project_status = Mock()
    project_status.status_code = 200
    project_status.raise_for_status.return_value = None
    project_status.json.return_value = {"project-status": {"status": "active"}}
    metadata = Mock()
    metadata.json.return_value = {"info": info}
    return [index, project_status, metadata]


def _refresh(client: TestClient, info: dict) -> None:
    with patch("requests.get", side_effect=_pypi_responses(info)):
        response = client.post("/api/v1/plugin/index")
    assert response.status_code == 201, response.text


def _listed(client: TestClient, name: str) -> dict:
    response = client.get("/api/v1/plugin/")
    assert response.status_code == 200, response.text
    return next(plugin for plugin in response.json() if plugin["name"] == name)


def test_get_routes_return_the_author_and_license_read_from_pypi(
    client: TestClient,
):
    _refresh(
        client,
        _pypi_info(
            "dashai-jane-plugin",
            author_email="Jane Doe <jane@example.org>",
            license_expression="MIT",
        ),
    )

    listed = _listed(client, "dashai-jane-plugin")
    assert listed["author"] == "Jane Doe"
    assert listed["license"] == "MIT"
    assert listed["verified"] is False

    response = client.get(f"/api/v1/plugin/{listed['id']}")
    assert response.status_code == 200, response.text
    plugin = response.json()
    assert plugin["author"] == "Jane Doe"
    assert plugin["license"] == "MIT"


def test_verified_author_from_author_email_is_the_author_shown(client: TestClient):
    _refresh(
        client,
        _pypi_info(
            "dashai-official-plugin",
            author_email="DashAI Team <dashaisoftware@gmail.com>",
            classifiers=["License :: OSI Approved :: MIT License"],
        ),
    )

    plugin = _listed(client, "dashai-official-plugin")
    assert plugin["author"] == "DashAI Team"
    assert plugin["verified"] is True
    assert plugin["license"] == "MIT License"


def test_plugin_without_license_metadata_is_unknown(client: TestClient):
    _refresh(client, _pypi_info("dashai-bare-plugin"))

    plugin = _listed(client, "dashai-bare-plugin")
    assert plugin["author"] == "Unknown author"
    assert plugin["license"] == "Unknown"


def test_plugin_posted_without_license_is_unknown(client: TestClient):
    response = client.post(
        "/api/v1/plugin/",
        json=[
            {
                "name": "dashai-posted-plugin",
                "author": "DashAI team",
                "installed_version": "0.0.1",
                "lastest_version": "0.0.1",
                "tags": [{"name": "DashAI"}],
                "summary": "Posted plugin",
                "description": "",
                "description_content_type": "text/markdown",
            }
        ],
    )
    assert response.status_code == 201, response.text

    assert _listed(client, "dashai-posted-plugin")["license"] == "Unknown"


def test_refresh_fills_the_license_of_a_plugin_already_listed(client: TestClient):
    assert _listed(client, "dashai-posted-plugin")["license"] == "Unknown"

    _refresh(
        client,
        _pypi_info(
            "dashai-posted-plugin",
            author="DashAI team",
            license="BSD-3-Clause",
        ),
    )

    assert _listed(client, "dashai-posted-plugin")["license"] == "BSD-3-Clause"


def test_upgrade_stores_the_new_author_and_license(client: TestClient):
    plugin_id = _listed(client, "dashai-jane-plugin")["id"]
    metadata = Mock()
    metadata.json.return_value = {
        "info": _pypi_info(
            "dashai-jane-plugin",
            version="0.2.0",
            author="Jane Doe, John Roe",
            license_expression="Apache-2.0",
        )
    }

    with (
        patch("requests.get", return_value=metadata),
        patch("DashAI.back.plugins.utils.install_requirement"),
    ):
        response = client.patch(f"/api/v1/plugin/{plugin_id}/upgrade")

    assert response.status_code == 200, response.text
    plugin = client.get(f"/api/v1/plugin/{plugin_id}").json()
    assert plugin["author"] == "Jane Doe, John Roe"
    assert plugin["license"] == "Apache-2.0"
    assert plugin["lastest_version"] == "0.2.0"
