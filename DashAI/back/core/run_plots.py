"""Where a run's saved plots live, and how they are written and read.

A run keeps one file per plot view it has (``VIEWS``): the normalized
artifact list of that view, as JSON. The ``run_plot`` table points at it and
keeps the user's edits beside it.

Runs saved before the switch to JSON kept the same list pickled, and session
packages from those versions carry pickles too. Those are read with
``_PlainDataUnpickler``, which only rebuilds plain data and refuses any class
or function, so a crafted file can never run code when it is opened.
"""

import io
import json
import os
import pickle
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Union

from DashAI.back.core.artifacts import normalize_artifacts

VIEWS = ("hyperparameter", "forecasts")


class UnsafePlotFileError(ValueError):
    """A plot file is not plain data: it names a class or function to load."""


class _PlainDataUnpickler(pickle.Unpickler):
    """Unpickle strings, numbers, lists, tuples, dicts and sets only.

    Every way a pickle runs code (building an object, calling a function)
    first looks the class or function up through ``find_class``. Refusing
    every lookup leaves only the plain data a saved plot is made of.
    """

    def find_class(self, module: str, name: str) -> Any:
        raise UnsafePlotFileError(
            f"The plot file refers to {module}.{name}; only plain data is read."
        )


def _plain_data_loads(data: bytes) -> Any:
    """Unpickle ``data`` without ever loading a class or function.

    Raises
    ------
    UnsafePlotFileError
        If the pickle names a class or function, or is not a pickle at all.
    """
    try:
        return _PlainDataUnpickler(io.BytesIO(data)).load()
    except UnsafePlotFileError:
        raise
    except Exception as error:
        raise UnsafePlotFileError(f"The plot file cannot be read: {error}") from error


def read_run_plot_file(path: Union[str, Path]) -> List[Dict[str, Any]]:
    """Read the artifacts of a view, without ever running code.

    Parameters
    ----------
    path : str or Path
        A file ``write_run_plot_file`` wrote, a pickle an older DashAI wrote,
        or a plot file taken from a session package.

    Returns
    -------
    list of dict
        The artifact wire dicts, every leaf stamped with its ``index``.

    Raises
    ------
    FileNotFoundError
        If the file is gone.
    UnsafePlotFileError
        If the file is neither JSON nor a plain-data pickle.
    """
    data = Path(path).read_bytes()
    if data.lstrip()[:1] in (b"[", b"{", b'"'):
        try:
            items = json.loads(data)
        except ValueError as error:
            raise UnsafePlotFileError(
                f"The plot file is not valid JSON: {error}"
            ) from error
    else:
        items = _plain_data_loads(data)
    return normalize_artifacts(items)


def run_plot_file(runs_path: Union[str, Path], view: str, run_key: str) -> Path:
    """Where the plots of one view of a run are kept.

    Parameters
    ----------
    runs_path : str or Path
        The runs directory.
    view : str
        One of ``VIEWS``.
    run_key : str
        What names the run's files: its id, or the artifact prefix a caller
        that is not a run passes.

    Returns
    -------
    Path
        ``<runs_path>/<view>_plots_<run_key>.json``.
    """
    return Path(runs_path) / f"{view}_plots_{run_key}.json"


def _json_default(value: Any) -> Any:
    """Turn the numpy values a table cell may hold into plain JSON values."""
    if hasattr(value, "tolist"):
        return value.tolist()
    if hasattr(value, "item"):
        return value.item()
    raise TypeError(f"{type(value).__name__} is not JSON serializable")


def write_run_plot_file(path: Path, items: List[Any]) -> None:
    """Save the normalized artifacts of a view as JSON, written aside then moved.

    Parameters
    ----------
    path : Path
        Where to write, as ``run_plot_file`` names it.
    items : list
        Artifacts, grouped artifacts or their wire dicts.
    """
    path = Path(path)
    partial = path.with_name(path.name + ".partial")
    with open(partial, "w", encoding="utf-8") as file:
        json.dump(normalize_artifacts(items), file, default=_json_default)
    os.replace(partial, path)


def legacy_hpo_leaves(paths: Sequence[Optional[str]]) -> List[Dict[str, Any]]:
    """The leaves of the per-plot HPO pickles a run kept before ``run_plot``.

    Parameters
    ----------
    paths : sequence of str or None
        The old pickle paths in their column order; unset or missing ones are
        skipped.

    Returns
    -------
    list of dict
        One artifact wire dict per plot found, plain plotly JSON strings
        upgraded to typed artifacts.

    Raises
    ------
    UnsafePlotFileError
        If one of the files is not plain data.
    """
    leaves: List[Dict[str, Any]] = []
    for path in paths:
        if not path or not os.path.exists(path):
            continue
        leaves.extend(read_run_plot_file(path))
    return leaves
