import json
import logging
from typing import TYPE_CHECKING, Literal, Union

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.exceptions import HTTPException
from kink import di, inject
from sqlalchemy import exc, select
from sqlalchemy.orm.attributes import flag_modified

from DashAI.back.api.api_v1.schemas.runs_params import RunParams, UpdateRunParams
from DashAI.back.api.utils import (
    offered_components,
    remove_path,
    remove_run_files,
    run_file_paths,
)
from DashAI.back.core.artifacts import PlotOverrideBody
from DashAI.back.core.enums.metrics import LevelEnum, SplitEnum
from DashAI.back.core.schema_fields.typed_values import typed_parameters
from DashAI.back.credentials.requirements import (
    credential_labels,
    missing_credentials,
)
from DashAI.back.dependencies.database.models import (
    GlobalExplainer,
    LocalExplainer,
    Metric,
    ModelSession,
    Prediction,
    Report,
    Run,
    RunPlot,
    RunStatus,
)
from DashAI.back.dependencies.downloads.nested import missing_downloads
from DashAI.back.metrics.base_metric import cannot_be_optimized
from DashAI.back.models.parameter_validation import (
    complete_parameters,
    run_parameter_errors,
)

if TYPE_CHECKING:
    from sqlalchemy.orm import sessionmaker


log = logging.getLogger(__name__)

router = APIRouter()


def get_metrics_for_run(db, run_id: int, level_enum=LevelEnum.LAST):
    """Retrieve metrics associated with a specific run.

    Parameters
    ----------
    db : Session
        SQLAlchemy session to interact with the database.
    run_id : int
        ID of the run for which to retrieve metrics.

    Returns
    -------
    dict
        The train, validation and test metrics of the run, each paired with the
        standard deviation that fold aggregation produces for cross-validation
        runs, and with ``{split}_metrics_unavailable``: the metrics that have
        no value on that partition, mapped to the reason. A partition the run
        did not score comes back as ``None``.
    """
    metrics = (
        db.query(Metric)
        .filter(Metric.run_id == run_id, Metric.level == level_enum)
        .all()
    )

    # One value entry, one standard deviation entry and one entry for the
    # metrics with no value per split, derived from SplitEnum so a split cannot
    # be silently left out of the response.
    response = {}
    for split in SplitEnum:
        response[f"{split.value}_metrics"] = None
        response[f"{split.value}_metrics_std"] = None
        response[f"{split.value}_metrics_unavailable"] = None

    # Group metrics by split
    for metric in metrics:
        # A metric with no value on this data keeps the values mapping
        # numbers-only, which is what every reader of it formats; why it has
        # no value travels beside it.
        if metric.value is None:
            unavailable_key = f"{metric.split.name.lower()}_metrics_unavailable"
            if response[unavailable_key] is None:
                response[unavailable_key] = {}
            response[unavailable_key][metric.name] = metric.unavailable_reason
            continue

        # Determine the key in the response dictionary
        split_key = f"{metric.split.name.lower()}_metrics"

        if response[split_key] is None:
            response[split_key] = {}

        # In the new schema, we store 'value'.
        # For 'LAST' level, we just want the latest name: value pair.
        response[split_key][metric.name] = metric.value

        # Add std metrics calculating the std of fold metrics if they exist
        if metric.std_value is not None:
            std_key = f"{metric.split.name.lower()}_metrics_std"
            if response[std_key] is None:
                response[std_key] = {}
            response[std_key][metric.name] = metric.std_value

    return response


def attach_metrics_to_run(db, run) -> None:
    """Attach the metrics of a run to it as plain attributes for serialization.

    Parameters
    ----------
    db : Session
        SQLAlchemy session to interact with the database.
    run : Run
        The run to annotate. The attributes are not persisted; they exist so the
        endpoint response carries the metrics alongside the run.
    """
    for key, value in get_metrics_for_run(db, run.id).items():
        setattr(run, key, value)


def attach_prediction_to_run(db, run, component_registry) -> None:
    """Attach whether the run can predict, and why not, for serialization.

    The front reads ``run.prediction`` (``available``, ``reason``, ``detail``,
    ``column``) to show the prediction tab, disable it with the reason, and
    know which column the predictions are written to. Decided by
    ``prediction_availability``, the same answer the prediction endpoints
    refuse with.

    Parameters
    ----------
    db : Session
        SQLAlchemy session to read the run's session from.
    run : Run
        The run to annotate. The attribute is not persisted.
    component_registry : ComponentRegistry
        Registry to resolve the task, the model and the strategy.
    """
    from DashAI.back.job.prediction_availability import prediction_availability

    # Read with ``get``, not through ``run.model_session``: loading the
    # relationship would put the whole session into the serialized run.
    model_session = db.get(ModelSession, run.model_session_id)
    if model_session is None:
        return
    try:
        availability = prediction_availability(run, model_session, component_registry)
    except Exception:
        # A task that cannot read its session's columns (a plugin's, say) must
        # not take the whole list of runs down with it. The run is served
        # without the field, which the front reads as able to predict; the
        # prediction endpoints report the failure if it is asked to.
        log.exception("Could not decide whether run %s can predict", run.id)
        return
    run.prediction = availability.to_dict()


