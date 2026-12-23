"""Build a ``.dashai`` file from a model session.

The file is a zip with the session recipe and metrics as readable JSON, the
dataset as DashAI stores it and, when asked for, the trained models and the
fitted preprocessing. IDs and absolute paths stay out: importing assigns new
ones, so the recipe can be read and retrained by any later DashAI even when a
pickled model no longer opens.
"""

import hashlib
import json
import re
import tempfile
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from DashAI.back.core.stored_paths import (
    copy_stored_entry,
    copy_stored_tree,
    is_stored_directory,
    is_stored_path,
)
from DashAI.back.model_package.export import _zip_directory
from DashAI.back.model_package.manifest import (
    MANIFEST_ENTRY,
    ModelPackageError,
    current_versions,
    plugin_distributions,
)

if TYPE_CHECKING:
    from sqlalchemy.orm import sessionmaker

SESSION_EXTENSION = ".dashai"
# 2 stores the session's columns by role. Format 1, from before roles, stored
# ``FORMAT_1_COLUMN_FIELDS`` instead; the importer still reads it.
# 3 lets a metric row have no value, with ``unavailable_reason`` saying why. A
# DashAI that reads format 2 would refuse the null at the database instead of
# the file, so the version moves; formats 1 and 2 still import. A run of 3 may
# also carry its backtest forecasts (``forecasts_entry``); a package without
# the key, or with it null, imports the run without them. It may also carry
# its saved plots and their edits (``run_plots``); a package without the key
# imports its HPO plots from the legacy ``plots`` entries, which every
# package keeps writing so older installs still read them.
SESSION_FORMAT_VERSION = 3
KIND_SESSION = "session"
SESSION_ENTRY = "session.json"
# Holds data.arrow and splits.json, like "<dataset>/dataset" on disk.
DATASET_ENTRY = "dataset"
PREPROCESSING_ENTRY = "preprocessing"
RUNS_ENTRY = "runs"
CONTENTS = ["dataset", "session", "runs", "metrics"]
PLOT_FIELDS = (
    "plot_history_path",
    "plot_slice_path",
    "plot_contour_path",
    "plot_importance_path",
)
SESSION_FIELDS = (
    "name",
    "task_name",
    "column_roles",
    "splits",
    "evaluation_strategy",
    "preprocessing",
    "train_metrics",
    "validation_metrics",
    "test_metrics",
)
FORMAT_1_COLUMN_FIELDS = ("input_columns", "output_columns", "input_column_refs")
RUN_FIELDS = (
    "name",
    "description",
    "model_name",
    "parameters",
    "optimizer_name",
    "optimizer_parameters",
    "nested",
    "goal_metric",
    "split_indexes",
    "artifacts",
)
# Run fields a file may leave out: written since format 3 had shipped, so a
# file without them still imports, as NULL.
# Session fields a file may leave out, for the same reason: a file written
# before strategy options existed imports with them NULL, as a session
# created then is stored.
OPTIONAL_SESSION_FIELDS = ("strategy_params",)
OPTIONAL_RUN_FIELDS = ("exogenous", "resolved_parameters", "strategy_params")
# Encoders whose stored steps meant sklearn's "error" when they left
# ``handle_unknown`` out, before sessions treated a category unseen in fit by
# default. A file always says which one a step uses (``with_session_params``),
# so importing a step without it reads it as one written before the change.
# The label encoder is not here: an old one encodes an unseen label as -1, as
# its pickles do.
UNKNOWN_HANDLING_ENCODERS = ("OneHotEncoder", "OrdinalEncoder")


def with_unknown_handling(
    preprocessing: Optional[Dict[str, Any]], value_for: Any
) -> Optional[Dict[str, Any]]:
    """A copy of the steps with ``handle_unknown`` written into the encoders.

    Only the encoder steps that leave it out are filled, with
    ``value_for(converter_name)``. ``steps`` and ``params`` may be null, as an
    imported file stores them; they mean no steps and no params.
    """
    if not preprocessing:
        return preprocessing
    steps = []
    for step in preprocessing.get("steps") or []:
        params = dict(step.get("params") or {})
        if (
            step.get("converter") in UNKNOWN_HANDLING_ENCODERS
            and "handle_unknown" not in params
        ):
            params["handle_unknown"] = value_for(step["converter"])
            step = {**step, "params": params}
        steps.append(step)
    return {**preprocessing, "steps": steps}


