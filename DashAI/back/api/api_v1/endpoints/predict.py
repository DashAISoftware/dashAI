import json
import logging
from typing import TYPE_CHECKING, Dict, List

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import HTTPException
from kink import di, inject

from DashAI.back.api.api_v1.schemas.prediction_params import PredictionCreationParams
from DashAI.back.api.utils import task_or_http_error
from DashAI.back.core.enums.status import RunStatus
from DashAI.back.dependencies.database.models import (
    Dataset,
    ModelSession,
    Prediction,
    Run,
)
from DashAI.back.job.predict_job import run_manual_prediction
from DashAI.back.job.prediction_availability import prediction_availability
from DashAI.back.models.forecasting.single_series_forecasting_model import (
    used_exogenous,
)
from DashAI.back.splitters.splits_payload import (
    makes_no_partitions,
    predictable_splits,
)
from DashAI.back.tasks.session_roles import session_io, session_raw_columns

if TYPE_CHECKING:
    from sqlalchemy.orm import Session, sessionmaker

    from DashAI.back.dependencies.registry.component_registry import ComponentRegistry

logger = logging.getLogger(__name__)

#: How many future rows a run that read exogenous variables takes typed in.
#: The form holds a field per row and column, and 200 rows already froze the
#: window that draws it. More rows come in a dataset.
MAX_TYPED_IN_ROWS = 100

router = APIRouter()


def _check_typed_in_rows(rows: int) -> None:
    """Refuse more future rows than are typed in, pointing to a dataset.

    Raises
    ------
    HTTPException
        422 past ``MAX_TYPED_IN_ROWS``.
    """
    if rows > MAX_TYPED_IN_ROWS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"Up to {MAX_TYPED_IN_ROWS} rows are typed in by hand, and "
                f"{rows} were asked for: give a dataset of the future rows "
                "instead."
            ),
        )


@router.post("/")
@inject
async def create_prediction(
    params: PredictionCreationParams,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    component_registry: "ComponentRegistry" = Depends(lambda: di["component_registry"]),
):
    """
    Creates a prediction for a given trained model/run.

    Parameters
    ----------
    run_id : int
        The ID of the trained model/run.
    dataset_id : int | None
        The ID of the dataset to use for prediction (optional).
    split : str | None
        The partition of that dataset to predict on (optional). Only applies
        when the dataset is the one the model was trained on; ``None`` and
        ``"all"`` both mean every row.
    horizon : int | None
        How many steps past the end of the training series to forecast, for a
        task whose ``PREDICTION_MODE`` is ``"horizon"``. Such a task takes no
        dataset nor partition, and a task that predicts rows takes no horizon.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.

    Returns
    -------
    dict
        The prediction created. For a horizon longer than the one the run was
        evaluated on, ``unevaluated_steps`` says how many of its steps no
        backtest measured, and ``evaluated_horizon`` how many it did.

    Raises
    ------
    HTTPException
        404 if the run or its session is not found; 422 if the request asks a
        task for the kind of prediction it does not make.
    """
    db: Session
    with session_factory() as db:
        run: Run = db.get(Run, params.run_id)
        if not run:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Run not found"
            )
        model_session = db.get(ModelSession, run.model_session_id)
        if not model_session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Model session not found",
            )
        # A task missing from the registry is the prediction job's to report,
        # as it always was; only a registered one says how it predicts.
        task = (
            component_registry[model_session.task_name]["class"]
            if model_session.task_name in component_registry
            else None
        )
        future_rows = None
        if params.dataset_id is not None and used_exogenous(run):
            future = db.get(Dataset, params.dataset_id)
            future_rows = getattr(future, "total_rows", None)
        # Refused before the row exists: a prediction the run cannot make
        # would otherwise be created only for its job to fail.
        if task is not None:
            availability = prediction_availability(
                run, model_session, component_registry
            )
            if not availability.available:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=availability.detail,
                )
        _check_partition(params, model_session, component_registry)
        unevaluated_steps = _check_prediction_mode(
            params, run, model_session, task, future_rows
        )

        prediction = Prediction(
            run_id=run.id,
            dataset_id=params.dataset_id,
            split=params.split,
            horizon=params.horizon,
        )
        db.add(prediction)
        db.commit()
        db.refresh(prediction)
        if unevaluated_steps:
            # Not columns: a warning about this request, for the form that
            # sent it, with the horizon the backtest measured.
            prediction.unevaluated_steps = unevaluated_steps
            prediction.evaluated_horizon = _evaluated_horizon(run, task)
        return prediction