@router.get("/")
@inject
async def get_runs(
    model_session_id: Union[int, None] = None,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    component_registry=Depends(lambda: di["component_registry"]),
):
    """Retrieve a list of the stored model session runs in the database.

    The runs can be filtered by model_session_id if the parameter is passed.

    Parameters
    ----------
    model_session_id: Union[int, None], optional
        If specified, the function will return all the runs associated with
        the model session, by default None.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.

    Returns
    -------
    List[dict]
        A list with all selected runs.

    Raises
    ------
    HTTPException
        If the model session is not registered in the DB.
    """
    with session_factory() as db:
        try:
            if model_session_id is not None:
                model_session = db.get(ModelSession, model_session_id)
                if not model_session:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="Model session not found",
                    )
                runs = db.scalars(
                    select(Run).where(Run.model_session_id == model_session_id)
                ).all()
            else:
                runs = db.query(Run).all()

            # Add metrics, and whether it can predict, to each run
            for run in runs:
                attach_metrics_to_run(db, run)
                attach_prediction_to_run(db, run, component_registry)

        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e
        return runs


@router.get("/{run_id}")
@inject
async def get_run_by_id(
    run_id: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    component_registry=Depends(lambda: di["component_registry"]),
):
    """Retrieve the run associated with the provided ID.

    Parameters
    ----------
    run_id : int
        ID of the dataset to retrieve.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.

    Returns
    -------
    dict
        All the information of the selected run.

    Raises
    ------
    HTTPException
        If the run is not registered in the DB.
    """
    with session_factory() as db:
        try:
            run = db.get(Run, run_id)
            if not run:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Run not found",
                )
            # Add metrics, and whether it can predict, to the run
            attach_metrics_to_run(db, run)
            attach_prediction_to_run(db, run, component_registry)

        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e
        return run


@router.get("/{run_id}/export")
@inject
async def export_run_model(
    run_id: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    component_registry=Depends(lambda: di["component_registry"]),
):
    """Download a finished run as a ``.dashai-model`` package.

    The package holds the trained model, the session's fitted preprocessor and
    the training column types, so it predicts outside the app with
    ``DashAI.load_model``.

    Raises
    ------
    HTTPException
        404 if the run does not exist, 409 if it has no usable trained model,
        500 on any other failure.
    """
    import shutil
    import tempfile
    from pathlib import Path

    from fastapi.concurrency import run_in_threadpool
    from fastapi.responses import FileResponse
    from starlette.background import BackgroundTask

    from DashAI.back.model_package.export import (
        RunNotExportableError,
        RunNotFoundError,
        build_package,
        package_filename,
    )

    workdir = Path(tempfile.mkdtemp(prefix="dashai-export-"))
    destination = workdir / "package.dashai-model"
    try:
        manifest = await run_in_threadpool(
            build_package, run_id, destination, session_factory, component_registry
        )
    except RunNotFoundError as e:
        shutil.rmtree(workdir, ignore_errors=True)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Run not found"
        ) from e
    except RunNotExportableError as e:
        shutil.rmtree(workdir, ignore_errors=True)
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e)) from e
    except Exception as e:
        shutil.rmtree(workdir, ignore_errors=True)
        log.exception(e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error exporting the model",
        ) from e

    return FileResponse(
        destination,
        media_type="application/zip",
        filename=package_filename(manifest["info"]["run_name"]),
        background=BackgroundTask(shutil.rmtree, workdir, ignore_errors=True),
    )


def _load_forecasts(run_id: int, session_factory: "sessionmaker") -> dict:
    """Read the forecasts file of a finished run.

    Parameters
    ----------
    run_id : int
        The run whose forecasts to read.
    session_factory : sessionmaker
        The database session factory.

    Returns
    -------
    dict
        The file ``SaveForecastsUnit`` wrote beside the run's model.

    Raises
    ------
    HTTPException
        404 if the run does not exist, has not finished, or has no forecasts:
        a run of a task that is not backtested, or one whose file is gone.
    """
    with session_factory() as db:
        try:
            run = db.get(Run, run_id)
            if not run:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Run not found"
                )
            if run.status != RunStatus.FINISHED:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="The run has not finished, so it has no forecasts yet.",
                )
        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e

    return _read_forecasts_file(run_id)


def _read_forecasts_file(run_id: int) -> dict:
    """Read the forecasts file of a run, without asking about the run.

    Raises
    ------
    HTTPException
        404 if the run has no forecasts file.
    """
    from DashAI.back.units.forecast_scope import forecasts_file

    path = forecasts_file(di["config"]["RUNS_PATH"], str(run_id))
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The run has no forecasts.",
        ) from e


