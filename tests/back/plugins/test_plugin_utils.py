import sys
import types
from abc import ABCMeta
from typing import Final
from unittest.mock import Mock, patch

import pytest
import requests

from DashAI.back.config_object import ConfigObject
from DashAI.back.dependencies.registry.component_registry import ComponentRegistry
from DashAI.back.plugins.environment import get_plugins_directory
from DashAI.back.plugins.utils import (
    _display_author,
    _get_all_plugins,
    _is_verified_author,
    _license_name,
    get_available_plugins,
    get_plugin_by_name_from_pypi,
    get_plugins_from_pypi,
    install_plugin,
    pypi_project_exists,
    uninstall_plugin,
    unregister_plugin_components,
)


@pytest.fixture(autouse=True)
def _isolated_plugins_directory(tmp_path, monkeypatch):
    """Keep the plugins directory the tests activate out of the real home."""
    monkeypatch.setenv("DASHAI_LOCAL_PATH", str(tmp_path))


class DummyBaseComponent(ConfigObject, metaclass=ABCMeta):
    """Dummy base class representing a component"""

    TYPE: Final[str] = "Component"


class DummyComponent1(DummyBaseComponent):
    pass


class DummyComponent2(DummyBaseComponent):
    pass


def test_get_all_plugins_with_proxy():
    mock_client = Mock()
    mock_client.json.return_value = {
        "meta": {"_last-serial": 0, "api-version": "1.0"},
        "projects": [
            {"_last-serial": 0, "name": "DashAI"},
            {"_last-serial": 1, "name": "dashai-tabular-classification-package"},
            {"_last-serial": 2, "name": "scikit-learn"},
        ],
    }
    mock_client.status_code = 200
    with patch("requests.get") as MockServerProxy:
        MockServerProxy.return_value = mock_client
        packages = _get_all_plugins()

    assert packages == [
        "DashAI",
        "dashai-tabular-classification-package",
        "scikit-learn",
    ]


def test_get_plugin_by_name_from_pypi():
    # Mockear la solicitud HTTP exitosa
    mock_response = Mock()
    json_return = {
        "info": {
            "author": "DashAI Team",
            "version": "0.1.0",
            "keywords": "DashAI,Package,Model,Dataloader",
            "description": "# Description \n",
            "description_content_type": "text/markdown",
            "name": "tabular-classification-package",
            "summary": "Tabular Classification Package",
        },
    }
    mock_response.json.return_value = json_return
    with patch("requests.get", return_value=mock_response):
        plugin_data = get_plugin_by_name_from_pypi("test_plugin")
    print("plugin_data", plugin_data)
    assert plugin_data == {
        "author": "DashAI Team",
        "verified": True,
        "license": "Unknown",
        "installed_version": "0.1.0",
        "lastest_version": "0.1.0",
        "tags": [
            {"name": "DashAI"},
            {"name": "Package"},
            {"name": "Model"},
            {"name": "Dataloader"},
        ],
        "description": "# Description \n",
        "description_content_type": "text/markdown",
        "name": "tabular-classification-package",
        "summary": "Tabular Classification Package",
    }


def test_get_plugin_by_name_from_pypi_with_other_tags():
    # Mockear la solicitud HTTP exitosa
    mock_response = Mock()
    json_return = {
        "info": {
            "author": "DashAI Team",
            "version": "0.1.0",
            "keywords": "DashAI,Package,Model,Dataloader,Other",
            "description": "# Description \n",
            "description_content_type": "text/markdown",
            "name": "tabular-classification-package",
            "summary": "Tabular Classification Package",
        },
    }
    mock_response.json.return_value = json_return
    with patch("requests.get", return_value=mock_response):
        plugin_data = get_plugin_by_name_from_pypi("test_plugin")

    assert plugin_data == {
        "author": "DashAI Team",
        "verified": True,
        "license": "Unknown",
        "installed_version": "0.1.0",
        "lastest_version": "0.1.0",
        "tags": [
            {"name": "DashAI"},
            {"name": "Package"},
            {"name": "Model"},
            {"name": "Dataloader"},
        ],
        "description": "# Description \n",
        "description_content_type": "text/markdown",
        "name": "tabular-classification-package",
        "summary": "Tabular Classification Package",
    }


