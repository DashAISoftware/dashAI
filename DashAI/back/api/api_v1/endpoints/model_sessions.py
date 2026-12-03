import logging
from typing import TYPE_CHECKING, Union

from fastapi import APIRouter, Depends, Response, status
from fastapi.exceptions import HTTPException
from kink import di, inject
from pydantic import ValidationError
from sqlalchemy import exc, select

from DashAI.back.api.api_v1.schemas.model_sessions_params import (
    ColumnsValidationParams,
    ModelSessionBulkDeleteParams,
    ModelSessionParams,
    PreprocessingStructureParams,
)
from DashAI.back.api.utils import remove_path
from DashAI.back.auth.dependencies import (
    ProjectAccess,
    check_dataset_in_project,
    check_project_permission,
    get_current_user,
    require_project_permission,
)
from DashAI.back.dependencies.database.models import (
    Dataset,
    ModelSession,
    Run,
    User,
)
from DashAI.back.job.preprocessing_job import PreprocessingJob
from DashAI.back.preprocessing.column_ref import ConverterSequence, RawColumnRef
from DashAI.back.preprocessing.structure import (
    StructureError,
    infer_structure,
    resolve_state_refs,
)
from DashAI.back.splitters.splits_payload import (
    META_KEYS,
    normalize_splits_payload,
    schema_placeholder_defaults,
)

if TYPE_CHECKING:
    from sqlalchemy.orm import Session, sessionmaker

    from DashAI.back.dependencies.job_queues import BaseJobQueue
    from DashAI.back.dependencies.registry import ComponentRegistry
    from DashAI.back.tasks.base_task import BaseTask


logging.basicConfig(level=logging.DEBUG)
log = logging.getLogger(__name__)

router = APIRouter()


def check_model_session_access(
    db: "Session",
    user: User,
    model_session_id: int,
    permission: str,
    what: str = "Model session",
) -> ModelSession:
    """Return the model session if the user has ``permission`` in its project.

    Runs and what is made from them (predictions, explanations, reports)
    belong to a session, so their routes check the permission on the
    session's project too, naming themselves in the 404.

    Parameters
    ----------
    db : Session
        Open database session.
    user : User
        The current user.
    model_session_id : int
        Id of the model session.
    permission : str
        Uid of the required project permission, such as "models.read".
    what : str
        Name of the object for the 404 message.

    Raises
    ------
    HTTPException
        404 if the session does not exist or is in a project the user cannot
        enter; 403 if the user lacks the permission, or the session has no
        project and the user is not an administrator.
    """
    model_session = db.get(ModelSession, model_session_id)
    if model_session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"{what} not found"
        )
    check_project_permission(db, user, model_session.project_id, permission, what)
    return model_session


def model_session_permission(permission: str):
    """Build a dependency that checks ``permission`` on the path's session.

    Usage:
    ``dependencies=[Depends(model_session_permission("models.read"))]``.
    """

    def dependency(
        model_session_id: int,
        user: User = Depends(get_current_user),
        session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    ) -> User:
        with session_factory() as db:
            check_model_session_access(db, user, model_session_id, permission)
        return user

    return dependency


def _check_new_dataset(
    db: "Session", user: User, model_session: ModelSession, dataset_id: int
) -> None:
    """Check the dataset a session is moved to, with the rule of creation.

    It must be of the session's project or universal, so the session's data
    does not come from another project.
    """
    dataset = db.get(Dataset, dataset_id)
    if dataset is None or dataset.project_id not in (None, model_session.project_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found"
        )
    if dataset.project_id is not None:
        check_project_permission(
            db, user, dataset.project_id, "datasets.read", "Dataset"
        )


# Every concrete value type name that DashAIValue's wildcard covers (i.e. every
# DashAIValue subclass in DashAI/back/types/value_types.py), used so a task
# declaring the wildcard (e.g. ClassificationTask) still accepts a converter
# group whose declared type is one of these, not just "DashAIValue" itself.
_DASHAI_VALUE_TYPE_NAMES = {
    "Integer",
    "Float",
    "Text",
    "Time",
    "Timestamp",
    "Duration",
    "Decimal",
    "Date",
    "Binary",
}


