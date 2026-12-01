"""Who may enqueue each job type, following its kwargs up to a project.

Every job the app enqueues works on something stored in the database (a run,
a notebook, a dataset). Its kwargs name that object, which leads to a dataset
and through it to a project, where the user needs a permission. Objects in a
project the user cannot enter look missing (404); a role without the
permission answers 403.

Chains that end at a universal dataset (no project) are open to every user
for now: model sessions and notebooks take their project from their dataset,
so the ones built on universal data belong to no project. Giving them a
project of their own closes this. Jobs without a chain yet (``None`` below)
only need a session.
"""

from typing import Callable, Dict, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from DashAI.back.auth.dependencies import get_user_permissions, resolve_project_access
from DashAI.back.dependencies.database.models import (
    Converter,
    Dataset,
    Explorer,
    GlobalExplainer,
    LocalExplainer,
    ModelSession,
    Notebook,
    Prediction,
    Report,
    Run,
    User,
)


def _not_found(what: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND, detail=f"{what} not found"
    )


def _forbidden() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to perform this action",
    )


def _id(kwargs: dict, key: str) -> int:
    value = kwargs.get(key)
    # bool is an int in Python, but never an id
    if not isinstance(value, int) or isinstance(value, bool):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"{key} must be an integer",
        )
    return value


def _get(db: Session, model, object_id: int, what: str):
    obj = db.get(model, object_id)
    if obj is None:
        raise _not_found(what)
    return obj


def _require(
    db: Session, user: User, project_id: Optional[int], permission: str, what: str
) -> None:
    """Check ``permission`` in the project; universal (None) lets through."""
    if project_id is None:
        return
    access = resolve_project_access(db, user, project_id)
    if access is None:
        raise _not_found(what)
    if permission not in access.permissions:
        raise _forbidden()


def _run_dataset(db: Session, run_id: int, what: str) -> Dataset:
    """The dataset a run was trained on, which holds the run's project."""
    run = _get(db, Run, run_id, what)
    model_session = _get(db, ModelSession, run.model_session_id, what)
    return _get(db, Dataset, model_session.dataset_id, what)


def _notebook_project(db: Session, notebook_id: int, what: str) -> Optional[int]:
    notebook = _get(db, Notebook, notebook_id, what)
    return _get(db, Dataset, notebook.dataset_id, what).project_id


def _check_run(db: Session, user: User, run_id: int, what: str) -> Optional[int]:
    """Check ``models.execute`` on the run's project and return that project."""
    project_id = _run_dataset(db, run_id, what).project_id
    _require(db, user, project_id, "models.execute", what)
    return project_id


def _check_input_dataset(
    db: Session, user: User, dataset_id: int, run_project_id: Optional[int]
) -> None:
    """A dataset to predict or explain on: readable and in the run's project.

    Universal datasets may be used from any project. A dataset of another
    project may not, so its data does not reach the run's project.
    """
    dataset = _get(db, Dataset, dataset_id, "Dataset")
    if dataset.project_id is None:
        return
    _require(db, user, dataset.project_id, "datasets.read", "Dataset")
    if dataset.project_id != run_project_id:
        raise _forbidden()


def _model_job(db: Session, user: User, kwargs: dict) -> None:
    _check_run(db, user, _id(kwargs, "run_id"), "Run")


def _report_job(db: Session, user: User, kwargs: dict) -> None:
    report = _get(db, Report, _id(kwargs, "report_id"), "Report")
    _check_run(db, user, report.run_id, "Report")


def _predict_job(db: Session, user: User, kwargs: dict) -> None:
    prediction = _get(db, Prediction, _id(kwargs, "prediction_id"), "Prediction")
    project_id = _check_run(db, user, prediction.run_id, "Prediction")
    if prediction.dataset_id is not None:
        _check_input_dataset(db, user, prediction.dataset_id, project_id)


def _explainer_job(db: Session, user: User, kwargs: dict) -> None:
    scope = kwargs.get("explainer_scope")
    if scope not in ("global", "local"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="explainer_scope must be 'global' or 'local'",
        )
    model = GlobalExplainer if scope == "global" else LocalExplainer
    explainer = _get(db, model, _id(kwargs, "explainer_id"), "Explainer")
    project_id = _check_run(db, user, explainer.run_id, "Explainer")
    if scope == "local":
        _check_input_dataset(db, user, explainer.dataset_id, project_id)


def _explorer_job(db: Session, user: User, kwargs: dict) -> None:
    explorer = _get(db, Explorer, _id(kwargs, "explorer_id"), "Explorer")
    project_id = _notebook_project(db, explorer.notebook_id, "Explorer")
    _require(db, user, project_id, "notebooks.write", "Explorer")


def _converter_job(db: Session, user: User, kwargs: dict) -> None:
    converter = _get(db, Converter, _id(kwargs, "converter_id"), "Converter")
    project_id = _notebook_project(db, converter.notebook_id, "Converter")
    _require(db, user, project_id, "notebooks.write", "Converter")


def _dataset_job(db: Session, user: User, kwargs: dict) -> None:
    """Writing a dataset; from a notebook, also reading the notebook.

    Universal datasets are changed only by administrators. A dataset made
    from a notebook stays in the notebook's project; a notebook on universal
    data may be saved in any project.
    """
    dataset = _get(db, Dataset, _id(kwargs, "dataset_id"), "Dataset")
    if dataset.project_id is None:
        if "projects.oversee" not in get_user_permissions(user):
            raise _forbidden()
    else:
        _require(db, user, dataset.project_id, "datasets.write", "Dataset")

    if kwargs.get("notebook_id") is None:
        return
    notebook_project_id = _notebook_project(db, _id(kwargs, "notebook_id"), "Notebook")
    if notebook_project_id is None:
        return
    _require(db, user, notebook_project_id, "notebooks.read", "Notebook")
    if dataset.project_id != notebook_project_id:
        raise _forbidden()


JobCheck = Callable[[Session, User, dict], None]

# The jobs the frontend enqueues, each with the check it needs. Any other
# component of the registry is refused: the registry also holds every other
# component (models, splitters, units) and internal jobs such as
# ComponentDownloadJob, which must not be started from outside
JOB_CHECKS: Dict[str, Optional[JobCheck]] = {
    "ConverterJob": _converter_job,
    "DatasetJob": _dataset_job,
    "ExplainerJob": _explainer_job,
    "ExplorerJob": _explorer_job,
    "ModelJob": _model_job,
    "PredictJob": _predict_job,
    "ReportJob": _report_job,
    # Generative sessions, pipelines and datafiles have no project yet
    "DatafileJob": None,
    "GenerativeJob": None,
    "PipelineJob": None,
}

ALLOWED_JOB_TYPES = frozenset(JOB_CHECKS)


def check_job_access(db: Session, user: User, job_type: str, kwargs: dict) -> None:
    """Answer 404, 403 or 422 unless the user may enqueue this job.

    Parameters
    ----------
    db : Session
        Open database session.
    user : User
        The user enqueuing the job.
    job_type : str
        One of ``ALLOWED_JOB_TYPES``.
    kwargs : dict
        The job's kwargs, which name the object it works on.
    """
    check = JOB_CHECKS[job_type]
    if check is not None:
        check(db, user, kwargs)