def test_get_plugins_from_pypi():
    # Mock GET /simple/
    server_proxy_mock = Mock()
    server_proxy_mock.json.return_value = {
        "meta": {"_last-serial": 0, "api-version": "1.0"},
        "projects": [
            {"_last-serial": 0, "name": "image-classification-package"},
            {"_last-serial": 1, "name": "dashai-tabular-classification-package"},
            {"_last-serial": 2, "name": "scikit-dashai-learn"},
        ],
    }
    server_proxy_mock.status_code = 200

    # Mock GET /simple/<project>/ (status)
    status_mock = Mock()
    status_mock.status_code = 200
    status_mock.raise_for_status.return_value = None
    status_mock.json.return_value = {"project-status": {"status": "active"}}

    # Mock GET /pypi/<project>/json
    request_mock = Mock()
    request_mock.json.return_value = {
        "info": {
            "author": "DashAI Team",
            "version": "0.1.0",
            "keywords": "DashAI,Package,Model,Dataloader",
            "description": "# Description \n",
            "description_content_type": "text/markdown",
            "name": "dashai-tabular-classification-package",
            "summary": "Tabular Classification Package",
        },
    }

    with patch(
        "requests.get",
        side_effect=[server_proxy_mock, status_mock, request_mock],
    ):
        plugins = get_plugins_from_pypi()

    assert plugins == [
        {
            "author": "DashAI Team",
            "verified": True,
            "license": "Unknown",
            "installed_version": "0.1.0",
            "lastest_version": "0.1.0",
            "tags": [
                {"name": "DashAI"},
                {"name": "Package"},
                {"name": "Model"},
                {"name": "Dataloader"},
            ],
            "description": "# Description \n",
            "description_content_type": "text/markdown",
            "name": "dashai-tabular-classification-package",
            "summary": "Tabular Classification Package",
        }
    ]


@pytest.mark.parametrize(
    ("author", "author_email", "expected"),
    [
        ("DashAI team", "dashaisoftware@gmail.com", True),
        ("Someone else", "DashAI team <dashaisoftware@gmail.com>", True),
        ("dashai team", "", True),
        ("Third party", "other@example.com", False),
        (None, None, False),
        ("DashAI", "info@dashai.org", False),
    ],
)
def test_is_verified_author(author, author_email, expected):
    assert _is_verified_author(author, author_email) is expected


@pytest.mark.parametrize(
    ("author", "author_email", "owner", "expected"),
    [
        ("nicolasnast-png", None, "SirNasti", True),
        ("Third party", "other@example.com", "emdiaz", True),
        ("Third party", "other@example.com", "erickfmm", False),
    ],
)
def test_plugin_is_verified_when_a_verified_pypi_account_owns_it(
    author, author_email, owner, expected
):
    response_mock = Mock()
    response_mock.json.return_value = {
        "info": {
            "author": author,
            "author_email": author_email,
            "version": "0.1.0",
            "keywords": "",
            "name": "dashai-some-plugin",
        },
        "ownership": {
            "organization": None,
            "roles": [{"role": "Owner", "user": owner}],
        },
    }

    with patch("requests.get", return_value=response_mock):
        plugin = get_plugin_by_name_from_pypi("dashai-some-plugin")

    assert plugin["verified"] is expected


def test_uninstall_plugin():
    entry_points_mock = Mock()
    entry_points_mock.side_effect = [
        [
            Mock(load=lambda: DummyComponent1, name="Plugin1"),
            Mock(load=lambda: DummyComponent2, name="Plugin2"),
        ],
        [Mock(load=lambda: DummyComponent2, name="Plugin2")],
    ]
    uninstall_requirement_mock = Mock(return_value=["plugin1"])

    with patch("DashAI.back.plugins.utils.entry_points", entry_points_mock):  # noqa: SIM117
        with patch(
            "DashAI.back.plugins.utils.uninstall_requirement",
            uninstall_requirement_mock,
        ):
            uninsalled_plugins = uninstall_plugin("Plugin1")

    assert uninsalled_plugins == {DummyComponent1}
    assert entry_points_mock.call_count == 2
    uninstall_requirement_mock.assert_called_once_with("Plugin1")


def test_uninstall_plugin_forgets_the_modules_of_the_plugin():
    """A reinstalled plugin must import its new code, not the cached old one."""
    package_dir = get_plugins_directory() / "fake_dashai_plugin"
    package = types.ModuleType("fake_dashai_plugin")
    package.__file__ = str(package_dir / "__init__.py")
    model = types.ModuleType("fake_dashai_plugin.model")
    model.__file__ = str(package_dir / "model.py")
    plugin_class = type(
        "FakePluginComponent", (DummyBaseComponent,), {"__module__": model.__name__}
    )
    entry_points_mock = Mock(
        side_effect=[[Mock(load=lambda: plugin_class, name="FakePluginComponent")], []]
    )
    cached = {package.__name__: package, model.__name__: model}

    with (
        patch.dict(sys.modules, cached),
        patch("DashAI.back.plugins.utils.entry_points", entry_points_mock),
        patch("DashAI.back.plugins.utils.uninstall_requirement"),
    ):
        assert uninstall_plugin("fake-dashai-plugin") == {plugin_class}
        assert "fake_dashai_plugin" not in sys.modules
        assert "fake_dashai_plugin.model" not in sys.modules