@router.get("/")
@inject
async def get_model_sessions(
    access: ProjectAccess = Depends(require_project_permission("models.read")),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Retrieve the model sessions of the project given in ``project_id``.

    Parameters
    ----------
    access : ProjectAccess
        The current user's access to the project, which needs ``models.read``.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.


    Returns
    -------
    List[dict]
        A list of dict containing model sessions.
    """
    with session_factory() as db:
        try:
            all_model_sessions = (
                db.query(ModelSession)
                .filter(ModelSession.project_id == access.project.id)
                .all()
            )
        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e
        return all_model_sessions


@router.get(
    "/{model_session_id}",
    dependencies=[Depends(model_session_permission("models.read"))],
)
@inject
async def get_model_session(
    model_session_id: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Retrieve the model session associated with the provided ID.

    Parameters
    ----------
    model_session_id : int
        ID of the model session to retrieve.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.

    Returns
    -------
    JSON
        JSON with the specified model session id.
    """
    with session_factory() as db:
        try:
            model_session = db.get(ModelSession, model_session_id)
            if not model_session:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Model session not found",
                )
        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e
        return model_session


def _load_sample_dataset(db, dataset_id: int):
    """Load the first rows of a dataset, enough for its columns and types.

    Parameters
    ----------
    db : Session
        An open database session.
    dataset_id : int
        The dataset to load.

    Returns
    -------
    DashAIDataset
        At most 5 rows of the dataset, with every column and its type.

    Raises
    ------
    HTTPException
        404 if the dataset is not registered.
    """
    import os

    import pyarrow as pa
    import pyarrow.ipc as ipc

    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset

    dataset = db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset not found",
        )
    data_filepath = os.path.join(f"{dataset.file_path}/dataset", "data.arrow")
    with pa.OSFile(data_filepath, "rb") as source:
        reader = ipc.open_file(source)
        batch = reader.get_batch(0)
        sample_batch = batch.slice(0, min(5, batch.num_rows))
    return DashAIDataset(pa.Table.from_batches([sample_batch]))


def _type_allowed(type_name, allowed_types) -> bool:
    """Whether a column type is one of a task's allowed input types.

    A task declaring the DashAIValue wildcard accepts every concrete value
    type; an unknown type (None) is let through, since only a fit can tell.
    """
    if not allowed_types or type_name is None:
        return True
    return type_name in allowed_types or (
        "DashAIValue" in allowed_types and type_name in _DASHAI_VALUE_TYPE_NAMES
    )


@router.post("/preprocessing/structure")
@inject
async def get_preprocessing_structure(
    params: PreprocessingStructureParams,
    access: ProjectAccess = Depends(require_project_permission("models.write")),
    component_registry: "ComponentRegistry" = Depends(lambda: di["component_registry"]),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Estimate the dataset structure after every step of a converter chain.

    Read only: nothing is fit and nothing is stored. The session wizard calls
    it on every change to the chain, to offer only columns that exist at each
    step and to flag steps that cannot work. It is a step of creating a
    session, so it follows the rule of creation: ``models.write`` in the
    ``project_id`` query parameter, and a dataset of that project or
    universal.

    Parameters
    ----------
    params : PreprocessingStructureParams
        The dataset, the candidate and target columns, and the chain.

    Returns
    -------
    StructureResult
        The state after every step, their errors and warnings, and the final
        state.
    """
    with session_factory() as db:
        check_dataset_in_project(access, db.get(Dataset, params.dataset_id))
        try:
            sample = _load_sample_dataset(db, params.dataset_id)
        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e
    return infer_structure(
        dataset_types=sample.types,
        candidates=params.candidates,
        target=params.output_columns,
        steps=params.steps,
        component_registry=component_registry,
    )


@router.post("/validation")
@inject
async def validate_columns(
    params: ColumnsValidationParams,
    access: ProjectAccess = Depends(require_project_permission("models.write")),
    component_registry: "ComponentRegistry" = Depends(lambda: di["component_registry"]),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Validate if dataset columns are compatible with a task.

    With `preprocessing`, every input ref is resolved against the chain's
    estimated final structure and its type checked against the task's input
    types; the original columns among them also go through the task's own
    validation, as without preprocessing.

    Like the structure estimate, it is a step of creating a session and
    follows the rule of creation.
    """
    with session_factory() as db:
        check_dataset_in_project(access, db.get(Dataset, params.dataset_id))
        try:
            minimal_dataset = _load_sample_dataset(db, params.dataset_id)

            column_names = minimal_dataset.column_names

            group_refs = [
                ref for ref in (params.input_refs or []) if ref.kind == "group"
            ]

            if not group_refs and len(
                params.inputs_columns + params.outputs_columns
            ) > len(column_names):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Column index out of range",
                )

            inputs_names = (
                [r.name for r in params.input_refs if r.kind == "raw"]
                if params.input_refs
                else params.inputs_columns
            )
            outputs_names = params.outputs_columns

        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e

    if params.task_name not in component_registry:
        raise HTTPException(
            status_code=404,
            detail=f"Task {params.task_name} not found in the registry.",
        )

    task: "BaseTask" = component_registry[params.task_name]["class"]()

    if params.preprocessing:
        allowed_input_types = set(task.get_metadata().get("inputs_types", []))
        structure = infer_structure(
            dataset_types=minimal_dataset.types,
            candidates=list(column_names),
            target=outputs_names,
            steps=params.preprocessing,
            component_registry=component_registry,
        )
        if not structure.valid:
            return {
                "dataset_status": "invalid",
                "error": "The preprocessing chain has an invalid step.",
            }
        try:
            items = resolve_state_refs(
                params.input_refs or [], structure.final, set(outputs_names)
            )
        except StructureError as e:
            return {"dataset_status": "invalid", "error": e.message.code}
        for item in items:
            if not _type_allowed(item.type, allowed_input_types):
                return {
                    "dataset_status": "invalid",
                    "error": (
                        f"Input of type '{item.type}' is not one of the task's "
                        f"allowed input types {sorted(allowed_input_types)}."
                    ),
                }
    elif group_refs:
        # A ref to a converter's output only has a type through the chain's
        # estimated structure, which needs the preprocessing steps.
        return {
            "dataset_status": "invalid",
            "error": "References to converter outputs need the preprocessing steps.",
        }

    validation_response = {}

    try:
        task.prepare_for_task(
            dataset=minimal_dataset,
            input_columns=inputs_names,
            output_columns=outputs_names,
        )
        validation_response["dataset_status"] = "valid"
    except (TypeError, ValueError) as e:
        validation_response["dataset_status"] = "invalid"
        validation_response["error"] = str(e)
    return validation_response