@router.get("/{run_id}/forecasts")
@inject
async def get_run_forecasts(
    run_id: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Return the forecasts a backtest made from every origin.

    The file ``SaveForecastsUnit`` wrote beside the run's model, as it is: the
    frequency, the horizon, the interval levels, and per origin its partition,
    its dates, what actually happened, the forecast and its bounds.

    Raises
    ------
    HTTPException
        404 if the run does not exist, has not finished, or has no forecasts:
        a run of a task that is not backtested, or one whose file is gone.
    """
    return _load_forecasts(run_id, session_factory)


RunPlotView = Literal["hyperparameter", "forecasts"]


def _plotly_leaf_indexes(items: list) -> set:
    """The ``index`` of every plotly leaf, top level or inside a group."""
    leaves = []
    for item in items:
        if item.get("type") == "grouped":
            leaves += [a for g in item.get("groups", []) for a in g["artifacts"]]
        else:
            leaves.append(item)
    return {leaf["index"] for leaf in leaves if leaf.get("type") == "plotly"}


def _finished_run_plot(db, run_id: int, view: str):
    """The plot row of one view of a finished run, or ``None``.

    Raises
    ------
    HTTPException
        404 if the run does not exist or has not finished.
    """
    run = db.get(Run, run_id)
    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Run not found"
        )
    if run.status != RunStatus.FINISHED:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The run has not finished, so it has no plots yet.",
        )
    return db.query(RunPlot).filter_by(run_id=run_id, view=view).one_or_none()


def _no_plots(view: str) -> HTTPException:
    """The 404 of a run without plots of a view."""
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"The run has no {view} plots.",
    )


def _backfill_forecasts_plot(db, run_id: int):
    """Draw and save the Forecasts view of a run trained before it was saved.

    Two first reads may race: the unique ``(run_id, view)`` constraint lets
    one insert, and the other reads that row.

    Raises
    ------
    HTTPException
        404 if the run has no forecasts file to draw from.
    """
    from sqlalchemy.exc import IntegrityError

    from DashAI.back.core.run_plots import run_plot_file, write_run_plot_file
    from DashAI.back.evaluation.forecasts_plot import forecasts_artifacts

    forecasts = _read_forecasts_file(run_id)
    path = run_plot_file(di["config"]["RUNS_PATH"], "forecasts", str(run_id))
    write_run_plot_file(path, forecasts_artifacts(forecasts))
    row = RunPlot(run_id=run_id, view="forecasts", artifacts_path=str(path))
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        row = db.query(RunPlot).filter_by(run_id=run_id, view="forecasts").one()
    return row


@router.get("/{run_id}/plots/{view}")
@inject
async def get_run_plots(
    run_id: int,
    view: RunPlotView,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Return the saved plots of one view of a run, with the user's edits.

    Parameters
    ----------
    run_id : int
        The run whose plots to return.
    view : {"hyperparameter", "forecasts"}
        Which of the run's plot views.
    session_factory : sessionmaker
        The database session factory.

    Returns
    -------
    list of dict
        The normalized artifacts, every leaf with its ``index`` and the
        edited ones marked ``overridden``.

    Raises
    ------
    HTTPException
        404 if the run does not exist, has not finished, or has no such
        plots. A forecasting run trained before its Forecasts view was saved
        gets it drawn and saved here from its forecasts file.
    """
    from DashAI.back.core.artifacts import apply_plot_overrides
    from DashAI.back.core.run_plots import UnsafePlotFileError, read_run_plot_file

    with session_factory() as db:
        row = _finished_run_plot(db, run_id, view)
        if row is None and view == "forecasts":
            row = _backfill_forecasts_plot(db, run_id)
        if row is None:
            raise _no_plots(view)
        try:
            items = read_run_plot_file(row.artifacts_path)
        except (OSError, UnsafePlotFileError) as e:
            raise _no_plots(view) from e
        return apply_plot_overrides(items, row.plot_overrides)


@router.put("/{run_id}/plots/{view}/override")
@inject
async def save_run_plot_override(
    run_id: int,
    view: RunPlotView,
    body: PlotOverrideBody,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Save an edited figure for one plot of a run's view.

    Parameters
    ----------
    run_id : int
        The run whose plot is edited.
    view : {"hyperparameter", "forecasts"}
        Which of the run's plot views.
    body : PlotOverrideBody
        The plot's ``index`` and the edited figure.
    session_factory : sessionmaker
        The database session factory.

    Returns
    -------
    dict
        ``{"status": "ok"}``.

    Raises
    ------
    HTTPException
        404 if the run or its plots are missing; 422 if ``index`` is not a
        plot of that view.
    """
    from DashAI.back.core.run_plots import UnsafePlotFileError, read_run_plot_file

    with session_factory() as db:
        row = _finished_run_plot(db, run_id, view)
        if row is None:
            raise _no_plots(view)
        try:
            items = read_run_plot_file(row.artifacts_path)
        except (OSError, UnsafePlotFileError) as e:
            raise _no_plots(view) from e
        if body.index not in _plotly_leaf_indexes(items):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"The {view} plots have no plot {body.index}.",
            )
        figure = body.figure
        overrides = dict(row.plot_overrides or {})
        overrides[str(body.index)] = (
            figure if isinstance(figure, str) else json.dumps(figure)
        )
        row.plot_overrides = overrides
        db.commit()
    return {"status": "ok"}


@router.delete("/{run_id}/plots/{view}/override/{index}")
@inject
async def delete_run_plot_override(
    run_id: int,
    view: RunPlotView,
    index: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Drop the edit of one plot, back to the figure the training saved.

    Parameters
    ----------
    run_id : int
        The run whose plot edit is dropped.
    view : {"hyperparameter", "forecasts"}
        Which of the run's plot views.
    index : int
        The plot whose edit is dropped.
    session_factory : sessionmaker
        The database session factory.

    Returns
    -------
    dict
        ``{"status": "ok"}``.

    Raises
    ------
    HTTPException
        404 if the run or its plots are missing.
    """
    with session_factory() as db:
        row = _finished_run_plot(db, run_id, view)
        if row is None:
            raise _no_plots(view)
        overrides = dict(row.plot_overrides or {})
        overrides.pop(str(index), None)
        row.plot_overrides = overrides or None
        db.commit()
    return {"status": "ok"}


@router.post("/", status_code=status.HTTP_201_CREATED)
@inject
async def upload_run(
    params: RunParams,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    component_registry=Depends(lambda: di["component_registry"]),
):
    """Create a new run.

    Parameters
    ----------
    params : RunParams
        The parameters of the new run, which includes the model session, model name, run
        name and description, among others.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.
    component_registry : ComponentRegistry
        The application component registry, used to check whether the requested
        model has been downloaded.

    Returns
    -------
    dict
        A dictionary with the new run on the database

    Raises
    ------
    HTTPException
        If the model session with id model_session_id is not registered in the DB.
    HTTPException
        If the model requires a download but has not been downloaded yet (HTTP 409).
    HTTPException
        If a credential the model requires is not stored (HTTP 409).
    HTTPException
        If the session's task does not offer the model (HTTP 422).
    HTTPException
        If a parameter is not valid for the model's schema, or an optimizer
        parameter for the optimizer's (HTTP 422).

    Notes
    -----
    The run is stored with ``parameters`` and ``optimizer_parameters``
    completed: a parameter left out takes the default the model's (or the
    optimizer's) schema declares, so the run names every value it trains
    with. The values are stored with the type the schema declares: a browser
    sends the decimal 1.0 as 1.
    """
    with session_factory() as db:
        try:
            model_session = db.get(ModelSession, params.model_session_id)
            if not model_session:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Model session not found",
                )
            if model_session.preprocessing_status == "pending":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This session's preprocessing has not finished yet.",
                )
            if model_session.preprocessing_status == "failed":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        "This session's preprocessing failed: "
                        f"{model_session.preprocessing_error}"
                    ),
                )
            if model_session.preprocessing_status == "cancelled":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This session's preprocessing was cancelled.",
                )
            # REQUIRES_DOWNLOAD is the static contract; the download state is
            # reconciled against the filesystem so a model downloaded after
            # startup (in the worker process) is recognised without a restart.
            if params.model_name not in component_registry:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Unknown model '{params.model_name}'",
                )
            entry = component_registry[params.model_name]
            parameters = complete_parameters(
                params.model_name, params.parameters, component_registry
            )
            if getattr(
                entry["class"], "REQUIRES_DOWNLOAD", False
            ) and not component_registry.refresh_download_status(params.model_name):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"Model {params.model_name} must be downloaded before use."
                    ),
                )
            missing = missing_credentials(entry["class"])
            if missing:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"Model {params.model_name} requires authenticating "
                        f"{credential_labels(missing)} before use."
                    ),
                )
            # A parameter may select another component (e.g. a classifier) that
            # itself needs downloading; block until every nested one is present.
            nested_missing = missing_downloads(parameters, component_registry)
            if nested_missing:
                names = ", ".join(m["name"] for m in nested_missing)
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"These components must be downloaded before use: {names}."
                    ),
                )
            # After the download checks, which keep their 409 for a model that
            # is both missing and of the wrong family. The wizard lists only
            # the models the task offers; this refuses the rest, a component
            # of another type included, instead of failing inside the fit.
            task_name = model_session.task_name
            if task_name not in component_registry:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Task {task_name} does not exist in the registry.",
                )
            if params.model_name not in offered_components(
                component_registry, task_name, "Model"
            ):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=(
                        f"Model {params.model_name!r} is not available for task "
                        f"{task_name}."
                    ),
                )
            _check_parameters(component_registry, params.model_name, parameters)
            parameters = typed_parameters(
                entry["class"], parameters, component_registry
            )
            optimizer_parameters = _checked_optimizer_parameters(
                component_registry, params.optimizer_name, params.optimizer_parameters
            )
            _check_goal_metric(
                component_registry,
                task_name,
                params.goal_metric,
                params.optimizer_name,
            )
            _check_exogenous_requirement(
                component_registry[params.model_name]["class"],
                model_session,
                component_registry[task_name]["class"](),
                parameters,
            )
            run = Run(
                model_session_id=params.model_session_id,
                model_name=params.model_name,
                parameters=parameters,
                optimizer_name=params.optimizer_name,
                optimizer_parameters=optimizer_parameters,
                goal_metric=params.goal_metric,
                name=params.name,
                description=params.description,
                nested=params.nested,
            )
            db.add(run)
            db.commit()
            db.refresh(run)
            return run
        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e