def _check_partition(params, model_session, component_registry) -> None:
    """Refuse a partition to a run whose strategy makes none.

    A run of a strategy that fits on the whole dataset predicts on all of its
    rows: ``None`` or ``"all"``. Any other name is refused here rather than
    read against a splitter the session never had.

    Raises
    ------
    HTTPException
        422 for a named partition of such a run.
    """
    if params.split in (None, "all"):
        return
    if makes_no_partitions(model_session.evaluation_strategy, component_registry):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"{model_session.evaluation_strategy} fits on the whole dataset "
                "and makes no partitions: predict on all of its rows."
            ),
        )


def _check_prediction_mode(params, run, model_session, task, future_rows=None) -> int:
    """Refuse a request for a kind of prediction the task does not make.

    A run that read exogenous variables forecasts with their future values
    (RECONCILING_FORECASTING §2.14, decision 5): it takes a dataset of the
    future rows, or no dataset for rows typed by hand, which reach the job
    as ``manual_input_data``. The horizon is the number of those rows: a
    dataset's own (``future_rows``), not given apart, and for rows typed in
    the ``horizon`` the request gives, which the job holds them to.

    Returns
    -------
    int
        For a horizon longer than the run's backtest measured, how many of
        its steps were never evaluated; 0 otherwise. The horizon measured is
        the one the run was cut with, which is in its cuts: the session's
        payload may leave it out and let the splitter fall back to its own.

    Raises
    ------
    HTTPException
        422 naming the task and what it takes instead. 500 for a finished run
        of a task that predicts by horizon with no horizon in its cuts, which
        a backtest always writes.
    """
    task_name = model_session.task_name
    if getattr(task, "PREDICTION_MODE", "rows") != "horizon":
        if params.horizon is not None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"{task_name} predicts rows, not a horizon: give a dataset.",
            )
        return 0

    if used_exogenous(run):
        if params.split is not None or (
            params.dataset_id is not None and params.horizon is not None
        ):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    f"Run {run.id} read exogenous variables, so it forecasts the "
                    "future rows that bring their values: give a dataset of "
                    "them, or type them in. Their number is the horizon."
                ),
            )
        if params.dataset_id is None and params.horizon is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    f"Run {run.id} read exogenous variables: give a dataset of "
                    "the future rows, or say how many rows you type in as the "
                    "horizon."
                ),
            )
        if params.dataset_id is None:
            _check_typed_in_rows(params.horizon)
        rows = future_rows if params.dataset_id is not None else params.horizon
        evaluated = _evaluated_horizon(run, task)
        if evaluated is None or not rows:
            return 0
        return max(0, rows - evaluated)

    if params.dataset_id is not None or params.split is not None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"{task_name} forecasts past the end of its training series, so "
                "it takes a horizon, not a dataset nor a partition to predict."
            ),
        )
    if params.horizon is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"{task_name} forecasts past the end of its training series: "
                "give the horizon, the number of steps to forecast."
            ),
        )
    evaluated = _evaluated_horizon(run, task)
    if evaluated is None:
        # Nothing was measured yet; the job reports the run that cannot predict.
        return 0
    return max(0, params.horizon - evaluated)


def _evaluated_horizon(run, task):
    """The horizon a run's backtest measured, or None when there is none.

    None for a task that predicts rows and for a run that has not finished.
    The horizon is the one the run was cut with, which is in its cuts: the
    session's payload may leave it out and let the splitter fall back to its
    own.

    Raises
    ------
    HTTPException
        500 for a finished run of a task that predicts by horizon with no
        horizon in its cuts, which a backtest always writes.
    """
    if getattr(task, "PREDICTION_MODE", "rows") != "horizon":
        return None
    if run.status != RunStatus.FINISHED:
        return None
    try:
        return int(json.loads(run.split_indexes)["horizon"])
    except (TypeError, ValueError, KeyError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                f"Run {run.id} finished without the cuts of its backtest, so the "
                "horizon it was measured on is unknown: train it again."
            ),
        ) from e


