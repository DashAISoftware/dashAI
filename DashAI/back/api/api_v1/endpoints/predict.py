import json
import logging
from typing import TYPE_CHECKING, Dict, List

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import HTTPException
from kink import di, inject
from sqlalchemy import or_

from DashAI.back.api.api_v1.endpoints.runs import check_run_access, run_permission
from DashAI.back.api.api_v1.schemas.prediction_params import PredictionCreationParams
from DashAI.back.auth.dependencies import (
    check_input_dataset,
    get_current_user,
    get_user_permissions,
)
from DashAI.back.dependencies.database.models import (
    Dataset,
    ModelSession,
    Prediction,
    Run,
    User,
)
from DashAI.back.job.predict_job import run_manual_prediction
from DashAI.back.splitters.splits_payload import predictable_splits

if TYPE_CHECKING:
    from sqlalchemy.orm import Session, sessionmaker

    from DashAI.back.dependencies.registry.component_registry import ComponentRegistry

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)


router = APIRouter()


def check_prediction_access(
    db: "Session", user: User, prediction_id: int, permission: str
) -> Prediction:
    """Return the prediction if the user has ``permission`` in its project.

    A prediction belongs to a run, whose model session gives the project.

    Raises
    ------
    HTTPException
        404 if the prediction does not exist or is in a project the user
        cannot enter; 403 if the user lacks the permission.
    """
    prediction = db.get(Prediction, prediction_id)
    if prediction is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Prediction not found"
        )
    check_run_access(db, user, prediction.run_id, permission, "Prediction")
    return prediction


@router.post("/")
@inject
async def create_prediction(
    params: PredictionCreationParams,
    user: User = Depends(get_current_user),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    component_registry: "ComponentRegistry" = Depends(lambda: di["component_registry"]),
):
    """
    Creates a prediction for a given trained model/run.

    Predicting runs the model, so it needs ``models.execute`` in the run's
    project. The dataset predicted on must be of that project or universal.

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
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.

    Returns
    -------
    dict
        A dictionary containing the prediction result.

    Raises
    ------
    HTTPException
        If the run or model session is not found.
    """
    db: Session
    with session_factory() as db:
        run = check_run_access(db, user, params.run_id, "models.execute")
        if params.dataset_id is not None:
            check_input_dataset(
                db, user, params.dataset_id, run.model_session.project_id
            )

        prediction = Prediction(
            run_id=run.id,
            dataset_id=params.dataset_id,
            split=params.split,
        )
        db.add(prediction)
        db.commit()
        db.refresh(prediction)
        return prediction


@router.get("/")
@inject
async def get_all_predictions(
    run_id: int = Query(None, description="The ID of the trained model/run"),
    prediction_id: int = Query(None, description="The ID of the prediction"),
    user: User = Depends(get_current_user),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """
    Fetches all predictions, optionally filtered by run_id.

    Each filter needs ``models.read`` in the project of its run. Without
    filters the predictions of every project are listed, so only
    administrators may.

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
    db: Session
    with session_factory() as db:
        if run_id is not None:
            check_run_access(db, user, run_id, "models.read")
        if prediction_id is not None:
            try:
                check_prediction_access(db, user, prediction_id, "models.read")
            except HTTPException as e:
                # A missing prediction has always been an empty list; one in a
                # project the user cannot enter must look the same
                if e.status_code != status.HTTP_404_NOT_FOUND:
                    raise
                return []
        if (
            run_id is None
            and prediction_id is None
            and "projects.oversee" not in get_user_permissions(user)
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )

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


@router.get(
    "/splits/{run_id}",
    dependencies=[Depends(run_permission("models.read"))],
)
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
        has no partition worth offering.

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
        task_name = model_session.task_name
        evaluation_strategy = model_session.evaluation_strategy

    try:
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

    return {"splits": splits, "training_dataset_id": training_dataset_id}


@router.get("/filter_datasets")
async def filter_datasets_endpoint(
    run_id: int = Query(..., description="The ID of the trained model/run"),
    user: User = Depends(get_current_user),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """
    Return the ids of every dataset that has all the run model's input columns.

    The run, model session, and every dataset's schema are checked in a single
    request (reading only the Arrow schema metadata for each dataset, never its
    rows) and only the matching ids are returned, so the frontend does not have
    to validate datasets one at a time or fetch full dataset info up front.

    It needs ``models.read`` in the run's project, and only the datasets a
    prediction of the run may use are checked: those of that project and the
    universal ones.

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
            run = check_run_access(db, user, run_id, "models.read")
            model_session: ModelSession = run.model_session
            input_columns = list(model_session.input_columns)

            datasets = (
                db.query(Dataset)
                .filter(
                    or_(
                        Dataset.project_id.is_(None),
                        Dataset.project_id == model_session.project_id,
                    )
                )
                .all()
            )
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
    prediction_id: int,
    user: User = Depends(get_current_user),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """
    Deletes a prediction and its results, which needs ``models.delete``.

    Parameters
    ----------
    prediction_id : int
        The ID of the prediction to delete.
    user : User
        The current user.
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
        prediction = check_prediction_access(db, user, prediction_id, "models.delete")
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
    user: User = Depends(get_current_user),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Run a synchronous manual prediction and return results without persisting.

    It runs the model, so it needs ``models.execute`` in the run's project.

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
                "manual_input_data must be a non-empty JSON array "
                "of objects (list[dict])."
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

    # Checked once the request is well formed, right before the model runs
    with session_factory() as db:
        check_run_access(db, user, run_id_int, "models.execute")

    columns, rows = await run_in_threadpool(
        run_manual_prediction,
        run_id=run_id_int,
        manual_input_data=rows_data,
        session_factory=session_factory,
    )
    return {"columns": columns, "rows": rows}