def _check_exogenous_requirement(model_class, model_session, task, parameters) -> None:
    """Refuse a model that cannot run without exogenous variables in a run that
    will not read them, before it trains (RECONCILING_FORECASTING §2.14,
    detail 2).

    Whether the run reads them is ``exogenous_usage``'s answer, the one the
    session shows before training, the units act on and the run records.

    Raises
    ------
    HTTPException
        422 naming the model and why the run would not read them.
    """
    from DashAI.back.models.forecasting.single_series_forecasting_model import (
        EXOGENOUS_REQUIRED,
        exogenous_usage,
    )
    from DashAI.back.tasks.session_roles import session_exogenous_refs

    if getattr(model_class, "EXOGENOUS", None) != EXOGENOUS_REQUIRED:
        return
    used, reason = exogenous_usage(
        model_class, parameters, bool(session_exogenous_refs(model_session, task))
    )
    if used:
        return
    why = (
        "and this session has none. Choose another model, or create a session "
        "that gives the exogenous role its columns."
        if reason["key"] == "sessionHasNoExogenous"
        else "and use_exogenous is off. Turn it on, or choose another model."
    )
    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail=f"Model {model_class.__name__!r} requires exogenous variables, {why}",
    )


def _optimizer_class(component_registry, optimizer_name) -> type:
    """The class of a registered optimizer.

    Raises
    ------
    HTTPException
        422 for a name that is not registered, or that is another component's.
    """
    if (
        optimizer_name not in component_registry
        or component_registry[optimizer_name]["type"] != "Optimizer"
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unknown optimizer {optimizer_name!r}.",
        )
    return component_registry[optimizer_name]["class"]