@router.get("/")
@inject
async def get_all_predictions(
    run_id: int = Query(None, description="The ID of the trained model/run"),
    prediction_id: int = Query(None, description="The ID of the prediction"),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """
    Fetches all predictions, optionally filtered by run_id.

    Parameters
    ----------
    run_id : int, optional
        The ID of the trained model/run to filter predictions.
    prediction_id : int, optional
        The ID of the prediction to fetch.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.

    Returns
    -------
    List[Prediction]
        A list of Prediction objects.
    """
    print("Fetching predictions with run_id:", run_id)

    db: Session
    with session_factory() as db:
        query = db.query(Prediction)
        if run_id is not None:
            query = query.filter(Prediction.run_id == run_id)
        if prediction_id is not None:
            query = query.filter(Prediction.id == prediction_id)

        predictions = query.all()

        datasets = (
            db.query(Dataset)
            .filter(Dataset.id.in_([p.dataset_id for p in predictions if p.dataset_id]))
            .all()
        )

        # Concatenate datasets to predictions
        dataset_dict = {dataset.id: dataset for dataset in datasets}
        for prediction in predictions:
            prediction.dataset = dataset_dict.get(prediction.dataset_id)

        return predictions


@router.get("/splits/{run_id}")
@inject
async def get_prediction_splits(
    run_id: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    component_registry: "ComponentRegistry" = Depends(lambda: di["component_registry"]),
):
    """Return the dataset partitions a prediction of this run may target.

    The partitions describe the dataset the model was trained on, so they only
    apply to a prediction run on that same dataset; any other dataset is
    predicted whole. Which partitions exist depends on how the run was
    evaluated, so the splitter that produced it decides the list and its names,
    and a task whose models only predict forward keeps just the partitions
    outside the window its saved model was fitted through.

    Parameters
    ----------
    run_id : int
        The ID of the trained model/run.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
    component_registry : ComponentRegistry
        Registry used to resolve the splitter that produced the run.

    Returns
    -------
    dict
        A ``splits`` list of ``{"name", "rows"}`` entries, empty when the run
        has no partition worth offering; the ``training_dataset_id``; and the
        ``horizon`` the run's backtest measured, which a form that asks for a
        horizon starts on, or None for a task that predicts rows.

    Raises
    ------
    HTTPException
        If the run or its model session does not exist, or if the run was
        produced by a splitter that is no longer registered.
    """
    db: Session
    with session_factory() as db:
        run: Run = db.get(Run, run_id)
        if not run:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Run not found"
            )
        model_session: ModelSession = db.get(ModelSession, run.model_session_id)
        if not model_session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Model session not found",
            )
        session_splits = model_session.splits
        split_indexes = run.split_indexes
        training_dataset_id = model_session.dataset_id
        training_dataset = db.get(Dataset, training_dataset_id)
        training_rows = getattr(training_dataset, "total_rows", None)
        task_name = model_session.task_name
        evaluation_strategy = model_session.evaluation_strategy
        task = (
            component_registry[task_name]["class"]
            if task_name in component_registry
            else None
        )
        horizon = _evaluated_horizon(run, task)
        exogenous = (
            {"columns": run.exogenous["columns"], "max_rows": MAX_TYPED_IN_ROWS}
            if used_exogenous(run)
            else None
        )

    try:
        if makes_no_partitions(evaluation_strategy, component_registry):
            # The whole dataset is the only set of rows such a run has; its
            # empty splits payload is not a splitter's to describe.
            splits = [{"name": "all", "rows": training_rows}]
        else:
            splits = predictable_splits(
                session_splits,
                split_indexes,
                component_registry,
                task_name=task_name,
                evaluation_strategy=evaluation_strategy,
            )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e)
        ) from e

    declared = {
        "splits": splits,
        "training_dataset_id": training_dataset_id,
        "horizon": horizon,
    }
    if exogenous is not None:
        # Only for a run that read them, so the prediction asks for their
        # future values with their types; any other run asks what it did.
        declared["exogenous"] = exogenous
    return declared


