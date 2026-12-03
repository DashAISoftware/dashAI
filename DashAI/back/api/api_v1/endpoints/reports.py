"""REST endpoints for evaluation reports."""

import logging
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, status
from fastapi.exceptions import HTTPException
from kink import di, inject
from sqlalchemy import exc, select

from DashAI.back.api.api_v1.endpoints.runs import check_run_access
from DashAI.back.api.api_v1.schemas.reports_params import ReportParams
from DashAI.back.auth.dependencies import get_current_user, get_user_permissions
from DashAI.back.core.artifacts import (
    PlotOverrideBody,
    apply_plot_overrides,
    normalize_artifacts,
)
from DashAI.back.dependencies.database.models import Report, Run, User

if TYPE_CHECKING:
    from sqlalchemy.orm import sessionmaker

logging.basicConfig(level=logging.DEBUG)
log = logging.getLogger(__name__)

router = APIRouter()


def report_permission(permission: str):
    """Build a dependency that checks ``permission`` on the path's report.

    A report belongs to a run, whose model session gives the project. Usage:
    ``dependencies=[Depends(report_permission("models.read"))]``.
    """

    def dependency(
        report_id: int,
        user: User = Depends(get_current_user),
        session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
    ) -> User:
        with session_factory() as db:
            report = db.get(Report, report_id)
            if report is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Report not found",
                )
            check_run_access(db, user, report.run_id, permission, "Report")
        return user

    return dependency


@router.get("/")
@inject
async def get_reports(
    run_id: int = None,
    user: User = Depends(get_current_user),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Return the reports stored for a run.

    It needs ``models.read`` in the run's project. Without ``run_id`` the
    reports of every project are listed, so only administrators may.

    Parameters
    ----------
    run_id : int, optional
        Run whose reports are requested. All reports when omitted.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy
        session.

    Returns
    -------
    List[Report]
        The matching report rows.

    Raises
    ------
    HTTPException
        If the database cannot be read.
    """
    with session_factory() as db:
        try:
            statement = select(Report)
            if run_id is not None:
                check_run_access(db, user, run_id, "models.read")
                statement = statement.where(Report.run_id == run_id)
            elif "projects.oversee" not in get_user_permissions(user):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You do not have permission to perform this action",
                )
            return db.scalars(statement).all()
        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e


@router.get(
    "/{report_id}/artifacts",
    dependencies=[Depends(report_permission("models.read"))],
)
@inject
async def get_report_artifacts(
    report_id: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Return the computed artifacts of a report.

    Parameters
    ----------
    report_id : int
        Id of the report whose artifacts are requested.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy
        session.

    Returns
    -------
    List[dict]
        Artifact wire dicts, empty when the report has not run yet.

    Raises
    ------
    HTTPException
        If the report does not exist or its file cannot be read.
    """
    import pickle

    with session_factory() as db:
        try:
            report = db.get(Report, report_id)
        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e

        if not report:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Report not found",
            )

        if not report.artifacts_path:
            return []

        try:
            with open(report.artifacts_path, "rb") as file:
                stored = pickle.load(file)
        except OSError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Report artifacts file not found",
            ) from e

        plot_overrides = report.plot_overrides

    # Re-normalized on read for the same reason the explainer plot endpoints
    # do it: artifacts pickled by an older version still come back current.
    # Overrides are applied last so a user's saved edits win over the computed
    # figure and survive a reload.
    return apply_plot_overrides(normalize_artifacts(stored), plot_overrides)


@router.post("/", status_code=status.HTTP_201_CREATED)
@inject
async def upload_report(
    params: ReportParams,
    user: User = Depends(get_current_user),
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Create a report row for a run.

    Parameters
    ----------
    params : ReportParams
        Run id, report component name and parameters.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy
        session.

    Returns
    -------
    Report
        The created row.

    Raises
    ------
    HTTPException
        If the run does not exist or the row cannot be stored.
    """
    with session_factory() as db:
        try:
            run: Run = db.get(Run, params.run_id)
            if not run:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Run not found"
                )

            # Computing a report runs the model
            check_run_access(db, user, params.run_id, "models.execute")
            report = Report(
                run_id=params.run_id,
                report_name=params.report_name,
                parameters=params.parameters,
            )
            db.add(report)
            db.commit()
            db.refresh(report)
            return report

        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e


@router.put(
    "/{report_id}/override",
    dependencies=[Depends(report_permission("models.write"))],
)
@inject
async def save_plot_override(
    report_id: int,
    body: PlotOverrideBody,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Persist an edited plotly figure for one artifact of a report.

    Parameters
    ----------
    report_id : int
        Id of the report whose plot is being edited.
    body : PlotOverrideBody
        The artifact index and the edited plotly figure.
    session_factory : Callable[..., ContextManager[Session]]
        Factory yielding a SQLAlchemy session.

    Returns
    -------
    dict
        ``{"status": "ok"}`` on success.

    Raises
    ------
    HTTPException
        If the report does not exist.
    """
    import json

    with session_factory() as db:
        report = db.get(Report, report_id)
        if report is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Report not found"
            )
        overrides = dict(report.plot_overrides or {})
        figure = body.figure
        overrides[str(body.index)] = (
            figure if isinstance(figure, str) else json.dumps(figure)
        )
        report.plot_overrides = overrides
        db.commit()
    return {"status": "ok"}


@router.delete(
    "/{report_id}/override/{index}",
    dependencies=[Depends(report_permission("models.write"))],
)
@inject
async def delete_plot_override(
    report_id: int,
    index: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Remove a stored plot override, reverting to the computed figure.

    Parameters
    ----------
    report_id : int
        Id of the report.
    index : int
        Artifact index whose override is removed.
    session_factory : Callable[..., ContextManager[Session]]
        Factory yielding a SQLAlchemy session.

    Returns
    -------
    dict
        ``{"status": "ok"}``.

    Raises
    ------
    HTTPException
        If the report does not exist.
    """
    with session_factory() as db:
        report = db.get(Report, report_id)
        if report is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Report not found"
            )
        overrides = dict(report.plot_overrides or {})
        overrides.pop(str(index), None)
        report.plot_overrides = overrides or None
        db.commit()
    return {"status": "ok"}


@router.delete(
    "/{report_id}",
    dependencies=[Depends(report_permission("models.delete"))],
)
@inject
async def delete_report(
    report_id: int,
    session_factory: "sessionmaker" = Depends(lambda: di["session_factory"]),
):
    """Delete a report and its stored artifacts.

    Parameters
    ----------
    report_id : int
        Id of the report to delete.
    session_factory : Callable[..., ContextManager[Session]]
        A factory that creates a context manager that handles a SQLAlchemy
        session.

    Raises
    ------
    HTTPException
        If the report does not exist or the deletion fails.
    """
    import os

    with session_factory() as db:
        try:
            report = db.get(Report, report_id)
            if not report:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Report not found",
                )

            if report.artifacts_path and os.path.exists(report.artifacts_path):
                os.remove(report.artifacts_path)

            db.delete(report)
            db.commit()

        except exc.SQLAlchemyError as e:
            log.exception(e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal database error",
            ) from e
