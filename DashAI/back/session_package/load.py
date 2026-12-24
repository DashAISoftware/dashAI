"""Import a ``.dashai`` file as a new model session.

Importing checks the manifest and the recipe, copies files into the DashAI
folders and creates new rows. Saved plots are read as plain data only (JSON,
or a legacy pickle through a reader that refuses every class and function) and
written back as JSON, so a crafted plot file cannot run code. Trained models
and preprocessors are pickles by nature and run code when they are used, so
only files from a trusted source should be imported. Nothing that already
exists is changed: names that clash get a number, and a failure halfway
removes every row and file it created.
"""

import json
import logging
import os
import shutil
import tempfile
import uuid
import warnings
import zipfile
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Set, Union

from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.downloads.nested import missing_downloads
from DashAI.back.model_package.manifest import (
    MANIFEST_ENTRY,
    MissingComponentError,
    ModelPackageError,
    check_manifest,
)
from DashAI.back.models.scikit_learn.legacy_parameters import (
    normalize_legacy_parameters,
)
from DashAI.back.session_package.export import (
    CONTENTS,
    DATASET_ENTRY,
    FORMAT_1_COLUMN_FIELDS,
    KIND_SESSION,
    OPTIONAL_SESSION_FIELDS,
    PLOT_FIELDS,
    PREPROCESSING_ENTRY,
    RUN_FIELDS,
    SESSION_ENTRY,
    SESSION_FIELDS,
    SESSION_FORMAT_VERSION,
    with_unknown_handling,
)
from DashAI.back.units.forecast_scope import forecasts_file

if TYPE_CHECKING:
    from sqlalchemy.orm import sessionmaker

logger = logging.getLogger(__name__)

NOT_A_SESSION = "{path} is not a dashAI session file"


def _import_run_plots(
    entry: Dict[str, Any], workdir: Path, runs_dir: Path, key: str, created: list
) -> List[tuple]:
    """Read a run's saved plots out of the package, for its ``run_plot`` rows.

    A package with ``run_plots`` carries every view and its edits; an item
    whose file is not in the archive, whose view is not one of ``VIEWS`` or
    whose view came already is skipped. The view names the file written, so
    an unknown one is never trusted. A package without it carries
    only the legacy one-pickle-per-plot HPO entries, combined here into the
    ``hyperparameter`` view.

    Every plot file is read as plain data and written again as JSON, never
    copied as is, so what lands in the runs folder is always safe to open. A
    file that is not plain data is skipped with a warning.

    Returns
    -------
    list of tuple
        ``(view, path, plot_overrides)`` per view to insert.
    """
    from DashAI.back.core.run_plots import (
        VIEWS,
        UnsafePlotFileError,
        legacy_hpo_leaves,
        read_run_plot_file,
        run_plot_file,
        write_run_plot_file,
    )

    plots = []
    if entry.get("run_plots") is not None:
        seen = set()
        for item in entry["run_plots"]:
            source = workdir / item["artifacts_entry"]
            if item.get("view") not in VIEWS or item["view"] in seen:
                continue
            if not source.is_file():
                continue
            try:
                items = read_run_plot_file(source)
            except UnsafePlotFileError as error:
                logger.warning("Skipped the imported %s plots: %s", item["view"], error)
                continue
            seen.add(item["view"])
            target = run_plot_file(runs_dir, item["view"], key)
            created.append(target)
            write_run_plot_file(target, items)
            plots.append((item["view"], target, item.get("plot_overrides")))
        return plots

    legacy = entry.get("plots") or {}
    try:
        leaves = legacy_hpo_leaves(
            [str(workdir / legacy[field]) for field in PLOT_FIELDS if legacy.get(field)]
        )
    except UnsafePlotFileError as error:
        logger.warning("Skipped the imported hyperparameter plots: %s", error)
        leaves = []
    if leaves:
        target = run_plot_file(runs_dir, "hyperparameter", key)
        created.append(target)
        write_run_plot_file(target, leaves)
        plots.append(("hyperparameter", target, None))
    return plots


class UnsafePackageError(ModelPackageError):
    """An entry of the zip would be written outside the extraction folder."""

    code = "unsafe_file"


class UntrustedPackageError(ModelPackageError):
    """The file carries trained models and the user did not say they trust it."""

    code = "untrusted_package"


