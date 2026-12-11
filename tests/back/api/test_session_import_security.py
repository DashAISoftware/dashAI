"""Importing a session reads its plot files as plain data, never as code.

A session file can come from anyone. Its plot files are read without loading
any class or function, and a file that is not plain data is skipped.
"""

import json
import pickle
import zipfile
from pathlib import Path

from DashAI.back.dependencies.database.models import RunPlot
from tests.back.api.test_forecasting_runs import (
    _export,
    _imported_run,
    _tuned_run,
    _views,
)

CALLED = []


def _record_call():
    CALLED.append(True)


class _Trap:
    """Pickles as a call to ``_record_call``, which plain pickle would run."""

    def __reduce__(self):
        return (_record_call, ())


def _replace_entries(package, destination, suffix, data, recipe=None):
    """Copy a package, swapping every entry ending in ``suffix`` for ``data``."""
    with zipfile.ZipFile(package) as source, zipfile.ZipFile(destination, "w") as out:
        for item in source.infolist():
            content = source.read(item.filename)
            if item.filename.endswith(suffix):
                content = data
            if item.filename == "session.json" and recipe:
                content = json.dumps(recipe(json.loads(content))).encode()
            out.writestr(item, content)
    return destination


def test_imported_plots_are_written_as_json(client, tmp_path):
    tuned = _tuned_run(client, tmp_path)
    imported = _imported_run(client, _export(client, tuned, tmp_path / "s.dashai"))

    with client.app.container["session_factory"]() as db:
        rows = db.query(RunPlot).filter_by(run_id=imported).all()
        paths = [row.artifacts_path for row in rows]

    assert len(paths) == 2
    for path in paths:
        assert Path(path).suffix == ".json"
        assert isinstance(json.loads(Path(path).read_text()), list)


def test_a_run_plot_file_that_names_a_function_is_skipped(client, tmp_path):
    tuned = _tuned_run(client, tmp_path)
    package = _export(client, tuned, tmp_path / "s.dashai")
    crafted = _replace_entries(
        package,
        tmp_path / "crafted.dashai",
        "hyperparameter_plots.json",
        pickle.dumps([_Trap()]),
    )
    CALLED.clear()

    imported = _imported_run(client, crafted)

    assert CALLED == []
    assert _views(client, imported) == {"forecasts"}


def test_a_legacy_hpo_plot_that_names_a_function_is_skipped(client, tmp_path):
    tuned = _tuned_run(client, tmp_path)
    package = _export(client, tuned, tmp_path / "s.dashai")

    def strip(recipe):
        for entry in recipe["runs"]:
            entry.pop("run_plots", None)
        return recipe

    crafted = _replace_entries(
        package,
        tmp_path / "crafted.dashai",
        "plot_history_path.pickle",
        pickle.dumps(_Trap()),
        recipe=strip,
    )
    CALLED.clear()

    imported = _imported_run(client, crafted)

    assert CALLED == []
    assert "hyperparameter" not in _views(client, imported)
