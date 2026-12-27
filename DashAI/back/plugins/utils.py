import importlib
import json
import logging
import pathlib
import sys
from email.utils import getaddresses
from typing import TYPE_CHECKING, Dict, Iterable, List, Optional, Tuple

import requests

from DashAI.back.core.enums.plugin_tags import PluginTag
from DashAI.back.plugins.environment import (
    activate_plugins_directory,
    get_plugins_directory,
)
from DashAI.back.plugins.installer import (
    PluginInstallError,
    install_requirement,
    uninstall_requirement,
)

if TYPE_CHECKING:
    from DashAI.back.dependencies.registry.component_registry import ComponentRegistry

if sys.version_info < (3, 10):
    from importlib_metadata import entry_points
else:
    from importlib.metadata import entry_points

logger = logging.getLogger(__name__)

__all__ = [
    "PluginInstallError",
    "forget_plugin_modules",
    "get_available_plugins",
    "get_plugin_by_name_from_pypi",
    "get_plugins_from_pypi",
    "install_plugin",
    "plugin_refusals",
    "register_plugin_components",
    "uninstall_plugin",
    "unregister_plugin_components",
]

_PYPI_SIMPLE_JSON_ACCEPT = "application/vnd.pypi.simple.v1+json"
_PYPI_SIMPLE_URL = "https://pypi.org/simple/"
_REQUEST_TIMEOUT_SECONDS = 15
_MAX_LICENSE_NAME_LENGTH = 80

_UNKNOWN_AUTHOR = "Unknown author"
_UNKNOWN_LICENSE = "Unknown"

# Author metadata that identifies a plugin as published by the official
# DashAI account (PyPI user "dashai.nocode"). PyPI does not expose the
# uploader account through its API, so verification is approximated by
# matching the package's declared author metadata.
_VERIFIED_AUTHOR_EMAIL = "dashaisoftware@gmail.com"
_VERIFIED_AUTHOR_NAME = "dashai team"
_VERIFIED_PYPI_USERS = frozenset({"sirnasti", "emdiaz"})


def _is_verified_author(
    author: str, author_email: str, pypi_users: Iterable[str] = ()
) -> bool:
    """Check whether a plugin's author metadata matches the official DashAI
    account or the project is held by a verified PyPI account.

    Parameters
    ----------
    author : str
        The author name declared in the package metadata.
    author_email : str
        The author email declared in the package metadata. PyPI may format
        this as a bare address or as "Name <address>".
    pypi_users : Iterable[str], optional
        The PyPI usernames holding a role on the project, as listed in the
        "ownership" field of the PyPI JSON API. Compared case insensitively.

    Returns
    -------
    bool
        True if the metadata matches the official DashAI author or any of the
        PyPI users is verified, else False.
    """
    email = (author_email or "").lower()
    name = (author or "").lower()
    users = {(user or "").lower() for user in pypi_users}
    return (
        _VERIFIED_AUTHOR_EMAIL in email
        or name == _VERIFIED_AUTHOR_NAME
        or not users.isdisjoint(_VERIFIED_PYPI_USERS)
    )