def _checked_optimizer_parameters(
    component_registry, optimizer_name, parameters
) -> dict:
    """An optimizer's parameters completed, checked and typed by its schema.

    What they leave out takes the optimizer's default. A run without a search
    (no optimizer name) keeps them as given.

    Raises
    ------
    HTTPException
        422 for an optimizer that is not registered, and for a parameter it
        does not have or does not accept.
    """
    if not optimizer_name:
        return parameters
    optimizer_class = _optimizer_class(component_registry, optimizer_name)
    parameters = complete_parameters(
        optimizer_name, parameters or {}, component_registry
    )
    errors = [
        f"{name}: {optimizer_name} has no such parameter"
        for name in parameters
        if name not in optimizer_class.SCHEMA.model_fields
    ]
    errors += run_parameter_errors(optimizer_name, parameters, component_registry)
    if errors:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"Invalid parameters for optimizer {optimizer_name!r}: "
                f"{'; '.join(errors)}"
            ),
        )
    return typed_parameters(optimizer_class, parameters, component_registry)


def _patched_optimizer_parameters(component_registry, run, params) -> dict:
    """The optimizer parameters a patch leaves the run with.

    Parameters sent replace the stored ones whole. When only the optimizer is
    sent, the stored ones are kept if it is the run's own, and dropped if it
    is another: they belong to the optimizer that is replaced. For the same
    reason a stored parameter that the new optimizer does not have is dropped
    instead of refused when the client sends it back. One that both have is
    the client's to choose: a value the new optimizer does not accept is a
    422, also when it is the one stored for the old optimizer.
    """
    stored = run.optimizer_parameters or {}
    current = run.optimizer_name or ""
    name = current if params.optimizer is None else params.optimizer
    given = params.optimizer_parameters
    if given is None:
        given = stored if name == current else {}
    if name:
        fields = _optimizer_class(component_registry, name).SCHEMA.model_fields
        given = {
            key: value
            for key, value in given.items()
            if key in fields or key not in stored
        }
    return _checked_optimizer_parameters(component_registry, name, given)


def _check_parameters(component_registry, model_name, parameters) -> None:
    """Refuse parameters the model's schema does not accept.

    The callers complete the parameters first, so the defaults filled in are
    checked along with the values given.

    Raises
    ------
    HTTPException
        422 naming every invalid parameter and why it is invalid.
    """
    errors = run_parameter_errors(model_name, parameters, component_registry)
    if errors:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid parameters for model {model_name!r}: {'; '.join(errors)}",
        )


def _check_goal_metric(component_registry, task_name, goal_metric, optimizer_name):
    """Refuse a goal metric the run dialog would not have offered.

    The dialog lists the metrics the task offers, and offers to optimize only
    those that can be. A run without a search may keep any offered metric, or
    none, as its goal.

    Raises
    ------
    HTTPException
        422 for a metric the task does not offer, for a search without a goal
        metric and for a search for a metric that cannot be optimized.
    """
    if goal_metric and goal_metric not in offered_components(
        component_registry, task_name, "Metric"
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Metric {goal_metric!r} is not available for task {task_name}.",
        )
    if not optimizer_name:
        return
    if not goal_metric:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"A run that searches with {optimizer_name} needs a goal metric "
                "to optimize."
            ),
        )
    if not component_registry[goal_metric]["metadata"].get("optimizable", True):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=cannot_be_optimized(goal_metric),
        )