def _validate_splits(splits: str, component_registry: "ComponentRegistry") -> None:
    """Validate a splits payload against the schema of its splitter.

    The payload carries the splitter's schema parameters at the top level. Any
    parameter the caller left out is filled with the schema placeholder, which
    is the value the frontend form would have submitted, so a manual split
    (which carries row indexes instead of proportions) validates too.

    Parameters
    ----------
    splits : str
        The splits payload, serialized as JSON.
    component_registry : ComponentRegistry
        Registry used to resolve the splitter named in the payload.

    Raises
    ------
    HTTPException
        If the payload is not valid JSON, names a splitter that is not
        registered, or carries parameters the splitter schema rejects.
    """
    import json

    try:
        splits_data = normalize_splits_payload(json.loads(splits))
    except (TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"splits is not a valid JSON object: {e}",
        ) from e

    splitter_name = splits_data.get("splitter_name")
    if splitter_name not in component_registry:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Splitter {splitter_name} does not exist in the registry.",
        )

    splitter_class = component_registry[splitter_name]["class"]
    parameters = {
        key: value for key, value in splits_data.items() if key not in META_KEYS
    }
    try:
        splitter_class.SCHEMA.model_validate(
            {**schema_placeholder_defaults(splitter_class), **parameters}
        )
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid configuration for splitter {splitter_name}: {e}",
        ) from e


# A training-only resampler runs twice (PreprocessingJob and ModelJob replay
# the chain), so both runs must draw the same rows.
DEFAULT_RESAMPLING_SEED = 42


def _with_resampling_seeds(steps, component_registry):
    """Give every training-only resampling step without a seed a fixed one.

    Stored in the step's params, so it is visible in the session info. A
    seed the user chose is kept.

    Parameters
    ----------
    steps : list of ConverterStep
        The session's preprocessing steps, as submitted.
    component_registry : ComponentRegistry
        Resolves each step's converter class.

    Returns
    -------
    list of ConverterStep
        The steps, with `random_state` filled in where it was missing.
    """
    seeded = []
    for step in steps:
        converter_class = (
            component_registry[step.converter]["class"]
            if step.converter in component_registry
            else None
        )
        needs_seed = (
            converter_class is not None
            and getattr(converter_class, "ROWS_APPLY_TO", None) == "train"
            and step.params.get("random_state") is None
        )
        if needs_seed:
            step = step.model_copy(
                update={
                    "params": {**step.params, "random_state": DEFAULT_RESAMPLING_SEED}
                }
            )
        seeded.append(step)
    return seeded