def _get_pypi_project_status(plugin_name: str) -> str:
    """
    Retrieve PyPI project status marker using the Simple API project endpoint.

    Returns
    -------
    str
        One of: "active", "archived", "quarantined" (or other future values).
        Defaults to "active" on missing marker.
        Returns "unknown" on request/parse errors.
    """
    try:
        response = requests.get(
            f"{_PYPI_SIMPLE_URL}{plugin_name}/",
            headers={"Accept": _PYPI_SIMPLE_JSON_ACCEPT},
            timeout=_REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        data = response.json()
        project_status = data.get("project-status") or {}
        return (project_status.get("status") or "active").lower()
    except Exception:
        return "unknown"


def _get_all_plugins() -> List[str]:
    """
    Make a request to PyPI server to get all package names.

    Returns
    ----------
    List[str]
        A list with the names of all PyPI packages
    """

    # Define the URL for PyPI Simple API
    url = "https://pypi.org/simple/"

    # Set the appropriate headers to request JSON format
    headers = {"Accept": "application/vnd.pypi.simple.v1+json"}

    # Send a GET request to the API
    response = requests.get(url, headers=headers, timeout=_REQUEST_TIMEOUT_SECONDS)

    # Check for a successful response
    if response.status_code == 200:
        data = response.json()
        projects = data.get("projects", [])
        packages = [project["name"] for project in projects]

    else:
        print(f"Failed to retrieve packages. Status code: {response.status_code}")
        packages = []

    return packages


def pypi_project_exists(plugin_name: str) -> Optional[bool]:
    """Ask PyPI whether a project is published.

    Parameters
    ----------
    plugin_name : str
        The distribution name to look up.

    Returns
    -------
    bool or None
        ``True`` if PyPI has it, ``False`` if PyPI answers it does not exist,
        and ``None`` when PyPI could not be asked (no connection, an error).
    """
    try:
        response = requests.get(
            f"https://pypi.org/pypi/{plugin_name}/json",
            timeout=_REQUEST_TIMEOUT_SECONDS,
        )
    except requests.RequestException:
        return None
    if response.status_code == 200:
        return True
    if response.status_code == 404:
        return False
    return None


def _display_author(author: Optional[str], author_email: Optional[str]) -> str:
    """Build the author shown for a plugin from the metadata the verified
    check reads.

    Parameters
    ----------
    author : str or None
        The author name declared in the package metadata. When it is not
        empty it is returned unchanged.
    author_email : str or None
        The author email declared in the package metadata. PEP 621 tools
        write an author given with both name and email only here, as
        "Name <address>", possibly several separated by commas.

    Returns
    -------
    str
        The author name, the names found in ``author_email`` joined with
        ", ", or "Unknown author" when neither holds a name.
    """
    if isinstance(author, str) and author.strip():
        return author
    if not isinstance(author_email, str):
        return _UNKNOWN_AUTHOR
    names = []
    for name, _ in getaddresses([author_email]):
        name = name.strip()
        if name and name not in names:
            names.append(name)
    return ", ".join(names) if names else _UNKNOWN_AUTHOR


def _is_license_name(text: str) -> bool:
    """Tell whether a license field holds a short license name.

    Parameters
    ----------
    text : str
        The stripped value of the ``license`` field.

    Returns
    -------
    bool
        False for an empty value, the "UNKNOWN" placeholder of old setuptools
        releases, and a whole license text (several lines or too long).
    """
    return (
        bool(text)
        and text.upper() != "UNKNOWN"
        and "\n" not in text
        and len(text) <= _MAX_LICENSE_NAME_LENGTH
    )


def _license_from_classifiers(classifiers) -> List[str]:
    """Read the license names of the "License ::" trove classifiers.

    Parameters
    ----------
    classifiers : list of str or None
        The ``classifiers`` field of the PyPI metadata.

    Returns
    -------
    List[str]
        The last segment of each license classifier, without duplicates and
        skipping the bare "License :: OSI Approved" classifier.
    """
    if not isinstance(classifiers, list):
        return []
    names = []
    for classifier in classifiers:
        if not isinstance(classifier, str):
            continue
        parts = [part.strip() for part in classifier.split("::")]
        if len(parts) < 2 or parts[0] != "License":
            continue
        if parts[1:] == ["OSI Approved"]:
            continue
        name = parts[-1]
        if name and name not in names:
            names.append(name)
    return names


def _license_name(info: dict) -> str:
    """Pick the license shown for a plugin from its PyPI metadata.

    Parameters
    ----------
    info : dict
        The ``info`` object of the PyPI JSON API for the project.

    Returns
    -------
    str
        The ``license_expression`` (PEP 639) when present, else the
        ``license`` field when it is a short name, else the names of the
        "License ::" classifiers joined with ", ", else "Unknown".
    """
    expression = info.get("license_expression")
    if isinstance(expression, str) and expression.strip():
        return expression.strip()
    license_field = info.get("license")
    if isinstance(license_field, str) and _is_license_name(license_field.strip()):
        return license_field.strip()
    names = _license_from_classifiers(info.get("classifiers"))
    return ", ".join(names) if names else _UNKNOWN_LICENSE


def get_plugin_by_name_from_pypi(plugin_name: str) -> dict:
    """
    Get a plugin json data from PyPI by its name.

    Parameters
    ----------
    plugin_name : str
        The name of the plugin to get from PyPI

    Returns
    -------
    dict
        A dictionary with the plugin data

    Raises
    ------
    ValueError
        When the plugin is not found or the response is invalid
    """
    response: requests.Response = requests.get(
        f"https://pypi.org/pypi/{plugin_name}/json",
        timeout=_REQUEST_TIMEOUT_SECONDS,
    )

    response_data = response.json()
    try:
        raw_plugin: json = response_data["info"]
    except KeyError as err:
        raise ValueError(
            f"No se pudo obtener la información del plugin '{plugin_name}'."
            f"Respuesta del servidor: {str(response_data)}."
        ) from err

    try:
        keywords: list = raw_plugin.pop("keywords", "").split(",")
        keywords = [keyword.strip() for keyword in keywords if keyword.strip()]
    except AttributeError:
        keywords = []

    # remove keywords that are not tags
    posible_tags = [tag.value for tag in PluginTag]
    keywords = [keyword for keyword in keywords if keyword in posible_tags]

    raw_plugin["tags"] = [{"name": keyword} for keyword in keywords]

    ownership = response_data.get("ownership") or {}
    raw_plugin["verified"] = _is_verified_author(
        raw_plugin.get("author"),
        raw_plugin.get("author_email"),
        [role.get("user") for role in ownership.get("roles") or []],
    )

    raw_plugin["author"] = _display_author(
        raw_plugin.get("author"), raw_plugin.get("author_email")
    )
    raw_plugin["license"] = _license_name(raw_plugin)

    raw_plugin["installed_version"] = raw_plugin["version"]
    raw_plugin["lastest_version"] = raw_plugin["version"]

    del raw_plugin["version"]

    return raw_plugin


def get_plugins_from_pypi() -> List[dict]:
    """
    Get all DashAI plugins from PyPI.

    Returns
    -------
    List[dict]
        A list with the information of all DashAI plugins, extracted from PyPI.
    """
    plugins = []
    plugins_names = [
        plugin_name.lower()
        for plugin_name in _get_all_plugins()
        if plugin_name.lower().startswith("dashai") and plugin_name.lower() != "dashai"
    ]

    for plugin_name in plugins_names:
        try:
            status = _get_pypi_project_status(plugin_name)
            if status == "archived":
                continue

            plugin_info = get_plugin_by_name_from_pypi(plugin_name)
            plugins.append(plugin_info)
        except (ValueError, requests.RequestException) as e:
            print(f"Error al obtener información del plugin {plugin_name}: {str(e)}")
            continue

    return plugins


def get_available_plugins() -> List[type]:
    """
    Get available DashAI plugins entrypoints

    The plugins directory is activated first, so plugins installed while the
    app is running are discovered without restarting it. A plugin that fails to
    import is skipped instead of taking the whole registry down with it.

    Returns
    ----------
    List[type]
        A list of plugins' classes
    """
    activate_plugins_directory()
    importlib.invalidate_caches()

    # Retrieve plugins groups (DashAI components)
    plugins = entry_points(group="dashai.plugins")

    # Look for installed plugins
    plugins_list = []
    for plugin in plugins:
        # Retrieve plugin class
        try:
            plugin_class = plugin.load()
        except Exception:
            logger.exception("Could not load the plugin entry point %s", plugin)
            continue
        if plugin_class in plugins_list:
            continue
        plugins_list.append(plugin_class)

    return plugins_list


def install_plugin(plugin_name: str) -> List[type]:
    """
    Install and register new plugins in component registry

    Parameters
    ----------
    plugin_name : str
        A string with the name of the plugin in pypi to install

    Returns
    ----------
    List[type]
        The plugin classes that became available after the installation.

    Raises
    ----------
    PluginInstallError
        If the plugin distribution could not be installed.
    """
    pre_installed_plugins: List[type] = get_available_plugins()
    install_requirement(plugin_name)
    installed_plugins = set(get_available_plugins()) - set(pre_installed_plugins)
    return installed_plugins


def _plugin_distributions() -> Dict[type, str]:
    """Name the distribution that brings each plugin component.

    Returns
    ----------
    Dict[type, str]
        Each component class an installed entry point loads, with the name of
        its distribution. A component whose entry point has no distribution,
        or does not load, is left out.
    """
    distributions: Dict[type, str] = {}
    try:
        plugins = entry_points(group="dashai.plugins")
    except Exception:
        logger.exception("Could not list the plugin entry points")
        return distributions
    for plugin in plugins:
        dist = getattr(plugin, "dist", None)
        if dist is None:
            continue
        try:
            distributions.setdefault(plugin.load(), dist.name)
        except Exception:
            continue
    return distributions


def plugin_refusals(components: Iterable[type]) -> Dict[type, str]:
    """Say which plugin components the registry must refuse, plugin by plugin.

    A plugin is registered whole or not at all: when the registry would refuse
    one of its components, for a column field its family does not admit, every
    component of the same plugin is refused with it. The components are put
    in plugins by the distribution of their entry point, or, without one, by
    their top-level package.

    Parameters
    ----------
    components : Iterable[type]
        Plugin component classes.

    Returns
    ----------
    Dict[type, str]
        Each component to refuse, with the reason. Empty when every plugin may
        be registered.
    """
    from DashAI.back.dependencies.registry.component_registry import (
        ComponentRegistry,
    )

    distributions = _plugin_distributions()
    plugins: Dict[str, List[type]] = {}
    for component in components:
        plugin = distributions.get(component) or component.__module__.split(".")[0]
        plugins.setdefault(plugin, []).append(component)

    refusals: Dict[type, str] = {}
    for plugin, members in plugins.items():
        reasons = {
            member: reason
            for member in members
            if (reason := ComponentRegistry.column_field_refusal(member))
        }
        if not reasons:
            continue
        for member in members:
            refusals[member] = reasons.get(member) or (
                f"{member.__name__} is not registered either: it belongs to the "
                f"plugin {plugin}, and a plugin is registered whole or not at all."
            )
    return refusals


def register_plugin_components(
    plugins: List[type], component_registry: "ComponentRegistry"
) -> List[Tuple[type, str]]:
    """
    Register the plugins in the component registry

    A plugin is registered whole or not at all. When a component declares a
    column field its family does not admit, no component of its plugin is
    registered: each one is returned with the reason, which is logged as an
    error. The other plugins are registered.

    Parameters
    ----------
    plugins : List[type]
        A list of plugins' classes wanted to be registered in the component
        registry
    component_registry : ComponentRegistry
        The current app component registry

    Returns
    ----------
    List[Tuple[type, str]]
        The components refused, each with the reason.
    """
    refusals = plugin_refusals(plugins)
    refused: List[Tuple[type, str]] = []
    for plugin in plugins:
        reason = refusals.get(plugin)
        if reason is None:
            component_registry.register_component(plugin)
            continue
        logger.error("Plugin component not registered: %s", reason)
        refused.append((plugin, reason))
    return refused


def uninstall_plugin(
    plugin_name: str,
) -> List[type]:
    """
    Uninstall an existing plugin and delete it from component registry

    Parameters
    ----------
    plugin_name : str
        A string with the name of the plugin in pypi to uninstall

    Returns
    ----------
    List[type]
        The plugin classes that stopped being available after the removal.
    """
    available_plugins: List[type] = get_available_plugins()
    uninstall_requirement(plugin_name)
    uninstalled_components: List[type] = set(available_plugins) - set(
        get_available_plugins()
    )
    forget_plugin_modules(uninstalled_components)
    return uninstalled_components


def forget_plugin_modules(components: Iterable[type]) -> None:
    """Drop the modules of uninstalled plugin components from ``sys.modules``.

    Python caches imported modules, so without this a plugin that is
    reinstalled or upgraded while DashAI runs keeps its old code, and entry
    points that name classes added by the new version fail to load until
    DashAI is restarted. Only modules loaded from the plugins directory are
    dropped, never DashAI's own modules or other packages.

    Parameters
    ----------
    components : Iterable[type]
        The plugin classes that were uninstalled.
    """
    top_levels = {component.__module__.split(".")[0] for component in components}
    if not top_levels:
        return
    plugins_directory = get_plugins_directory()
    for module_name in list(sys.modules):
        if module_name.split(".")[0] not in top_levels:
            continue
        module_file = getattr(sys.modules[module_name], "__file__", None)
        if module_file and pathlib.Path(module_file).absolute().is_relative_to(
            plugins_directory
        ):
            del sys.modules[module_name]


def unregister_plugin_components(
    plugins: List[type],
    component_registry: "ComponentRegistry",
) -> List[type]:
    """
    Remove from component registry uninstalled plugins

    Parameters
    ----------
    plugins : List[type]
        A list of plugins' classes wanted to be removed from the component registry

    component_registry : ComponentRegistry
        The current app component registry

    Returns
    ----------
    List[type]
        A list of plugins' classes wanted to be removed from the component registry
    """
    for plugin in plugins:
        # A component refused when it was registered is not in the registry.
        if plugin.__name__ not in component_registry:
            continue
        component_registry.unregister_component(plugin)
    return list(plugins)