def test_uninstall_plugin_keeps_modules_outside_the_plugins_directory():
    entry_points_mock = Mock(
        side_effect=[[Mock(load=lambda: DummyComponent1, name="Plugin1")], []]
    )

    with (
        patch("DashAI.back.plugins.utils.entry_points", entry_points_mock),
        patch("DashAI.back.plugins.utils.uninstall_requirement"),
    ):
        uninstall_plugin("Plugin1")

    assert DummyComponent1.__module__ in sys.modules


def test_install_plugin():
    entry_points_mock = Mock()
    entry_points_mock.side_effect = [
        [Mock(load=lambda: DummyComponent1, name="Plugin1")],
        [
            Mock(load=lambda: DummyComponent1, name="Plugin1"),
            Mock(load=lambda: DummyComponent2, name="Plugin2"),
        ],
    ]
    install_requirement_mock = Mock(return_value=["plugin2"])

    with patch("DashAI.back.plugins.utils.entry_points", entry_points_mock):  # noqa: SIM117
        with patch(
            "DashAI.back.plugins.utils.install_requirement", install_requirement_mock
        ):
            installed_plugins = install_plugin("Plugin2")

    assert installed_plugins == {DummyComponent2}
    install_requirement_mock.assert_called_once_with("Plugin2")


def test_get_available_plugins_skips_entry_points_that_fail_to_load():
    def broken_load():
        raise ImportError("missing dependency")

    entry_points_mock = Mock(
        return_value=[
            Mock(load=broken_load, name="Broken"),
            Mock(load=lambda: DummyComponent2, name="Plugin2"),
        ]
    )

    with patch("DashAI.back.plugins.utils.entry_points", entry_points_mock):
        plugins = get_available_plugins()

    assert plugins == [DummyComponent2]


def test_get_available_plugins_deduplicates_repeated_entry_points():
    entry_points_mock = Mock(
        return_value=[
            Mock(load=lambda: DummyComponent1, name="Plugin1"),
            Mock(load=lambda: DummyComponent1, name="Plugin1"),
        ]
    )

    with patch("DashAI.back.plugins.utils.entry_points", entry_points_mock):
        plugins = get_available_plugins()

    assert plugins == [DummyComponent1]


def test_unregister_plugin_components():
    component_registry = ComponentRegistry(
        initial_components=[DummyComponent1, DummyComponent2]
    )

    unregistered_components = unregister_plugin_components(
        [DummyComponent1], component_registry
    )
    registry_components = component_registry.registry["Component"]

    assert unregistered_components == [DummyComponent1]
    assert len(registry_components) == 1
    assert "DummyComponent1" not in registry_components
    assert "DummyComponent2" in registry_components


def test_get_all_plugins_sets_a_request_timeout():
    response_mock = Mock()
    response_mock.status_code = 200
    response_mock.json.return_value = {"projects": []}

    with patch("requests.get", return_value=response_mock) as get_mock:
        _get_all_plugins()

    assert get_mock.call_args.kwargs.get("timeout") is not None


def test_get_plugin_by_name_from_pypi_sets_a_request_timeout():
    response_mock = Mock()
    response_mock.json.return_value = {
        "info": {
            "author": "DashAI Team",
            "version": "0.1.0",
            "keywords": "",
            "name": "dashai-test-package",
        },
    }

    with patch("requests.get", return_value=response_mock) as get_mock:
        get_plugin_by_name_from_pypi("dashai-test-package")

    assert get_mock.call_args.kwargs.get("timeout") is not None


def test_get_plugins_from_pypi_skips_a_plugin_when_pypi_does_not_answer():
    """A network failure on one plugin must not abort the whole listing."""
    with (
        patch(
            "DashAI.back.plugins.utils._get_all_plugins",
            return_value=["dashai-first", "dashai-second"],
        ),
        patch(
            "DashAI.back.plugins.utils._get_pypi_project_status",
            return_value="active",
        ),
        patch(
            "DashAI.back.plugins.utils.get_plugin_by_name_from_pypi",
            side_effect=[
                requests.exceptions.ReadTimeout("pypi did not answer"),
                {"name": "dashai-second"},
            ],
        ),
    ):
        plugins = get_plugins_from_pypi()

    assert plugins == [{"name": "dashai-second"}]


@pytest.mark.parametrize(
    ("status_code", "expected"),
    [(200, True), (404, False), (503, None)],
)
def test_pypi_project_exists_reads_the_status_code(status_code, expected):
    with patch("requests.get", return_value=Mock(status_code=status_code)):
        assert pypi_project_exists("dashai-some-plugin") is expected


