"""Who may enqueue each job type, following its kwargs up to a project.

Every job the app enqueues works on something stored in the database (a run,
a notebook, a dataset). Its kwargs name that object, which leads to the model
session, notebook or dataset that holds its project, where the user needs a
permission. Objects in a project the user cannot enter look missing (404); a
role without the permission answers 403.

Objects without a project are administrators' only: sessions and notebooks
that predate projects, and universal datasets when written. Datafiles have no
project but an owner, the user who downloaded them. Pipelines have no
project yet, so running one needs the instance permission ``pipelines.manage``.
"""

from typing import Callable, Dict, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from DashAI.back.auth.dependencies import (
    check_datafile_access,
    check_input_dataset,
    check_project_permission,
    get_user_permissions,
)
from DashAI.back.dependencies.database.models import (
    Converter,
    Dataset,
    Explorer,
    GenerativeProcess,
    GenerativeSession,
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


def _run_project(db: Session, run_id: int, what: str) -> Optional[int]:
    """The project of a run, which is its model session's."""
    run = _get(db, Run, run_id, what)
    return _get(db, ModelSession, run.model_session_id, what).project_id


def _notebook_project(db: Session, notebook_id: int, what: str) -> Optional[int]:
    return _get(db, Notebook, notebook_id, what).project_id


def _check_run(db: Session, user: User, run_id: int, what: str) -> Optional[int]:
    """Check ``models.execute`` on the run's project and return that project."""
    project_id = _run_project(db, run_id, what)
    check_project_permission(db, user, project_id, "models.execute", what)
    return project_id


def _model_job(db: Session, user: User, kwargs: dict) -> None:
    _check_run(db, user, _id(kwargs, "run_id"), "Run")


def _report_job(db: Session, user: User, kwargs: dict) -> None:
    report = _get(db, Report, _id(kwargs, "report_id"), "Report")
    _check_run(db, user, report.run_id, "Report")


def _predict_job(db: Session, user: User, kwargs: dict) -> None:
    prediction = _get(db, Prediction, _id(kwargs, "prediction_id"), "Prediction")
    project_id = _check_run(db, user, prediction.run_id, "Prediction")
    if prediction.dataset_id is not None:
        check_input_dataset(db, user, prediction.dataset_id, project_id)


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
        check_input_dataset(db, user, explainer.dataset_id, project_id)


def _explorer_job(db: Session, user: User, kwargs: dict) -> None:
    explorer = _get(db, Explorer, _id(kwargs, "explorer_id"), "Explorer")
    project_id = _notebook_project(db, explorer.notebook_id, "Explorer")
    check_project_permission(db, user, project_id, "notebooks.write", "Explorer")


def _converter_job(db: Session, user: User, kwargs: dict) -> None:
    converter = _get(db, Converter, _id(kwargs, "converter_id"), "Converter")
    project_id = _notebook_project(db, converter.notebook_id, "Converter")
    check_project_permission(db, user, project_id, "notebooks.write", "Converter")


def _generative_job(db: Session, user: User, kwargs: dict) -> None:
    """Answering a message, RAG included, of a generative session."""
    what = "Generative process"
    process = _get(db, GenerativeProcess, _id(kwargs, "generative_process_id"), what)
    session = _get(db, GenerativeSession, process.session_id, what)
    check_project_permission(db, user, session.project_id, "generative.execute", what)


def _datafile_job(db: Session, user: User, kwargs: dict) -> None:
    """Downloading into a datafile of the user.

    The job downloads what the kwargs name into the datafile's folder, so they
    must name what the datafile records.
    """
    datafile = check_datafile_access(db, user, _id(kwargs, "datafile_id"))
    if (kwargs.get("source_name"), kwargs.get("dataset_source_id")) != (
        datafile.source_name,
        datafile.dataset_id,
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="source_name and dataset_source_id must match the datafile",
        )


def _dataset_job(db: Session, user: User, kwargs: dict) -> None:
    """Writing a dataset; from a notebook, also reading the notebook.

    Universal datasets are changed only by administrators. A dataset made
    from a notebook stays in the notebook's project; one from a notebook
    without a project is up to the administrators, who alone reach it. A
    dataset imported from a datafile needs the datafile to be the user's.
    """
    dataset = _get(db, Dataset, _id(kwargs, "dataset_id"), "Dataset")
    check_project_permission(db, user, dataset.project_id, "datasets.write", "Dataset")

    params = kwargs.get("params")
    if isinstance(params, dict) and params.get("datafile_id") is not None:
        check_datafile_access(db, user, _id(params, "datafile_id"))

    if kwargs.get("notebook_id") is None:
        return
    notebook_project_id = _notebook_project(db, _id(kwargs, "notebook_id"), "Notebook")
    check_project_permission(
        db, user, notebook_project_id, "notebooks.read", "Notebook"
    )
    if notebook_project_id is not None and dataset.project_id != notebook_project_id:
        raise _forbidden()


def _pipeline_job(db: Session, user: User, kwargs: dict) -> None:
    if "pipelines.manage" not in get_user_permissions(user):
        raise _forbidden()


JobCheck = Callable[[Session, User, dict], None]

# The jobs the frontend enqueues, each with the check it needs. Any other
# component of the registry is refused: the registry also holds every other
# component (models, splitters, units) and internal jobs such as
# ComponentDownloadJob, which must not be started from outside
JOB_CHECKS: Dict[str, Optional[JobCheck]] = {
    "ConverterJob": _converter_job,
    "DatafileJob": _datafile_job,
    "DatasetJob": _dataset_job,
    "ExplainerJob": _explainer_job,
    "ExplorerJob": _explorer_job,
    "GenerativeJob": _generative_job,
    "ModelJob": _model_job,
    "PredictJob": _predict_job,
    "ReportJob": _report_job,
    "PipelineJob": _pipeline_job,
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
