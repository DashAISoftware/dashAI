import logging
from typing import TYPE_CHECKING, List, Optional, Tuple

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.exceptions import HTTPException
from kink import di, inject
from sqlalchemy import exc, select

from DashAI.back.api.api_v1.schemas.plugin_params import (
    PluginParams,
    PluginUpdateParams,
)
from DashAI.back.core.enums.status import PluginStatus
from DashAI.back.dependencies.database.models import Plugin, Tag
from DashAI.back.job.sync_components_job import SyncComponentsJob

if TYPE_CHECKING:
    from sqlalchemy.orm import sessionmaker

    from DashAI.back.dependencies.job_queues import BaseJobQueue
    from DashAI.back.dependencies.registry import ComponentRegistry


logger = logging.getLogger(__name__)

router = APIRouter()


def _withdraw_plugin(
    plugin_name: str,
    installed_components: List[type],
    component_registry: "ComponentRegistry",
) -> None:
    """Take back a plugin whose components the registry refused.

    Any of its components in the registry is unregistered and the plugin is
    uninstalled, so the plugin is either whole or absent.

    Parameters
    ----------
    plugin_name : str
        The plugin's name in PyPI.
    installed_components : List[type]
        Every component the installation brought.
    component_registry : ComponentRegistry
        The current app component registry.
    """
    from DashAI.back.plugins.utils import (
        uninstall_plugin,
        unregister_plugin_components,
    )

    unregister_plugin_components(list(installed_components), component_registry)
    uninstall_plugin(plugin_name)


def _plugin_refused(plugin_name: str, refused: List[Tuple[type, str]]) -> HTTPException:
    """Build the 400 that answers the installation of a refused plugin.

    Parameters
    ----------
    plugin_name : str
        The plugin's name in PyPI.
    refused : List[Tuple[type, str]]
        The components the registry refused, each with the reason.

    Returns
    -------
    HTTPException
        A 400 with each distinct reason once.
    """
    reasons = " ".join(dict.fromkeys(reason for _, reason in refused))
    return HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"The plugin {plugin_name} was not installed: {reasons}",
    )


@router.get("/")
@inject
async def get_plugins(
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    tags: Optional[List[str]] = Query(None),
    plugin_status: Optional[str] = Query(None),
):
    """Retrieve a list of the stored plugins in the database.

    Parameters
    ----------
    tags: Optional[List[str]]
        List of tags used to retrieve only plugins with the desired tags.
    plugin_status: Optional[str]
        An string used to retrieve only plugins with the desired status.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.

    Returns
    -------
    List[dict]
        A list of dictionaries representing the found plugins.
        Each dictionary contains information about the plugin, including its name,
        author, tags, description and creation date.
        If no plugins are found, an empty list will be returned.
    """
    with session_factory() as db:
        query = select(Plugin)
        if plugin_status:
            query = query.where(Plugin.status == plugin_status)
        if tags:
            query = query.join(Tag).where(Tag.name.in_(tags))
        try:
            plugins = db.scalars(query).unique().all()

        except exc.SQLAlchemyError as e:
            logger.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e

    return plugins


@router.get("/{plugin_id}")
@inject
async def get_plugin(
    plugin_id: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Retrieve the plugin associated with the provided ID.

    Parameters
    ----------
    plugin_id : int
        ID of the plugin to retrieve.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.

    Returns
    -------
    Dict
        A Dict containing the requested plugin details.
    """
    with session_factory() as db:
        try:
            plugin = db.get(Plugin, plugin_id)
            if not plugin:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Plugin not found",
                )

        except exc.SQLAlchemyError as e:
            logger.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e

    return plugin


@router.post("/", status_code=status.HTTP_201_CREATED)
async def upload_plugin(params: List[PluginParams]):
    """Create a new batch of plugins in the DB.

    Parameters
    ----------
    params : List[PluginParams]
        The new plugins parameters.

    Returns
    -------
    List[Plugin]
        A list with the created plugins.
    """
    from DashAI.back.dependencies.database.utils import add_plugin_to_db

    try:
        plugins = [add_plugin_to_db(param) for param in params]
        return plugins
    except exc.SQLAlchemyError as e:
        logger.exception(e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal database error",
        ) from e


@router.post("/index", status_code=status.HTTP_201_CREATED)
async def refresh_plugins_record():
    """Request all DashAI plugins from index (for now PyPI) and add it to the DB.

    Parameters
    ----------

    Returns
    ----------
    List[Plugin]
        A list with the created plugins.
    """
    from DashAI.back.dependencies.database.utils import add_plugin_to_db
    from DashAI.back.plugins.utils import get_plugins_from_pypi

    plugins_params = [
        PluginParams.model_validate(raw_plugin)
        for raw_plugin in get_plugins_from_pypi()
    ]
    try:
        plugins = [add_plugin_to_db(param) for param in plugins_params]
        return plugins
    except exc.SQLAlchemyError as e:
        logger.exception(e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal database error",
        ) from e


@router.delete("/{plugin_id}")
@inject
async def delete_plugin(
    plugin_id: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Delete the plugin associated with the provided ID from the database.

    Parameters
    ----------
    plugin_id : int
        ID of the plugin to be deleted.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.

    Returns
    -------
    Response with code 204 NO_CONTENT

    Raises
    ------
    HTTPException
        If the plugin with id plugin_id is not registered in the DB.
    """

    with session_factory() as db:
        try:
            plugin = db.get(Plugin, plugin_id)
            if not plugin:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Plugin not found",
                )
            db.delete(plugin)
            db.commit()
            return Response(status_code=status.HTTP_204_NO_CONTENT)
        except exc.SQLAlchemyError as e:
            logger.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e