def with_session_params(
    preprocessing: Optional[Dict[str, Any]], component_registry: Any
) -> Optional[Dict[str, Any]]:
    """A copy of the steps with the session defaults they leave out written in.

    A step runs with its converter's ``session_params``, so the file writes
    them down: it then runs the same wherever it is imported, whatever the
    session defaults are there. A converter that is not registered is left
    as it is. ``steps`` and ``params`` may be null, as an imported file
    stores them; they mean no steps and no params.
    """
    if not preprocessing:
        return preprocessing
    steps = []
    for step in preprocessing.get("steps") or []:
        converter = step.get("converter")
        if isinstance(converter, str) and converter in component_registry:
            params = step.get("params") or {}
            filled = component_registry[converter]["class"].session_params(params)
            if filled != params:
                step = {**step, "params": filled}
        steps.append(step)
    return {**preprocessing, "steps": steps}


class SessionNotFoundError(ModelPackageError):
    """The session to export does not exist."""


class SessionNotExportableError(ModelPackageError):
    """The chosen runs cannot be exported from this session."""


def session_filename(session_name: str) -> str:
    """Turn a session name into a safe file name with the session extension."""
    base = re.sub(r"[^A-Za-z0-9_-]+", "_", session_name or "").strip("_")
    return f"{base or 'session'}{SESSION_EXTENSION}"


def _in_progress(run) -> bool:
    from DashAI.back.core.enums.status import RunStatus

    return run.status in (RunStatus.DELIVERED, RunStatus.STARTED)


def _finished(run) -> bool:
    from DashAI.back.core.enums.status import RunStatus

    return run.status == RunStatus.FINISHED


def _has_model_file(run) -> bool:
    return is_stored_path(run.run_path)


def _forecasts_path(run) -> Optional[Path]:
    """The run's backtest forecasts, if it saved any.

    Named after the run's id rather than stored on the row, so the package
    carries the file under its own entry and the import names it after the
    id the run gets there.
    """
    from kink import di

    from DashAI.back.units.forecast_scope import forecasts_file

    path = forecasts_file(di["config"]["RUNS_PATH"], str(run.id))
    return path if path.is_file() else None


def _size(path: Optional[str]) -> int:
    if not path or not Path(path).exists():
        return 0
    path = Path(path)
    if path.is_file():
        return path.stat().st_size
    return sum(item.stat().st_size for item in path.rglob("*") if item.is_file())


def _iso(value: Optional[datetime]) -> Optional[str]:
    return value.isoformat() if value else None


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _copy(source: Path, target: Path) -> None:
    """Copy a file or a folder (HuggingFace models save folders)."""
    target.parent.mkdir(parents=True, exist_ok=True)
    copy_stored_entry(source, target)


def _metric_row(metric) -> Dict[str, Any]:
    return {
        "split": metric.split.name,
        "level": metric.level.name,
        "name": metric.name,
        "value": metric.value,
        "unavailable_reason": metric.unavailable_reason,
        "std_value": metric.std_value,
        "step": metric.step,
        "fold_index": metric.fold_index,
        "inner_fold_index": metric.inner_fold_index,
        "timestamp": _iso(metric.timestamp),
    }


def legacy_hpo_fields(count: int) -> tuple:
    """The legacy ``plots`` keys of a search that produced ``count`` plots.

    The optimizer lists history, slice, contour and importance, and skips the
    contour plot when fewer than two searched parameters are numeric, so the
    count says which plots are there.

    Parameters
    ----------
    count : int
        How many plots the search saved.

    Returns
    -------
    tuple of str
        The ``PLOT_FIELDS`` names of those plots, in order.
    """
    history, slice_, contour, importance = PLOT_FIELDS
    if count == 2:
        return (history, slice_)
    if count == 3:
        return (history, slice_, importance)
    return PLOT_FIELDS[:count]


def _legacy_plots(path: Path, staging: Path, run_dir: str) -> Dict[str, str]:
    """Write a run's HPO plots one pickle per plot, as format 3 first did.

    A DashAI that predates ``run_plots`` reads only these, one figure per
    file, so a plot saved as a group goes as its first figure. Each holds
    plain data only, which this DashAI reads back without loading any class.

    Returns
    -------
    dict
        The legacy ``plots`` entry: field name to its path in the package.
    """
    import pickle

    from DashAI.back.core.run_plots import read_run_plot_file

    leaves = [
        item["groups"][0]["artifacts"][0] if item.get("type") == "grouped" else item
        for item in read_run_plot_file(path)
    ]
    plots = {}
    for field, leaf in zip(legacy_hpo_fields(len(leaves)), leaves, strict=False):
        plots[field] = f"{run_dir}/{field}.pickle"
        target = staging / plots[field]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(pickle.dumps(leaf))
    return plots