@router.delete("/{run_id}")
@inject
async def delete_run(
    run_id: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Delete the run associated with the provided ID from the database.

    Parameters
    ----------
    run_id : int
        ID of the run to be deleted.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.

    Returns
    -------
    Response with code 204 NO_CONTENT

    Raises
    ------
    HTTPException
        If the run is not registered in the DB.
    HTTPException
        If the database fails to delete it; the run's files are then kept.
    """
    with session_factory() as db:
        try:
            run = db.get(Run, run_id)
            if not run:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Run not found"
                )
            paths = run_file_paths([run])
            db.delete(run)
            db.commit()
        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e

    remove_run_files(paths)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch("/{run_id}")
@inject
async def update_run(
    run_id: int,
    params: UpdateRunParams,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    component_registry=Depends(lambda: di["component_registry"]),
):
    """Updates the run with the provided ID.

    Parameters
    ----------
    run_id : int
        ID of the run to update.
    run_name : Union[str, None], optional
        The new name of the run, by default None.
    run_description : Union[str, None], optional
        The new description of the run, by default None.
    parameters : Union[dict, None], optional
        The new parameters of the run, by default None.
    optimizer: Union[str, None], optional
        The new optimizer of the run, by default None.
    optimizer_parameters: Union[dict, None], optional
        The new optimizer parameters of the run, by default None.
    goal_metric: Union[str, None], optional
        The new goal metric of the run, by default None.
    nested: Union[dict, None], optional
        The new nested cross-validation configuration of the run, by default None.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.

    Returns
    -------
    Dict
        A dictionary containing the updated run record.

    Raises
    ------
    HTTPException
        If no parameters passed.
    HTTPException
        If a parameter is not valid for the schema of the run's model or
        optimizer (HTTP 422).

    Notes
    -----
    New ``parameters`` replace the old ones whole and are completed with the
    model's defaults, as on creation. When the optimizer or its parameters
    change, the run's optimizer parameters are completed with the defaults
    of the run's optimizer; those of an optimizer that is replaced are
    dropped (``_patched_optimizer_parameters``).
    """
    with session_factory() as db:
        try:
            run = db.get(Run, run_id)
            if not run:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Run not found"
                )
            parameters = params.parameters
            if parameters is not None and run.model_name in component_registry:
                parameters = complete_parameters(
                    run.model_name, parameters, component_registry
                )
                _check_parameters(component_registry, run.model_name, parameters)
                parameters = typed_parameters(
                    component_registry[run.model_name]["class"],
                    parameters,
                    component_registry,
                )
            optimizer_sent = (
                params.optimizer is not None or params.optimizer_parameters is not None
            )
            if optimizer_sent:
                optimizer_parameters = _patched_optimizer_parameters(
                    component_registry, run, params
                )

            # apply updates
            stale_files = []
            if params.run_name is not None:
                run.name = params.run_name
            if params.run_description is not None:
                run.description = params.run_description
            if parameters is not None:
                run.parameters = parameters
                # SQLAlchemy skips the write when the new value equals the old
                # one, and 1 == 1.0: a run stored with 1 would keep it.
                flag_modified(run, "parameters")
                stale_files += reset_run(run)
            if params.optimizer is not None:
                run.optimizer_name = params.optimizer
            if optimizer_sent:
                run.optimizer_parameters = optimizer_parameters
                flag_modified(run, "optimizer_parameters")
                stale_files += reset_run(run)
            if params.goal_metric is not None:
                run.goal_metric = params.goal_metric
            # `nested` is nullable, so None is also how the client asks to drop
            # the nested CV config. Check what was actually sent instead of the
            # value, or clearing it would be indistinguishable from omitting it.
            if "nested" in params.model_fields_set:
                run.nested = params.nested

            # The run the patch leaves is checked, so a goal and an optimizer
            # sent apart cannot add up to a search the API would refuse whole.
            # A task missing from the registry is the job's to report.
            if {"goal_metric", "optimizer"} & params.model_fields_set:
                model_session = db.get(ModelSession, run.model_session_id)
                if model_session and model_session.task_name in component_registry:
                    _check_goal_metric(
                        component_registry,
                        model_session.task_name,
                        run.goal_metric,
                        run.optimizer_name,
                    )

            # Truthiness would read a cleared optimizer ("" / {}) as "nothing
            # changed" and skip the commit, so go by which fields were sent.
            if params.model_fields_set:
                db.commit()
                db.refresh(run)
                remove_run_files(stale_files)
                return run
            else:
                raise HTTPException(
                    status_code=status.HTTP_304_NOT_MODIFIED,
                    detail="Record not modified",
                )
        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e


@router.patch("/{run_id}/reset")
@inject
async def reset_run_by_id(
    run_id: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    with session_factory() as db:
        try:
            run = db.get(Run, run_id)
            if not run:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Run not found"
                )
            stale_files = reset_run(run)
            db.commit()
            db.refresh(run)
            remove_run_files(stale_files)
            return run
        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e


@router.get("/{run_id}/operations/count")
@inject
async def get_run_operations_count(
    run_id: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Get the count of operations (explainers and predictions) for a run.

    Parameters
    ----------
    run_id : int
        ID of the run to count operations for.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.

    Returns
    -------
    dict
        A dictionary with 'explainers' and 'predictions' counts.

    Raises
    ------
    HTTPException
        If the run is not found or there's a database error.
    """
    with session_factory() as db:
        try:
            run = db.get(Run, run_id)
            if not run:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Run not found"
                )

            # Count global explainers
            global_explainers_count = (
                db.query(GlobalExplainer)
                .filter(GlobalExplainer.run_id == run_id)
                .count()
            )

            # Count local explainers
            local_explainers_count = (
                db.query(LocalExplainer).filter(LocalExplainer.run_id == run_id).count()
            )

            # Count predictions
            predictions_count = (
                db.query(Prediction).filter(Prediction.run_id == run_id).count()
            )

            # Count reports
            reports_count = db.query(Report).filter(Report.run_id == run_id).count()

            return {
                "explainers": global_explainers_count + local_explainers_count,
                "predictions": predictions_count,
                "reports": reports_count,
            }
        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e