def carries_code(recipe: Dict[str, Any], workdir: Path) -> bool:
    """Whether importing the file brings in pickled objects that run code.

    Trained models and fitted preprocessing are saved as pickles (joblib,
    torch), which run code when they are loaded. A file that only carries the
    recipe, the dataset and plots brings in plain data only.
    """
    if any(entry.get("model_entry") for entry in recipe["runs"]):
        return True
    preprocessing = workdir / PREPROCESSING_ENTRY
    return preprocessing.is_dir() and any(preprocessing.iterdir())


def unique_name(base: str, taken: Set[str]) -> str:
    """``base`` when free, else ``base (n)`` with the smallest free n >= 2."""
    if base not in taken:
        return base
    number = 2
    while f"{base} ({number})" in taken:
        number += 1
    return f"{base} ({number})"


def safe_extract(archive: zipfile.ZipFile, target: Path) -> None:
    """Extract every entry, refusing the whole zip if one escapes ``target``.

    Raises
    ------
    UnsafePackageError
        If an entry is absolute or resolves outside ``target`` (zip slip).
    """
    root = target.resolve()
    for name in archive.namelist():
        destination = (root / name).resolve()
        if os.path.isabs(name) or not destination.is_relative_to(root):
            raise UnsafePackageError(
                f"The file has an entry outside its folder ({name!r}); "
                "it was not imported."
            )
    archive.extractall(root)


def _date(value: Optional[str]) -> Optional[datetime]:
    return datetime.fromisoformat(value) if value else None


def _copy_model(source: Path, target: Path) -> None:
    """Copy a model file or folder (HuggingFace models save folders)."""
    if source.is_dir():
        shutil.copytree(source, target)
    else:
        shutil.copy2(source, target)


def _read_package(path: Union[str, Path], workdir: Path):
    try:
        with zipfile.ZipFile(path) as archive:
            safe_extract(archive, workdir)
        manifest = json.loads((workdir / MANIFEST_ENTRY).read_text(encoding="utf-8"))
    except (
        zipfile.BadZipFile,
        FileNotFoundError,
        UnicodeDecodeError,
        json.JSONDecodeError,
    ) as e:
        raise ModelPackageError(NOT_A_SESSION.format(path=path)) from e
    if not isinstance(manifest, dict):
        raise ModelPackageError(NOT_A_SESSION.format(path=path))

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        check_manifest(manifest, KIND_SESSION, SESSION_FORMAT_VERSION)
    notes = [str(warning.message) for warning in caught]
    unknown = [part for part in manifest.get("contents", []) if part not in CONTENTS]
    if unknown:
        notes.append(
            "This file has parts this dashAI does not know and skipped: "
            + ", ".join(unknown)
        )

    try:
        recipe = json.loads((workdir / SESSION_ENTRY).read_text(encoding="utf-8"))
        session = recipe["session"]
        dataset = recipe["dataset"]
        runs = recipe["runs"]
        missing = [field for field in _session_fields(manifest) if field not in session]
        missing += [
            field
            for run in runs
            for field in (*RUN_FIELDS, "status", "model_entry")
            if field not in run
        ]
        if missing or "name" not in dataset:
            raise KeyError(missing)
    except (FileNotFoundError, json.JSONDecodeError, KeyError, TypeError) as e:
        raise ModelPackageError(NOT_A_SESSION.format(path=path)) from e
    if not (workdir / DATASET_ENTRY / "data.arrow").is_file():
        raise ModelPackageError(NOT_A_SESSION.format(path=path))
    return recipe, notes


def _session_fields(manifest: Dict[str, Any]) -> tuple:
    """The session fields a file of this format has to carry."""
    if manifest.get("format_version") == 1:
        return tuple(f for f in SESSION_FIELDS if f != "column_roles") + (
            FORMAT_1_COLUMN_FIELDS
        )
    return SESSION_FIELDS