def _check_preprocessing_structure(
    db, params, sequence, input_column_refs, component_registry
) -> None:
    """Reject a session whose chain or inputs cannot work, before creating it.

    Without this, the session would be created and its PreprocessingJob
    would only fail afterwards, with an error like a bare missing column
    name.

    Raises
    ------
    HTTPException
        422 with the estimated structure when a step is invalid, or with the
        error when an input ref points at something the chain does not
        produce (or consumed).
    """
    sample = _load_sample_dataset(db, params.dataset_id)
    structure = infer_structure(
        dataset_types=sample.types,
        candidates=list(sample.column_names),
        target=params.output_columns,
        steps=sequence.steps,
        component_registry=component_registry,
    )
    if not structure.valid:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "message": "The preprocessing chain has an invalid step.",
                "structure": structure.model_dump(mode="json"),
            },
        )
    try:
        resolve_state_refs(
            input_column_refs, structure.final, set(params.output_columns)
        )
    except StructureError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "message": "An input column does not exist after preprocessing.",
                "error": e.message.model_dump(mode="json"),
            },
        ) from e


@router.post("/", status_code=status.HTTP_201_CREATED)
@inject
async def create_model_session(
    params: ModelSessionParams,
    access: ProjectAccess = Depends(require_project_permission("models.write")),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    component_registry: "ComponentRegistry" = Depends(lambda: di["component_registry"]),
    job_queue: "BaseJobQueue" = Depends(lambda: di["job_queue"]),
):
    """Create a new model session.

    The session belongs to the project given in the ``project_id`` query
    parameter, which needs ``models.write``. Its dataset must be of that
    project or universal.

    Parameters
    ----------
    params : ModelSessionParams
        The new model session parameters.
    access : ProjectAccess
        The current user's access to the project.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.
    component_registry : ComponentRegistry
        Registry used to resolve the splitter named in the splits payload.

    Returns
    -------
    ModelSession
        The created model session.

    Raises
    ------
    HTTPException
        If the splits payload is not valid for the selected splitter.
    HTTPException
        If the dataset with id dataset_id is not registered in the DB.
    """
    import os

    import pyarrow as pa
    import pyarrow.ipc as ipc

    _validate_splits(params.splits, component_registry)

    sequence = ConverterSequence(
        steps=_with_resampling_seeds(params.preprocessing, component_registry)
    )
    try:
        sequence.validate_scopes()
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        ) from e
    has_preprocessing = len(sequence.steps) > 0

    if has_preprocessing and not params.input_column_refs:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "input_column_refs is required when preprocessing steps are provided"
            ),
        )

    input_column_refs = params.input_column_refs or [
        RawColumnRef(name=name) for name in params.input_columns
    ]

    with session_factory() as db:
        try:
            dataset = check_dataset_in_project(
                access, db.get(Dataset, params.dataset_id)
            )
            dataset_path = f"{dataset.file_path}/dataset"
            data_filepath = os.path.join(dataset_path, "data.arrow")

            with pa.OSFile(data_filepath, "rb") as source:
                reader = ipc.open_file(source)
                schema = reader.schema
                column_names = schema.names

            if has_preprocessing:
                _check_preprocessing_structure(
                    db, params, sequence, input_column_refs, component_registry
                )

            # When preprocessing is configured, input_columns is only a
            # placeholder until PreprocessingJob resolves the real ones, so
            # it cannot be checked against the raw dataset's column count.
            if not has_preprocessing and len(
                params.input_columns + params.output_columns
            ) > len(column_names):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Column index out of range",
                )

            model_session = ModelSession(
                dataset_id=params.dataset_id,
                project_id=access.project.id,
                task_name=params.task_name,
                name=params.name,
                input_columns=params.input_columns,
                output_columns=params.output_columns,
                train_metrics=params.train_metrics,
                validation_metrics=params.validation_metrics,
                test_metrics=params.test_metrics,
                evaluation_strategy=params.evaluation_strategy,
                splits=params.splits,
                preprocessing=sequence.model_dump(mode="json"),
                input_column_refs=[
                    ref.model_dump(mode="json") for ref in input_column_refs
                ],
                preprocessing_status="pending" if has_preprocessing else "ready",
            )
            db.add(model_session)
            db.commit()
            db.refresh(model_session)

            if has_preprocessing:
                job_id = job_queue.put(
                    PreprocessingJob(model_session_id=model_session.id)
                ).id
                model_session.preprocessing_job_id = str(job_id)
                db.commit()
                db.refresh(model_session)

            return model_session
        except exc.IntegrityError as e:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Model session with name '{params.name}' already exists.",
            ) from e
        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e