def test_pypi_project_exists_is_unknown_without_a_connection():
    with patch("requests.get", side_effect=requests.ConnectionError):
        assert pypi_project_exists("dashai-some-plugin") is None


@pytest.mark.parametrize(
    ("author", "author_email", "expected"),
    [
        ("DashAI Team", "dashaisoftware@gmail.com", "DashAI Team"),
        ("Pablo Badilla, IDIA-tt", None, "Pablo Badilla, IDIA-tt"),
        (None, "Diego Olguin-Wende <diego@example.org>", "Diego Olguin-Wende"),
        (
            "",
            "Jane Doe <jane@example.org>, John Roe <john@example.org>",
            "Jane Doe, John Roe",
        ),
        (None, '"Doe, Jane" <jane@example.org>', "Doe, Jane"),
        ("   ", "Jane Doe <jane@example.org>", "Jane Doe"),
        (None, "jane@example.org", "Unknown author"),
        ("", "", "Unknown author"),
        (None, None, "Unknown author"),
    ],
    ids=[
        "author kept",
        "author list kept",
        "name from author email",
        "several names from author email",
        "quoted name with a comma",
        "blank author",
        "bare email",
        "empty metadata",
        "missing metadata",
    ],
)
def test_display_author(author, author_email, expected):
    assert _display_author(author, author_email) == expected


MIT_LICENSE_TEXT = (
    "MIT License\n\nCopyright (c) 2026 Jane Doe\n\n"
    "Permission is hereby granted, free of charge, to any person obtaining a copy"
)


@pytest.mark.parametrize(
    ("info", "expected"),
    [
        (
            {
                "license_expression": "MIT",
                "license": "Apache 2.0",
                "classifiers": ["License :: OSI Approved :: BSD License"],
            },
            "MIT",
        ),
        ({"license_expression": "  ", "license": "Apache 2.0"}, "Apache 2.0"),
        (
            {
                "license": "BSD-3-Clause",
                "classifiers": ["License :: OSI Approved :: MIT License"],
            },
            "BSD-3-Clause",
        ),
        (
            {
                "license": MIT_LICENSE_TEXT,
                "classifiers": ["License :: OSI Approved :: MIT License"],
            },
            "MIT License",
        ),
        ({"license": "x" * 200}, "Unknown"),
        (
            {
                "license": "UNKNOWN",
                "classifiers": [
                    "Programming Language :: Python :: 3",
                    "License :: OSI Approved :: Apache Software License",
                ],
            },
            "Apache Software License",
        ),
        (
            {
                "classifiers": [
                    "License :: OSI Approved",
                    "License :: OSI Approved :: MIT License",
                    "License :: OSI Approved :: MIT License",
                    "License :: Other/Proprietary License",
                ]
            },
            "MIT License, Other/Proprietary License",
        ),
        (
            {"license_expression": None, "license": None, "classifiers": []},
            "Unknown",
        ),
        ({"classifiers": None}, "Unknown"),
        ({}, "Unknown"),
    ],
    ids=[
        "license expression first",
        "blank expression falls back to license",
        "short license name before classifiers",
        "whole license text ignored",
        "long single line ignored",
        "setuptools placeholder ignored",
        "license classifiers",
        "empty metadata",
        "null classifiers",
        "missing metadata",
    ],
)
def test_license_name(info, expected):
    assert _license_name(info) == expected


@pytest.mark.parametrize(
    ("author_email", "expected_author", "expected_verified"),
    [
        ("DashAI Team <dashaisoftware@gmail.com>", "DashAI Team", True),
        ("Jane Doe <jane@example.org>", "Jane Doe", False),
    ],
)
def test_get_plugin_by_name_from_pypi_reads_author_email_and_license(
    author_email, expected_author, expected_verified
):
    mock_response = Mock()
    mock_response.json.return_value = {
        "info": {
            "author": None,
            "author_email": author_email,
            "license": None,
            "license_expression": "Apache-2.0",
            "classifiers": ["License :: OSI Approved :: MIT License"],
            "version": "0.2.0",
            "keywords": "DashAI,Model",
            "description": "",
            "description_content_type": "text/markdown",
            "name": "dashai-sample-plugin",
            "summary": "Sample plugin",
        },
    }
    with patch("requests.get", return_value=mock_response):
        plugin_data = get_plugin_by_name_from_pypi("dashai-sample-plugin")

    assert plugin_data["author"] == expected_author
    assert plugin_data["verified"] is expected_verified
    assert plugin_data["license"] == "Apache-2.0"