@router.patch("/{plugin_id}")
@inject
async def update_plugin(
    plugin_id: int,
    params: PluginUpdateParams,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    component_registry: "ComponentRegistry" = Depends(lambda: di["component_registry"]),
    job_queue: "BaseJobQueue" = Depends(lambda: di["job_queue"]),
):
    """Updates the status of a plugin with the provided ID.

    Parameters
    ----------
    plugin_id : int
        ID of the plugin to update.
    params : PluginUpdateParams
        The params to change in the plugin.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.
    component_registry : ComponentRegistry
        The current app component registry provided by dependency injection.

    Returns
    -------
    Plugin
        The updated plugin.
    """
    from DashAI.back.credentials.sync import sync_credentials_status
    from DashAI.back.plugins.utils import (
        PluginInstallError,
        install_plugin,
        register_plugin_components,
        uninstall_plugin,
        unregister_plugin_components,
    )

    with session_factory() as db:
        try:
            plugin = db.get(Plugin, plugin_id)
            plugin_name = plugin.name
            if not plugin:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Plugin not found",
                )
            if params.new_status == PluginStatus.INSTALLED:
                installed_components = install_plugin(plugin_name)
                # If some component contained in the installed components
                # is in the component registry the installation should be aborted
                class_names_installed_components = [
                    component.__name__ for component in installed_components
                ]
                if any(
                    component in component_registry
                    for component in class_names_installed_components
                ):
                    uninstalled_components = uninstall_plugin(plugin_name)
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail="A component of the plugin is already in the register",
                    )
                # else the new components should be registered
                else:
                    refused = register_plugin_components(
                        installed_components, component_registry
                    )
                    if refused:
                        _withdraw_plugin(
                            plugin_name, installed_components, component_registry
                        )
                        raise _plugin_refused(plugin_name, refused)
                    sync_credentials_status()
                    job_queue.put(SyncComponentsJob())
            elif (
                plugin.status == PluginStatus.INSTALLED
                and params.new_status == PluginStatus.REGISTERED
            ):
                uninstalled_components = uninstall_plugin(plugin_name)
                unregister_plugin_components(uninstalled_components, component_registry)
                job_queue.put(SyncComponentsJob())

            setattr(plugin, "status", params.new_status)
            db.commit()
            db.refresh(plugin)
            return plugin
        except PluginInstallError as e:
            logger.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Could not install the plugin: {e}",
            ) from e
        except exc.SQLAlchemyError as e:
            logger.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e


@router.patch("/{plugin_id}/upgrade")
@inject
async def upgrade_plugin(
    plugin_id: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    component_registry: "ComponentRegistry" = Depends(lambda: di["component_registry"]),
    job_queue: "BaseJobQueue" = Depends(lambda: di["job_queue"]),
):
    """
    Upgrade the plugin version prvided in pyPI.

    Parameters
    ----------
    plugin_id : int
        ID of the plugin to update.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.
    component_registry : ComponentRegistry
        The current app component registry provided by dependency injection.

    Returns
    -------
    Plugin
        The updated plugin.
    """
    from DashAI.back.dependencies.database.utils import upgrade_plugin_info_in_db
    from DashAI.back.plugins.utils import (
        PluginInstallError,
        get_plugin_by_name_from_pypi,
        install_plugin,
        register_plugin_components,
        uninstall_plugin,
        unregister_plugin_components,
    )

    with session_factory() as db:
        try:
            plugin = db.get(Plugin, plugin_id)
            plugin_name = plugin.name
            if not plugin:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Plugin not found",
                )
            if plugin.status == PluginStatus.INSTALLED:
                uninstalled_components = uninstall_plugin(plugin_name)
                unregister_plugin_components(uninstalled_components, component_registry)
                job_queue.put(SyncComponentsJob())

            plugin_info = get_plugin_by_name_from_pypi(plugin_name)
            new_plugin_params = PluginParams.model_validate(plugin_info)

            installed_components = install_plugin(plugin_name)
            refused = register_plugin_components(
                installed_components, component_registry
            )
            if refused:
                # The old version is gone already: the plugin ends uninstalled.
                # Withdrawn before the sync is queued, so the sync never finds
                # the refused version installed.
                _withdraw_plugin(plugin_name, installed_components, component_registry)
                plugin.status = PluginStatus.REGISTERED
                db.commit()
                job_queue.put(SyncComponentsJob())
                raise _plugin_refused(plugin_name, refused)
            job_queue.put(SyncComponentsJob())
            plugin = upgrade_plugin_info_in_db(new_plugin_params)

            if plugin is None:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Error upgrading plugin",
                )

            return plugin
        except PluginInstallError as e:
            logger.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Could not upgrade the plugin: {e}",
            ) from e
        except exc.SQLAlchemyError as e:
            logger.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e
