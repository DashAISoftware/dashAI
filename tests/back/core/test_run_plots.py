"""The files that hold a run's saved plots."""

import json
import pickle

import pytest

from DashAI.back.core.artifacts import PlotlyArtifact
from DashAI.back.core.run_plots import (
    VIEWS,
    UnsafePlotFileError,
    legacy_hpo_leaves,
    read_run_plot_file,
    run_plot_file,
    write_run_plot_file,
)

FIGURE = '{"data": [], "layout": {}}'

CALLED = []


def _record_call():
    CALLED.append(True)


class _Trap:
    """Pickles as a call to ``_record_call``, which plain pickle would run."""

    def __reduce__(self):
        return (_record_call, ())


def test_the_views_are_hyperparameter_and_forecasts():
    assert VIEWS == ("hyperparameter", "forecasts")


def test_write_then_read_restamps_indexes(tmp_path):
    figure = PlotlyArtifact(payload=FIGURE, title="a")
    path = run_plot_file(tmp_path, "forecasts", "7")

    write_run_plot_file(path, [figure, figure])
    items = read_run_plot_file(path)

    assert path.name == "forecasts_plots_7.json"
    assert [item["index"] for item in items] == [0, 1]
    assert [item["type"] for item in items] == ["plotly", "plotly"]
    assert not path.with_name(path.name + ".partial").exists()


def test_plots_are_saved_as_json(tmp_path):
    path = run_plot_file(tmp_path, "hyperparameter", "1")

    write_run_plot_file(path, [PlotlyArtifact(payload=FIGURE)])

    [item] = json.loads(path.read_text())
    assert item["type"] == "plotly"


def test_a_pickle_an_older_dashai_wrote_still_reads(tmp_path):
    path = tmp_path / "hyperparameter_plots_1.pickle"
    path.write_bytes(pickle.dumps([PlotlyArtifact(payload=FIGURE).to_dict()]))

    [item] = read_run_plot_file(path)

    assert item["payload"] == FIGURE


def test_a_pickle_that_names_a_function_is_refused_without_running_it(tmp_path):
    path = tmp_path / "hyperparameter_plots_1.pickle"
    path.write_bytes(pickle.dumps([_Trap()]))
    CALLED.clear()

    with pytest.raises(UnsafePlotFileError):
        read_run_plot_file(path)

    assert CALLED == []


def test_a_file_that_is_neither_json_nor_a_pickle_is_refused(tmp_path):
    path = tmp_path / "hyperparameter_plots_1.json"
    path.write_bytes(b"[not json")

    with pytest.raises(UnsafePlotFileError):
        read_run_plot_file(path)


def test_legacy_hpo_leaves_skips_missing_and_upgrades_strings(tmp_path):
    old = tmp_path / "history.pickle"
    old.write_bytes(pickle.dumps(FIGURE))

    leaves = legacy_hpo_leaves([str(old), None, str(tmp_path / "gone.pickle")])

    assert [leaf["type"] for leaf in leaves] == ["plotly"]
    assert leaves[0]["payload"] == FIGURE


def test_legacy_hpo_leaves_refuses_a_pickle_that_names_a_function(tmp_path):
    old = tmp_path / "history.pickle"
    old.write_bytes(pickle.dumps(_Trap()))
    CALLED.clear()

    with pytest.raises(UnsafePlotFileError):
        legacy_hpo_leaves([str(old)])

    assert CALLED == []