@router.delete("/")
@inject
async def delete_model_sessions(
    params: ModelSessionBulkDeleteParams,
    user: User = Depends(get_current_user),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Delete multiple model sessions, in a single transaction.

    Parameters
    ----------
    params : ModelSessionBulkDeleteParams
        The IDs of the model sessions to delete. IDs that do not match an
        existing model session are silently skipped rather than failing the
        whole request, and so are sessions of projects the user cannot enter,
        which look missing. If the user cannot delete any of the others, none
        is deleted.
    user : User
        The current user, who needs ``models.delete`` in each session's
        project.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.

    Returns
    -------
    Response with code 204 NO_CONTENT
    """
    with session_factory() as db:
        try:
            model_sessions = []
            for model_session_id in params.ids:
                try:
                    model_sessions.append(
                        check_model_session_access(
                            db, user, model_session_id, "models.delete"
                        )
                    )
                except HTTPException as e:
                    if e.status_code != status.HTTP_404_NOT_FOUND:
                        raise
            for model_session in model_sessions:
                db.delete(model_session)

            db.commit()
            return Response(status_code=status.HTTP_204_NO_CONTENT)
        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e


@router.delete(
    "/{model_session_id}",
    dependencies=[Depends(model_session_permission("models.delete"))],
)
@inject
async def delete_model_session(
    model_session_id: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Delete the model session associated with the provided ID from the database.

    Parameters
    ----------
    model_session_id : int
        ID of the model session to be deleted.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.

    Returns
    -------
    Response with code 204 NO_CONTENT
    """
    import os

    with session_factory() as db:
        try:
            model_session = db.get(ModelSession, model_session_id)
            if not model_session:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Model session not found",
                )

            # Snapshot the on-disk paths of the runs that the FK cascade is
            # about to delete, so they can be cleaned up after the commit.
            runs = db.query(Run).filter(Run.model_session_id == model_session_id).all()
            paths_to_clean = [
                path
                for run in runs
                for path in (
                    run.run_path,
                    run.plot_history_path,
                    run.plot_slice_path,
                    run.plot_contour_path,
                    run.plot_importance_path,
                )
            ]

            db.delete(model_session)
            db.commit()
        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e

    # Best-effort disk cleanup, done only once the DB delete has committed:
    # a cleanup failure here must not undo an otherwise-successful deletion.
    for path in paths_to_clean:
        if path and os.path.exists(path):
            try:
                remove_path(path)
            except (OSError, ValueError) as e:
                log.warning(f"Failed to delete path {path}: {e}")

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch(
    "/{model_session_id}",
    dependencies=[Depends(model_session_permission("models.write"))],
)
@inject
async def update_model_session(
    model_session_id: int,
    dataset_id: Union[int, None] = None,
    task_name: Union[str, None] = None,
    name: Union[str, None] = None,
    user: User = Depends(get_current_user),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Update the model session associated with the provided ID.

    Parameters
    ----------
    model_session_id : int
        ID of the model session to update.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy session.
        The generated session can be used to access and query the database.

    Returns
    -------
    Dict
        A dictionary containing the updated model session record.
    """
    with session_factory() as db:
        try:
            model_session = db.get(ModelSession, model_session_id)
            if model_session is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Model session not found",
                )

            # Validate name if provided
            if name is not None:
                if not name or not name.strip():
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail="Name cannot be empty",
                    )

                new_name = name.strip()

                # Check if name is different from current name
                if new_name != model_session.name:
                    # Names are unique inside a project, not across the
                    # instance
                    same_project = (
                        ModelSession.project_id.is_(None)
                        if model_session.project_id is None
                        else ModelSession.project_id == model_session.project_id
                    )
                    exists = db.execute(
                        select(ModelSession.id).where(
                            ModelSession.name == new_name,
                            ModelSession.id != model_session_id,
                            same_project,
                        )
                    ).scalar()
                    if exists:
                        raise HTTPException(
                            status_code=status.HTTP_409_CONFLICT,
                            detail="Model session name already exists",
                        )
                    setattr(model_session, "name", new_name)

            if dataset_id:
                _check_new_dataset(db, user, model_session, dataset_id)
                setattr(model_session, "dataset_id", dataset_id)
            if task_name:
                setattr(model_session, "task_name", task_name)

            if dataset_id or task_name or name:
                db.commit()
                db.refresh(model_session)
                return model_session
            else:
                raise HTTPException(
                    status_code=status.HTTP_304_NOT_MODIFIED,
                    detail="Record not modified",
                )
        except HTTPException:
            raise
        except exc.IntegrityError as e:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Model session name already exists",
            ) from e
        except exc.SQLAlchemyError as e:
            db.rollback()
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e