@router.delete("/{run_id}/operations")
@inject
async def delete_run_operations(
    run_id: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Delete all operations (explainers and predictions) associated with a run.

    Parameters
    ----------
    run_id : int
        ID of the run whose operations should be deleted.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.

    Returns
    -------
    dict
        A dictionary indicating the number of deleted items.

    Raises
    ------
    HTTPException
        If the run is not found or there's a database error.
    """
    import os

    with session_factory() as db:
        try:
            run = db.get(Run, run_id)
            if not run:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Run not found"
                )

            deleted_count = {
                "global_explainers": 0,
                "local_explainers": 0,
                "predictions": 0,
                "reports": 0,
            }

            # Delete reports: they describe the predictions of the fit
            # being replaced, so a retrain must not leave them behind.
            reports = db.query(Report).filter(Report.run_id == run_id).all()
            for report in reports:
                if report.artifacts_path and os.path.exists(report.artifacts_path):
                    try:
                        remove_path(report.artifacts_path)
                    except Exception as e:
                        log.warning(f"Failed to delete report file: {e}")
                db.delete(report)
                deleted_count["reports"] += 1

            # Delete global explainers
            global_explainers = (
                db.query(GlobalExplainer).filter(GlobalExplainer.run_id == run_id).all()
            )
            for explainer in global_explainers:
                # Delete associated files
                if explainer.plot_path and os.path.exists(explainer.plot_path):
                    try:
                        remove_path(explainer.plot_path)
                    except Exception as e:
                        log.warning(f"Failed to delete plot file: {e}")
                if explainer.explanation_path and os.path.exists(
                    explainer.explanation_path
                ):
                    try:
                        remove_path(explainer.explanation_path)
                    except Exception as e:
                        log.warning(f"Failed to delete explanation file: {e}")
                db.delete(explainer)
                deleted_count["global_explainers"] += 1

            # Delete local explainers
            local_explainers = (
                db.query(LocalExplainer).filter(LocalExplainer.run_id == run_id).all()
            )
            for explainer in local_explainers:
                # Delete associated files
                if explainer.plots_path and os.path.exists(explainer.plots_path):
                    try:
                        remove_path(explainer.plots_path)
                    except Exception as e:
                        log.warning(f"Failed to delete plots directory: {e}")
                if explainer.explanation_path and os.path.exists(
                    explainer.explanation_path
                ):
                    try:
                        remove_path(explainer.explanation_path)
                    except Exception as e:
                        log.warning(f"Failed to delete explanation file: {e}")
                db.delete(explainer)
                deleted_count["local_explainers"] += 1

            # Delete predictions
            predictions = db.query(Prediction).filter(Prediction.run_id == run_id).all()
            for prediction in predictions:
                # Delete associated files
                if prediction.results_path and os.path.exists(prediction.results_path):
                    try:
                        remove_path(prediction.results_path)
                    except Exception as e:
                        log.warning(f"Failed to delete prediction results: {e}")
                db.delete(prediction)
                deleted_count["predictions"] += 1

            db.commit()

            return {
                "deleted": True,
                "count": deleted_count,
                "total": sum(deleted_count.values()),
            }
        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e


def reset_run(run) -> list:
    """
    Reset a run to NOT_STARTED status and let go of its files.

    The files are not removed here: the caller removes them with
    ``remove_run_files`` once it has committed the reset, so a reset that
    fails to commit keeps the files of the run it left as it was.

    Parameters
    ----------
    run : Run
        The run object to reset.

    Returns
    -------
    list[str]
        The paths of the files the run had, for ``remove_run_files``.
    """
    paths = run_file_paths([run])

    setattr(run, "status", RunStatus.NOT_STARTED)
    for split in SplitEnum:
        setattr(run, f"{split.value}_metrics", None)
        setattr(run, f"{split.value}_metrics_std", None)
        setattr(run, f"{split.value}_metrics_unavailable", None)
    setattr(run, "start_time", None)
    setattr(run, "delivery_time", None)
    setattr(run, "end_time", None)
    # Recorded by the training it undoes, so they go with it.
    setattr(run, "exogenous", None)
    setattr(run, "resolved_parameters", None)

    # Delete metrics from DB
    with di["session_factory"]() as db:
        db.query(Metric).filter(Metric.run_id == run.id).delete()
        db.commit()

    run.plots.clear()

    run.run_path = None
    return paths


# ─── Fold metrics ─────────────────────────────────────────────


def _group_fold_metrics(db, run_id: int, level, split_enum):
    """Fetch fold-level metrics for a run and group them for charting.

    Returns either {metric_name: [values...]} for single-repetition runs, or
    {rep_N: {metric_name: [values...]}} when the run used repeated CV.

    Raises
    ------
    HTTPException
        404 if the run does not exist or has no metrics at the given level/split.
    """
    run = db.get(Run, run_id)
    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Run not found",
        )

    fold_metrics = (
        db.query(Metric)
        .filter(
            Metric.run_id == run_id,
            Metric.level == level,
            Metric.split == split_enum,
        )
        .order_by(Metric.name, Metric.fold_index)
        .all()
    )
    if not fold_metrics:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No fold metrics found for this run",
        )

    # The lists are read by position: the paired tests line fold i of one run
    # up with fold i of another. A metric with no value on some fold would
    # leave a hole that shifts the folds after it, so it is left out whole.
    # Its summary row is unavailable too, and says why in the run's
    # ``{split}_metrics_unavailable``.
    without_value = {metric.name for metric in fold_metrics if metric.value is None}
    fold_metrics = [m for m in fold_metrics if m.name not in without_value]
    # Nothing left is the same answer as nothing stored: an empty mapping
    # would read as a run whose metrics all agree on zero folds.
    if not fold_metrics:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No fold metrics found for this run",
        )

    splits_data = json.loads(run.model_session.splits)
    repetitions = splits_data.get("n_repeats", 1)

    if repetitions > 1:
        folds = splits_data.get("n_splits", None)
        metrics_by_name = {}
        for metric in fold_metrics:
            repetition = metric.fold_index // folds if folds else 0
            rep_str = f"rep_{repetition}"
            metrics_by_name.setdefault(rep_str, {}).setdefault(metric.name, []).append(
                metric.value
            )
        return metrics_by_name

    metrics_by_name = {}
    for metric in fold_metrics:
        metrics_by_name.setdefault(metric.name, []).append(metric.value)
    return metrics_by_name


@router.get("/{run_id}/fold-metrics")
@inject
async def get_fold_metrics(
    run_id: int,
    metric_split: Literal["train", "validation"] = Query("validation"),
    scope: Literal["default", "outer"] = Query("default"),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Retrieve fold-level metrics for cross-validation visualization.

    Parameters
    ----------
    run_id : int
        ID of the run to retrieve fold metrics for.
    metric_split : str, optional
        Which metrics to use: "train" or "validation", by default "validation".
        A fold is scored on its validation partition, so no test metric exists
        at fold level: the rows the session reserved are scored once, by the
        final model, and live at LAST level.
    scope : Literal["default", "outer"], optional
        "default" returns the standard per-fold metrics (LevelEnum.FOLD).
        "outer" returns the outer-loop metrics of a nested CV run
        (LevelEnum.OUTER_FOLD); only available for runs that used nested CV.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.

    Returns
    -------
    dict
        {metric_name: [fold_value, ...]} for single-repetition runs, or
        {rep_N: {metric_name: [fold_value, ...]}} when the run used repeated CV.

    Raises
    ------
    HTTPException
        If the run is not found or has no fold metrics for the given scope.
    """
    split_map = {
        "train": SplitEnum.TRAIN,
        "validation": SplitEnum.VALIDATION,
    }
    level_map = {
        "default": LevelEnum.FOLD,
        "outer": LevelEnum.OUTER_FOLD,
    }

    split_enum = split_map.get(metric_split, SplitEnum.VALIDATION)
    level_enum = level_map.get(scope, LevelEnum.FOLD)

    with session_factory() as db:
        try:
            return _group_fold_metrics(db, run_id, level_enum, split_enum)
        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e


@router.get("/{run_id}/outer-averaged-metrics")
@inject
async def get_outer_averaged_metrics(
    run_id: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Retrieve averaged metrics across outer folds for a nested CV run."""

    with session_factory() as db:
        try:
            run = db.get(Run, run_id)
            if not run:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Run not found",
                )

            if not run.nested:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Run is not nested CV",
                )

            outer_averaged_metrics = get_metrics_for_run(
                db, run_id, level_enum=LevelEnum.LAST_OUTER
            )

            return outer_averaged_metrics

        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e