def export_preview(session_id: int, session_factory: "sessionmaker") -> Dict[str, Any]:
    """What the export dialog shows: runs, what each can carry, and sizes.

    Raises
    ------
    SessionNotFoundError
        If the session does not exist.
    """
    from DashAI.back.core.enums.metrics import LevelEnum, SplitEnum
    from DashAI.back.dependencies.database.models import (
        Dataset,
        Metric,
        ModelSession,
        Run,
    )

    with session_factory() as db:
        session = db.get(ModelSession, session_id)
        if session is None:
            raise SessionNotFoundError(f"Session {session_id} does not exist.")
        dataset = db.get(Dataset, session.dataset_id)
        dataset_size = _size(str(Path(dataset.file_path) / DATASET_ENTRY))
        models_size = _size(session.preprocessing_artifacts_path)

        runs = []
        for run in db.query(Run).filter(Run.model_session_id == session_id):
            with_model = _finished(run) and _has_model_file(run)
            goal = (
                db.query(Metric)
                .filter(
                    Metric.run_id == run.id,
                    Metric.name == run.goal_metric,
                    Metric.level == LevelEnum.LAST,
                    Metric.split == SplitEnum.TEST,
                )
                .first()
            )
            if with_model:
                forecasts = _forecasts_path(run)
                models_size += (
                    _size(run.run_path)
                    + sum(_size(plot.artifacts_path) for plot in run.plots)
                    + _size(str(forecasts) if forecasts else None)
                )
            runs.append(
                {
                    "id": run.id,
                    "name": run.name,
                    "status": run.status.name,
                    "goal_metric": run.goal_metric,
                    "goal_metric_value": goal.value if goal else None,
                    "in_progress": _in_progress(run),
                    "with_model": with_model,
                    "missing_model_file": _finished(run) and not _has_model_file(run),
                }
            )

        return {
            "session_name": session.name,
            "dataset_name": dataset.name,
            "runs": runs,
            "size_bytes": {
                "with_models": dataset_size + models_size,
                "recipe_only": dataset_size,
            },
        }