def _column_roles(session: Dict[str, Any], component_registry: Any) -> Dict:
    """The column roles to store for the session a file describes.

    A file of format 1, written before roles existed, gives the columns as a
    model's inputs and outputs; the session's task reads them back as roles,
    the same translation the migration that introduced roles made.
    """
    from pydantic import TypeAdapter

    from DashAI.back.preprocessing.column_ref import ColumnRef
    from DashAI.back.tasks.session_roles import SessionColumnRoles

    if "column_roles" in session:
        return session["column_roles"]
    task = component_registry[session["task_name"]]["class"]()
    inputs = list(session["input_columns"] or [])
    outputs = list(session["output_columns"] or [])
    refs = session.get("input_column_refs")
    if refs is None:
        refs = [{"kind": "raw", "name": name} for name in inputs]
    adapter = TypeAdapter(List[ColumnRef])
    chosen = task.roles_from_io(
        adapter.validate_python(refs),
        adapter.validate_python([{"kind": "raw", "name": n} for n in outputs]),
    )
    return (
        SessionColumnRoles.from_refs(chosen)
        .with_columns(task.roles_from_io(inputs, outputs))
        .to_stored()
    )


def _check_derived_preprocessing(
    session: Dict[str, Any], column_roles: Dict, component_registry: Any
) -> None:
    """Refuse a session whose steps are not the ones its strategy's options give.

    For a strategy that derives the session's preprocessing from its options
    (the scaling of a full-dataset session), the options are the source of
    truth and the steps follow from them. A file whose two disagree, or one
    written before options existed that has steps, carries a fitted
    preprocessing no option stands for, so it is not imported.
    """
    from DashAI.back.evaluation.strategy_params import (
        StrategyParamsError,
        check_derived_preprocessing,
    )
    from DashAI.back.tasks.session_roles import SessionColumnRoles, session_task

    name = session["evaluation_strategy"]
    if name not in component_registry:
        return
    strategy_class = component_registry[name]["class"]
    if not getattr(strategy_class, "DERIVES_PREPROCESSING", False):
        return
    task = session_task(session["task_name"], component_registry)
    refs = SessionColumnRoles.from_stored(column_roles).refs()
    try:
        check_derived_preprocessing(
            strategy_class,
            session.get("strategy_params"),
            session["preprocessing"],
            list(task.io_columns(refs).inputs),
            component_registry,
        )
    except StrategyParamsError as e:
        raise ModelPackageError(str(e)) from e


def _check_components(recipe: Dict[str, Any], component_registry: Any) -> None:
    session = recipe["session"]
    steps = (session["preprocessing"] or {}).get("steps") or []
    needed = [session["task_name"]]
    needed += [run["model_name"] for run in recipe["runs"]]
    needed += [step["converter"] for step in steps]
    for name in needed:
        if name not in component_registry:
            raise MissingComponentError(
                f"This session needs '{name}', which this dashAI does not have. "
                "Install the plugin that provides it and try again.",
                component=name,
            )


def _display_name(component_registry: Any, name: str, language: str) -> str:
    display = component_registry[name].get("display_name")
    if isinstance(display, MultilingualString):
        return display.get(language)
    return display or name


def _missing_downloads(
    recipe: Dict[str, Any], component_registry: Any, language: str
) -> Dict[str, List[Dict[str, str]]]:
    """Models (and nested components) of the runs that are not downloaded.

    A trained run predicts from its own saved copy, so it only needs the
    download to retrain; an untrained run needs it before anything else.
    A component missing for both kinds is listed only as untrained.
    """
    missing: Dict[str, List[str]] = {"trained": [], "untrained": []}
    for entry in recipe["runs"]:
        names = [entry["model_name"]]
        names += [
            m["name"]
            for m in missing_downloads(entry["parameters"] or {}, component_registry)
        ]
        kind = "trained" if entry["model_entry"] else "untrained"
        for name in names:
            component_class = component_registry[name]["class"]
            if not getattr(component_class, "REQUIRES_DOWNLOAD", False):
                continue
            if component_registry.refresh_download_status(name):
                continue
            if name not in missing[kind]:
                missing[kind].append(name)
    missing["trained"] = [
        n for n in missing["trained"] if n not in missing["untrained"]
    ]
    return {
        kind: [
            {
                "name": name,
                "display_name": _display_name(component_registry, name, language),
            }
            for name in names
        ]
        for kind, names in missing.items()
    }