@router.get("/future-dates/{run_id}")
@inject
async def get_future_dates(
    run_id: int,
    horizon: int = Query(..., ge=1, description="How many steps to date"),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    component_registry: "ComponentRegistry" = Depends(lambda: di["component_registry"]),
):
    """The dates of the ``horizon`` steps after a forecasting run's series.

    The table to type a future in by hand starts on them (RECONCILING_FORECASTING
    §2.14, decision 5): the kept model's grid gives them, in the format the
    training dataset declares its time index with.

    Returns
    -------
    dict
        ``{"time_index": column, "dates": [...]}``.

    Raises
    ------
    HTTPException
        404 if the run or its session does not exist, or the run kept no
        model with a grid; 422 for a task that predicts rows, for more rows
        than are typed in (``MAX_TYPED_IN_ROWS``), or for steps dated past
        the last date pandas holds.
    """
    import pandas as pd
    from pandas.errors import OutOfBoundsDatetime

    from DashAI.back.dataloaders.classes.dashai_dataset import get_columns_spec
    from DashAI.back.tasks.time_grid import TimeGrid
    from DashAI.back.types.date_utils import DEFAULT_DATE_FORMAT

    _check_typed_in_rows(horizon)
    with session_factory() as db:
        run: Run = db.get(Run, run_id)
        model_session = db.get(ModelSession, run.model_session_id) if run else None
        if not run or not model_session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Run not found"
            )
        task = task_or_http_error(model_session.task_name, component_registry)
        if not hasattr(task, "split_inputs"):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"{model_session.task_name} predicts rows, not dates.",
            )
        (time_index,), _ = task.split_inputs(session_io(model_session, task).inputs)
        training = db.get(Dataset, model_session.dataset_id)
        model_class = component_registry[run.model_name]["class"]
        run_path, training_path = run.run_path, f"{training.file_path}/dataset"

    try:
        grid = TimeGrid.from_ref(model_class.load(run_path).time_grid)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Run {run_id} kept no forecasting model to date its steps.",
        ) from e
    spec = get_columns_spec(training_path).get(time_index) or {}
    # The spec keeps a Date's format under "dtype": the same format the
    # future rows are parsed with (PrepareFutureUnit).
    date_format = (
        spec.get("dtype") if spec.get("type") == "Date" else None
    ) or DEFAULT_DATE_FORMAT
    try:
        dates = grid.dates(grid.n_steps, horizon)
    except OutOfBoundsDatetime as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"{horizon} steps after the series reach past "
                f"{pd.Timestamp.max:%Y-%m-%d}, the last date there is: ask for "
                "fewer."
            ),
        ) from e
    return {"time_index": time_index, "dates": list(dates.strftime(date_format))}


@router.get("/filter_datasets")
async def filter_datasets_endpoint(
    run_id: int = Query(..., description="The ID of the trained model/run"),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    component_registry: "ComponentRegistry" = Depends(lambda: di["component_registry"]),
):
    """
    Return the ids of every dataset that has all the run model's input columns.

    The run, model session, and every dataset's schema are checked in a single
    request (reading only the Arrow schema metadata for each dataset, never its
    rows) and only the matching ids are returned, so the frontend does not have
    to validate datasets one at a time or fetch full dataset info up front.

    Parameters
    ----------
    run_id : int
        The ID of the trained model/run.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.

    Returns
    -------
    dict
        ``{"valid_dataset_ids": [...]}`` with the ids of the matching datasets.
    """
    from DashAI.back.dataloaders.classes.dashai_dataset import get_columns_spec

    try:
        with session_factory() as db:
            run: Run = db.get(Run, run_id)
            if not run:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Run not found"
                )

            model_session: ModelSession = db.get(ModelSession, run.model_session_id)
            if not model_session:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Model session not found",
                )
            task = task_or_http_error(model_session.task_name, component_registry)
            io = session_io(model_session, task)
            input_columns = session_raw_columns(model_session, io)
            if used_exogenous(run):
                # The future of a run that read exogenous variables: its dates
                # and the raw columns it read, as it recorded them (§2.14,
                # mismatch 7), not every input of the session.
                (time_index,), _ = task.split_inputs(io.inputs)
                input_columns = [time_index] + [
                    column["name"] for column in run.exogenous["columns"]
                ]

            datasets = db.query(Dataset).all()
            valid_dataset_ids = []
            for dataset in datasets:
                try:
                    columns_spec = get_columns_spec(f"{dataset.file_path}/dataset")
                except Exception as e:
                    logger.warning(
                        "Could not read dataset %s schema: %s", dataset.id, e
                    )
                    continue
                if all(col in columns_spec for col in input_columns):
                    valid_dataset_ids.append(dataset.id)
            return {"valid_dataset_ids": valid_dataset_ids}
    except HTTPException:
        # Re-raise HTTPExceptions as-is
        raise
    except Exception as e:
        logger.exception("Error filtering datasets: %s", str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while filtering datasets",
        ) from e