def build_session_package(
    session_id: int,
    run_ids: List[int],
    include_trained_models: bool,
    destination: Path,
    session_factory: "sessionmaker",
    component_registry: Any,
) -> Dict[str, Any]:
    """Write a ``.dashai`` file for a session and the chosen runs.

    A chosen run carries its model, plots and metrics only when trained models
    are included, it finished and its model file is still on disk; otherwise
    it travels as a recipe and imports as never trained.

    Returns
    -------
    dict
        The manifest written into the file.

    Raises
    ------
    SessionNotFoundError
        If the session does not exist.
    SessionNotExportableError
        If no run is chosen, a chosen run belongs to another session or is
        still training, or the session's dataset has no stored files.
    """
    from DashAI.back.core.run_plots import read_run_plot_file, write_run_plot_file
    from DashAI.back.dependencies.database.models import (
        Dataset,
        Metric,
        ModelSession,
        Run,
    )

    with session_factory() as db:
        session = db.get(ModelSession, session_id)
        if session is None:
            raise SessionNotFoundError(f"Session {session_id} does not exist.")
        if not run_ids:
            raise SessionNotExportableError("Choose at least one run to export.")
        runs = []
        for run_id in run_ids:
            run = db.get(Run, run_id)
            if run is None or run.model_session_id != session_id:
                raise SessionNotExportableError(
                    f"Run {run_id} does not belong to this session."
                )
            if _in_progress(run):
                raise SessionNotExportableError(
                    f"Run '{run.name}' is still training. Wait until it finishes."
                )
            runs.append(run)

        dataset = db.get(Dataset, session.dataset_id)
        dataset_dir = Path(dataset.file_path or "") / DATASET_ENTRY
        if not is_stored_directory(dataset_dir):
            raise SessionNotExportableError(
                f"The dataset '{dataset.name}' of this session has no stored files."
            )
        artifacts_path = session.preprocessing_artifacts_path
        recipe_session = {
            field: getattr(session, field)
            for field in (*SESSION_FIELDS, *OPTIONAL_SESSION_FIELDS)
        }
        # A step left without a session default runs with it, and the file
        # writes it down: importing reads an encoder without handle_unknown
        # as one from before that default changed.
        recipe_session["preprocessing"] = with_session_params(
            recipe_session["preprocessing"], component_registry
        )
        recipe_dataset = {
            "name": dataset.name,
            "total_rows": dataset.total_rows,
            "total_columns": dataset.total_columns,
        }
        exported_runs = []
        for run in runs:
            with_model = (
                include_trained_models and _finished(run) and _has_model_file(run)
            )
            metrics = (
                [
                    _metric_row(metric)
                    for metric in db.query(Metric).filter(Metric.run_id == run.id)
                ]
                if with_model
                else []
            )
            exported_runs.append(
                {
                    "recipe": {
                        field: getattr(run, field)
                        for field in (*RUN_FIELDS, *OPTIONAL_RUN_FIELDS)
                    },
                    "with_model": with_model,
                    "run_path": run.run_path,
                    "run_plots": [
                        {
                            "view": plot.view,
                            "path": plot.artifacts_path,
                            "plot_overrides": plot.plot_overrides,
                        }
                        for plot in run.plots
                    ],
                    "forecasts": _forecasts_path(run) if with_model else None,
                    "created": _iso(run.created),
                    "start_time": _iso(run.start_time),
                    "end_time": _iso(run.end_time),
                    "metrics": metrics,
                }
            )

    steps = (recipe_session["preprocessing"] or {}).get("steps") or []
    provider_classes = [component_registry[recipe_session["task_name"]]["class"]]
    provider_classes += [
        component_registry[run["recipe"]["model_name"]]["class"]
        for run in exported_runs
    ]
    provider_classes += [
        component_registry[step["converter"]]["class"] for step in steps
    ]

    with tempfile.TemporaryDirectory(prefix="dashai-session-") as staging_dir:
        staging = Path(staging_dir)
        copy_stored_tree(dataset_dir, staging / DATASET_ENTRY)
        if include_trained_models and is_stored_directory(artifacts_path):
            copy_stored_tree(artifacts_path, staging / PREPROCESSING_ENTRY)

        recipe_runs = []
        for index, run in enumerate(exported_runs):
            entry = {
                **run["recipe"],
                "status": "FINISHED" if run["with_model"] else "NOT_STARTED",
                "created": run["created"],
                "start_time": run["start_time"] if run["with_model"] else None,
                "end_time": run["end_time"] if run["with_model"] else None,
                "model_entry": None,
                "plots": {},
                "run_plots": [],
                "forecasts_entry": None,
                "metrics": run["metrics"],
            }
            if run["with_model"]:
                run_dir = f"{RUNS_ENTRY}/{index}"
                entry["model_entry"] = f"{run_dir}/model"
                _copy(Path(run["run_path"]), staging / entry["model_entry"])
                for plot in run["run_plots"]:
                    if not Path(plot["path"]).is_file():
                        continue
                    artifacts_entry = f"{run_dir}/{plot['view']}_plots.json"
                    target = staging / artifacts_entry
                    target.parent.mkdir(parents=True, exist_ok=True)
                    write_run_plot_file(target, read_run_plot_file(plot["path"]))
                    entry["run_plots"].append(
                        {
                            "view": plot["view"],
                            "artifacts_entry": artifacts_entry,
                            "plot_overrides": plot["plot_overrides"],
                        }
                    )
                    if plot["view"] == "hyperparameter":
                        entry["plots"] = _legacy_plots(
                            Path(plot["path"]), staging, run_dir
                        )
                if run["forecasts"]:
                    entry["forecasts_entry"] = f"{run_dir}/forecasts.json"
                    _copy(run["forecasts"], staging / entry["forecasts_entry"])
            recipe_runs.append(entry)

        recipe = {
            "session": recipe_session,
            "dataset": recipe_dataset,
            "runs": recipe_runs,
        }
        (staging / SESSION_ENTRY).write_text(json.dumps(recipe, indent=2))

        manifest = {
            "format_version": SESSION_FORMAT_VERSION,
            "kind": KIND_SESSION,
            "versions": current_versions(),
            "plugins": plugin_distributions(provider_classes),
            "contents": CONTENTS,
            "dataset_hash": _sha256(staging / DATASET_ENTRY / "data.arrow"),
            "includes_trained_models": include_trained_models,
            "info": {
                "session_name": recipe_session["name"],
                "dataset_name": recipe_dataset["name"],
                "exported_at": datetime.now().isoformat(),
                "run_count": len(recipe_runs),
            },
        }
        (staging / MANIFEST_ENTRY).write_text(json.dumps(manifest, indent=2))
        _zip_directory(staging, Path(destination))

    return manifest