def import_session_package(
    path: Union[str, Path],
    session_factory: "sessionmaker",
    component_registry: Any,
    config: Dict[str, Any],
    job_queue: Any,
    language: str = "en",
    trusted: bool = False,
) -> Dict[str, Any]:
    """Create a new session, its dataset and runs from a ``.dashai`` file.

    Parameters
    ----------
    trusted : bool
        Whether the user said they trust the file. A file that carries
        trained models or fitted preprocessing (see ``carries_code``) is
        refused without it, since those run code when they are used.

    Returns
    -------
    dict
        ``session_id``, ``dataset_id``, the final ``session_name`` and
        ``dataset_name``, whether each was ``renamed``, version ``warnings``
        and the names of the runs that arrived untrained (``recipe_runs``).
        ``needs_download_trained`` and ``needs_download_untrained`` list the
        models (``name`` and ``display_name`` in ``language``) that must be
        downloaded before retraining, or before training at all.

    Raises
    ------
    ModelPackageError
        If the file is not a DashAI session, is unsafe, is newer than this
        DashAI reads, needs a plugin or component that is missing, or has
        preprocessing steps its evaluation strategy's options do not give.
    UntrustedPackageError
        If the file carries code and ``trusted`` is not set.
    """
    from DashAI.back.core.enums.metrics import LevelEnum, SplitEnum
    from DashAI.back.core.enums.status import RunStatus
    from DashAI.back.dependencies.database.models import (
        Dataset,
        Metric,
        ModelSession,
        Run,
        RunPlot,
    )
    from DashAI.back.job.preprocessing_job import PreprocessingJob

    workdir = Path(tempfile.mkdtemp(prefix="dashai-import-"))
    # Every path below is new (a fresh uuid), so removing them on failure
    # never touches anything that existed before the import.
    created: List[Path] = []
    try:
        recipe, notes = _read_package(path, workdir)
        _check_components(recipe, component_registry)
        if not trusted and carries_code(recipe, workdir):
            raise UntrustedPackageError(
                "This file carries trained models, which run code when they are "
                "used. Import it only if you trust where it comes from, and "
                "confirm that you do."
            )
        recipe_session = recipe["session"]
        # A file always says how its encoders treat an unseen category, so
        # one that does not was written before they treated it by default,
        # when leaving it out meant sklearn's "error". The migration that
        # wrote it into stored sessions (c3f1a8d2e6b4) never sees a file.
        recipe_session["preprocessing"] = with_unknown_handling(
            recipe_session["preprocessing"], lambda converter: "error"
        )
        has_steps = bool((recipe_session["preprocessing"] or {}).get("steps"))
        column_roles = _column_roles(recipe_session, component_registry)
        _check_derived_preprocessing(recipe_session, column_roles, component_registry)

        try:
            # Files are copied before the transaction opens: SQLite locks the
            # whole database for writing, and a copy of large models would
            # otherwise make other writers (training jobs) fail.
            dataset_dir = Path(config["DATASETS_PATH"]) / str(uuid.uuid4())
            created.append(dataset_dir)
            shutil.copytree(workdir / DATASET_ENTRY, dataset_dir / DATASET_ENTRY)

            artifacts_dir = None
            if (workdir / PREPROCESSING_ENTRY).is_dir():
                artifacts_dir = Path(config["PREPROCESSING_PATH"]) / str(uuid.uuid4())
                created.append(artifacts_dir)
                shutil.copytree(workdir / PREPROCESSING_ENTRY, artifacts_dir)

            runs_dir = Path(config["RUNS_PATH"])
            runs_dir.mkdir(parents=True, exist_ok=True)
            run_files = []
            for entry in recipe["runs"]:
                if not entry["model_entry"]:
                    run_files.append(None)
                    continue
                key = str(uuid.uuid4())
                run_path = runs_dir / key
                created.append(run_path)
                _copy_model(workdir / entry["model_entry"], run_path)
                plots = _import_run_plots(entry, workdir, runs_dir, key, created)
                run_files.append((run_path, plots))

            with session_factory() as db:
                try:
                    taken_datasets = {name for (name,) in db.query(Dataset.name)}
                    taken_sessions = {name for (name,) in db.query(ModelSession.name)}
                    dataset_name = unique_name(
                        recipe["dataset"]["name"], taken_datasets
                    )
                    session_name = unique_name(recipe_session["name"], taken_sessions)

                    dataset = Dataset(
                        name=dataset_name,
                        file_path=os.path.realpath(dataset_dir),
                        total_rows=recipe["dataset"].get("total_rows"),
                        total_columns=recipe["dataset"].get("total_columns"),
                    )
                    dataset.set_status_as_finished()
                    db.add(dataset)
                    db.flush()

                    session = ModelSession(
                        **{
                            field: recipe_session[field]
                            for field in SESSION_FIELDS
                            if field not in ("name", "column_roles")
                        },
                        **{
                            field: recipe_session.get(field)
                            for field in OPTIONAL_SESSION_FIELDS
                        },
                        column_roles=column_roles,
                        name=session_name,
                        dataset_id=dataset.id,
                        preprocessing_status="pending" if has_steps else "ready",
                    )
                    if artifacts_dir is not None:
                        session.preprocessing_artifacts_path = str(artifacts_dir)
                        session.preprocessing_status = "ready"
                    needs_preprocessing = session.preprocessing_status == "pending"
                    db.add(session)
                    db.flush()

                    recipe_runs = []
                    for entry, files in zip(recipe["runs"], run_files, strict=True):
                        run = Run(
                            model_session_id=session.id,
                            **{field: entry[field] for field in RUN_FIELDS},
                        )
                        # A package exported before scikit-learn validated
                        # the wrappers may hold values it now rejects; they
                        # are rewritten as migration 6ac09b35144b rewrites
                        # the stored runs, so the run can be trained again.
                        run.parameters, _ = normalize_legacy_parameters(
                            run.model_name, run.parameters
                        )
                        if entry.get("created"):
                            run.created = _date(entry["created"])
                        if files is not None:
                            # What the training recorded; a recipe imports
                            # as never trained, so it has none.
                            run.exogenous = entry.get("exogenous")
                            run.resolved_parameters = entry.get("resolved_parameters")
                            run.strategy_params = entry.get("strategy_params")
                        if files is None:
                            recipe_runs.append(entry["name"])
                            db.add(run)
                            continue

                        run_path, plots = files
                        run.run_path = str(run_path)
                        run.status = RunStatus.FINISHED
                        run.start_time = _date(entry.get("start_time"))
                        run.end_time = _date(entry.get("end_time"))
                        db.add(run)
                        db.flush()
                        db.add_all(
                            RunPlot(
                                run_id=run.id,
                                view=view,
                                artifacts_path=str(path),
                                plot_overrides=overrides,
                            )
                            for view, path, overrides in plots
                        )
                        if entry.get("forecasts_entry"):
                            # Named after the run's id, which only exists now.
                            # Small, unlike a model, so it is copied inside
                            # the transaction, and removed with the rest if
                            # the import fails.
                            forecasts = forecasts_file(runs_dir, str(run.id))
                            created.append(forecasts)
                            shutil.copy2(workdir / entry["forecasts_entry"], forecasts)
                        db.add_all(
                            Metric(
                                run_id=run.id,
                                split=SplitEnum[metric["split"]],
                                level=LevelEnum[metric["level"]],
                                name=metric["name"],
                                value=metric["value"],
                                unavailable_reason=metric.get("unavailable_reason"),
                                std_value=metric.get("std_value"),
                                step=metric["step"],
                                fold_index=metric.get("fold_index"),
                                inner_fold_index=metric.get("inner_fold_index"),
                                **(
                                    {"timestamp": _date(metric["timestamp"])}
                                    if metric.get("timestamp")
                                    else {}
                                ),
                            )
                            for metric in entry.get("metrics", [])
                        )

                    db.commit()
                    session_id, dataset_id = session.id, dataset.id
                except BaseException:
                    db.rollback()
                    raise
        except BaseException:
            for created_path in reversed(created):
                if created_path.is_dir():
                    shutil.rmtree(created_path, ignore_errors=True)
                elif created_path.exists():
                    created_path.unlink()
            raise
    finally:
        shutil.rmtree(workdir, ignore_errors=True)

    needs_download = _missing_downloads(recipe, component_registry, language)

    if needs_preprocessing:
        job_id = job_queue.put(PreprocessingJob(model_session_id=session_id)).id
        with session_factory() as db:
            db.get(ModelSession, session_id).preprocessing_job_id = str(job_id)
            db.commit()

    return {
        "session_id": session_id,
        "dataset_id": dataset_id,
        "session_name": session_name,
        "dataset_name": dataset_name,
        "renamed": {
            "session": session_name != recipe_session["name"],
            "dataset": dataset_name != recipe["dataset"]["name"],
        },
        "warnings": notes,
        "recipe_runs": recipe_runs,
        "needs_download_trained": needs_download["trained"],
        "needs_download_untrained": needs_download["untrained"],
    }