@router.delete("/{prediction_id}")
@inject
async def delete_prediction(
    prediction_id: str,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """
    Deletes a prediction file based on the provided predict_name.

    Parameters
    ----------
    prediction_id : str
        The ID of the prediction file to delete.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.

    Raises
    ------
    HTTPException
        If the file cannot be found or deleted.
    """
    logger.debug("Deleting prediction file with ID %s", prediction_id)
    import os
    import shutil

    with session_factory() as db:
        prediction: Prediction | None = db.get(Prediction, int(prediction_id))

        if not prediction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Prediction not found",
            )

        predict_path = prediction.results_path
        db.delete(prediction)
        db.commit()

    try:
        if predict_path and os.path.exists(predict_path):
            shutil.rmtree(predict_path)
            logger.debug("File %s deleted successfully", predict_path)
    except HTTPException as e:
        raise e
    except Exception as e:
        logger.exception("Error deleting file %s: %s", predict_path, str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while deleting the prediction file",
        ) from e


@router.post("/preview")
@inject
async def preview_manual_prediction(
    request: Request,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Run a synchronous manual prediction and return results without persisting.

    Parameters
    ----------
    run_id : int
        The ID of the trained model/run.
    manual_input_data : str
        JSON-encoded list of row dicts (one dict per input row, keyed by column name).

    Returns
    -------
    dict
        ``{"columns": [...], "rows": [[...], ...]}``
    """
    import re

    from starlette.datastructures import UploadFile

    form = await request.form()

    run_id = form.get("run_id")
    manual_input_data = form.get("manual_input_data")
    if run_id is None or manual_input_data is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Missing run_id or manual_input_data",
        )

    try:
        run_id_int = int(run_id)
    except (TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid run_id: {run_id}",
        ) from e

    try:
        rows_data: List[Dict] = json.loads(manual_input_data)
    except (json.JSONDecodeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid manual_input_data JSON: {e}",
        ) from e

    if not isinstance(rows_data, list) or not rows_data:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "manual_input_data must be a JSON array with at least "
                "one object (list[dict])."
            ),
        )

    if not all(isinstance(item, dict) for item in rows_data):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Each item in manual_input_data must be a JSON object (dict).",
        )

    file_key_regex = re.compile(r"^file_(\d+)_(.+)$")
    for field_name, value in form.multi_items():
        if not isinstance(value, UploadFile):
            continue

        match = file_key_regex.match(field_name)
        if not match:
            continue

        row_index = int(match.group(1))
        column_name = match.group(2)
        if row_index < 0 or row_index >= len(rows_data):
            continue

        if rows_data[row_index].get(column_name) == field_name:
            rows_data[row_index][column_name] = value

    unseen = []
    columns, rows = await run_in_threadpool(
        run_manual_prediction,
        run_id=run_id_int,
        manual_input_data=rows_data,
        session_factory=session_factory,
        unseen=unseen,
    )
    response = {"columns": columns, "rows": rows}
    # Only when there is something to say, so a preview of categories the
    # model saw answers exactly as it always has.
    if unseen:
        response["unseen_categories"] = unseen
    return response
