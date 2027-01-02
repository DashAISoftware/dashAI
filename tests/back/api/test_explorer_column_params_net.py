"""Regression net for the explorers that take a column as a free text parameter.

Written before these parameters become column fields: ClassOverlap's
``target_column``; the colour column of six explorers (``color_group`` in
ScatterPlot, ScatterMatrix and Histogram; ``color_column`` in ECDF,
ParallelCategories and ParallelCoordinates); the symbol and size columns of
ScatterPlot and ScatterMatrix (``simbol_group``, ``point_size``); the pattern
column of Histogram (``pattern_group``); ECDF's facets (``facet_col``,
``facet_row``); and the group column of MultiColumnBoxPlot
(``opposite_axis``). Histogram's weight column (``weight_column``) came later,
by name or index too, and became a column field when it met the others; its
pins were recorded then. Each explorer is run without its column and with it, by
name and, where the scope allows, as one of the selected columns too. A change
to what they draw has to be deliberate. What the card renders
is recorded once on the base, with ``DASHAI_RECORD_EXPLORER_COLUMN_PARAMS_NET``
set to ``1``, and compared on every slice after.

The explorers are written straight to the database and run through
``ExplorerJob``, the only way a saved exploration runs. They use the keys of
the column fields (``color_column``, ``symbol_column``, ``size_column``,
``pattern_column``, ``group_column``), so the net does not depend on the
compatibility module: the old keys and the old indexes are tested only in
``test_legacy_column_params.py``. The pins keep the names they were recorded
with, under the new keys.
"""

import base64
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from DashAI.back.core.enums.status import ExplorerStatus
from DashAI.back.dataloaders.classes.dashai_dataset import load_dataset
from DashAI.back.dependencies.database.models import Dataset, Explorer
from DashAI.back.exploration.complexity_measures import compute_class_overlap
from DashAI.back.job.base_job import JobError
from DashAI.back.job.dataset_job import DatasetJob
from DashAI.back.job.explorer_job import ExplorerJob
from tests.back.api.golden_net import Golden

GOLDEN = Golden(
    Path(__file__).with_name("explorer_column_params_net_golden.json"),
    "DASHAI_RECORD_EXPLORER_COLUMN_PARAMS_NET",
)

IRIS_NUMERIC = ["SepalLengthCm", "SepalWidthCm", "PetalLengthCm", "PetalWidthCm"]
#: The columns of the net's dataset, in order: an index is a position here.
COLUMNS = [*IRIS_NUMERIC, "Species", "PetalBand", "SepalBand"]
SCHEMA = {
    **{name: {"type": "Float", "dtype": "float64"} for name in IRIS_NUMERIC},
    "Species": {"type": "Categorical", "dtype": "string"},
    "PetalBand": {"type": "Categorical", "dtype": "string"},
    "SepalBand": {"type": "Categorical", "dtype": "string"},
}


@pytest.fixture(scope="module", autouse=True)
def _save_golden():
    yield
    GOLDEN.save()


@pytest.fixture(scope="module", name="notebook")
def fixture_notebook(client, test_path):
    """Iris with two categorical bands, for the parallel categories plot."""
    frame = pd.read_csv(Path(__file__).with_name("iris.csv"))
    frame["PetalBand"] = pd.cut(
        frame["PetalLengthCm"], 3, labels=["short", "medium", "long"]
    ).astype(str)
    frame["SepalBand"] = pd.cut(
        frame["SepalLengthCm"], 3, labels=["short", "medium", "long"]
    ).astype(str)
    csv_path = Path(test_path) / "explorer_column_params_net.csv"
    frame.to_csv(csv_path, index=False)

    session_factory = client.app.container["session_factory"]
    with session_factory() as db:
        dataset = Dataset(name="explorer_column_params_net", file_path="")
        db.add(dataset)
        db.commit()
        db.refresh(dataset)
        DatasetJob(
            job_type="DatasetJob",
            kwargs={
                "dataset_id": dataset.id,
                "url": "",
                "params": {
                    "dataloader": "CSVDataLoader",
                    "separator": ",",
                    "name": dataset.name,
                    "schema": SCHEMA,
                },
                "file_path": csv_path,
            },
            db=db,
        ).run()
        dataset_id = dataset.id

    response = client.post(
        "/api/v1/notebook/",
        json={"dataset_id": dataset_id, "name": "explorer column params net"},
    )
    assert response.status_code == 201, response.text
    notebook = response.json()
    stored = load_dataset(f"{notebook['file_path']}/dataset").column_names
    assert stored == COLUMNS, stored
    return notebook


def _create(client, notebook, exploration_type, columns, params) -> int:
    session_factory = client.app.container["session_factory"]
    with session_factory() as db:
        explorer = Explorer(
            notebook_id=notebook["id"],
            exploration_type=exploration_type,
            columns=[{"columnName": name} for name in columns],
            parameters=params,
            name="",
        )
        db.add(explorer)
        db.commit()
        return explorer.id


def _status(client, explorer_id):
    with client.app.container["session_factory"]() as db:
        return db.get(Explorer, explorer_id).status


def _run(client, notebook, exploration_type, columns, params) -> int:
    explorer_id = _create(client, notebook, exploration_type, columns, params)
    ExplorerJob(explorer_id=explorer_id).run()
    assert _status(client, explorer_id) == ExplorerStatus.FINISHED
    return explorer_id


def _artifact(client, explorer_id) -> dict:
    response = client.post(
        f"/api/v1/explorer/{explorer_id}/results/", json={"options": {}}
    )
    assert response.status_code == 200, response.text
    (artifact,) = response.json()
    return artifact


def _decode(value):
    """Undo plotly's typed-array encoding (``{"dtype", "bdata", "shape"}``)."""
    if isinstance(value, dict) and "bdata" in value:
        array = np.frombuffer(base64.b64decode(value["bdata"]), dtype=value["dtype"])
        if "shape" in value:
            array = array.reshape([int(n) for n in str(value["shape"]).split(",")])
        return array.tolist()
    if isinstance(value, dict):
        return {key: _decode(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_decode(item) for item in value]
    return value


def _figure(client, explorer_id) -> dict:
    """The figure the card renders, without plotly's theme."""
    artifact = _artifact(client, explorer_id)
    assert artifact["type"] == "plotly"
    figure = _decode(json.loads(artifact["payload"]))
    figure["layout"].pop("template", None)
    return figure


# --------------------------------------------------------------------------- #
# The six explorers with a colour column
# --------------------------------------------------------------------------- #

#: The scatter plot's axes. They were its two selected columns, the first on
#: x, and became its column fields ``x_column`` and ``y_column``: the
#: scatter plot takes no scope since, and its pins draw the same figure.
SCATTER_AXES = {"x_column": "SepalLengthCm", "y_column": "SepalWidthCm"}

#: (explorer, its colour parameter, scope, other parameters)
COLOR_EXPLORERS = {
    "ScatterPlotExplorer": (
        "color_column",
        [],
        {**SCATTER_AXES, "symbol_column": None, "size_column": None},
    ),
    "ScatterMatrixExplorer": (
        "color_column",
        IRIS_NUMERIC,
        {"symbol_column": None},
    ),
    "HistogramPlotExplorer": (
        "color_column",
        ["SepalLengthCm"],
        {
            "nbins": None,
            "histfunc": "count",
            "histnorm": "",
            "pattern_column": None,
        },
    ),
    "ECDFPlotExplorer": (
        "color_column",
        ["SepalLengthCm"],
        {"facet_col": None, "facet_row": None, "ecdf_norm": "probability"},
    ),
    "ParallelCategoriesExplorer": (
        "color_column",
        ["PetalBand", "SepalBand"],
        {},
    ),
    "ParallelCordinatesExplorer": (
        "color_column",
        ["SepalLengthCm", "SepalWidthCm"],
        {},
    ),
}

#: The colour each explorer is drawn with: discrete where plotly takes it,
#: numeric for the two parallel plots, whose lines only take numbers.
COLOR_BY = {
    "ScatterPlotExplorer": "Species",
    "ScatterMatrixExplorer": "Species",
    "HistogramPlotExplorer": "Species",
    "ECDFPlotExplorer": "Species",
    "ParallelCategoriesExplorer": "PetalLengthCm",
    "ParallelCordinatesExplorer": "PetalLengthCm",
}

#: A colour column that is also selected, for the explorers whose scope can
#: hold one: the first scope column, except for the parallel categories,
#: whose categorical scope cannot colour its lines. For the scatter plot, a
#: column that is also on an axis.
COLOR_IN_SCOPE = {
    "ScatterPlotExplorer": "SepalWidthCm",
    "ScatterMatrixExplorer": "PetalWidthCm",
    "HistogramPlotExplorer": "SepalLengthCm",
    "ECDFPlotExplorer": "SepalLengthCm",
    "ParallelCordinatesExplorer": "SepalWidthCm",
}


def _color_figure(client, notebook, exploration_type, color) -> dict:
    param, scope, others = COLOR_EXPLORERS[exploration_type]
    explorer_id = _run(
        client, notebook, exploration_type, scope, {**others, param: color}
    )
    return _figure(client, explorer_id)


@pytest.mark.parametrize("exploration_type", sorted(COLOR_EXPLORERS))
def test_without_a_colour_column(client, notebook, exploration_type):
    figure = _color_figure(client, notebook, exploration_type, None)
    GOLDEN.pin(f"{exploration_type}/none", figure)


@pytest.mark.parametrize("exploration_type", sorted(COLOR_EXPLORERS))
def test_with_a_colour_column_by_name(client, notebook, exploration_type):
    figure = _color_figure(
        client, notebook, exploration_type, COLOR_BY[exploration_type]
    )
    GOLDEN.pin(f"{exploration_type}/column", figure)


@pytest.mark.parametrize("exploration_type", sorted(COLOR_IN_SCOPE))
def test_with_a_colour_column_that_is_also_selected(client, notebook, exploration_type):
    figure = _color_figure(
        client, notebook, exploration_type, COLOR_IN_SCOPE[exploration_type]
    )
    GOLDEN.pin(f"{exploration_type}/in_scope", figure)


#: The explorers that drew a colour column they were given but that was not
#: selected as one more selected column. Changed on purpose when the colour
#: became a column field: now the colour only colours. Their ``/column`` pins
#: were recorded again then; the figure they had before is the one selecting
#: the column too draws, pinned as ``/also_selected`` from the base.
COLOR_WAS_DRAWN = [
    "ECDFPlotExplorer",
    "ParallelCategoriesExplorer",
    "ParallelCordinatesExplorer",
    "ScatterMatrixExplorer",
]


@pytest.mark.parametrize("exploration_type", COLOR_WAS_DRAWN)
def test_selecting_the_colour_column_too_draws_the_old_figure(
    client, notebook, exploration_type
):
    param, scope, others = COLOR_EXPLORERS[exploration_type]
    color = COLOR_BY[exploration_type]
    explorer_id = _run(
        client, notebook, exploration_type, [*scope, color], {**others, param: color}
    )
    GOLDEN.pin(f"{exploration_type}/also_selected", _figure(client, explorer_id))


def test_the_colour_is_no_longer_a_dimension_of_the_matrix(client, notebook):
    figure = _color_figure(client, notebook, "ScatterMatrixExplorer", "Species")
    labels = {
        dimension["label"]
        for trace in figure["data"]
        for dimension in trace["dimensions"]
    }
    assert labels == set(IRIS_NUMERIC)


@pytest.mark.parametrize(
    "exploration_type", ["ScatterPlotExplorer", "HistogramPlotExplorer"]
)
def test_a_discrete_colour_draws_one_trace_per_value(
    client, notebook, exploration_type
):
    figure = _color_figure(client, notebook, exploration_type, "Species")
    assert [trace["name"] for trace in figure["data"]] == [
        "Iris-setosa",
        "Iris-versicolor",
        "Iris-virginica",
    ]


def test_a_numeric_colour_paints_each_line_with_its_value(client, notebook):
    figure = _color_figure(
        client, notebook, "ParallelCordinatesExplorer", "PetalLengthCm"
    )
    frame = load_dataset(f"{notebook['file_path']}/dataset").to_pandas()
    (trace,) = figure["data"]
    assert trace["line"]["color"] == frame["PetalLengthCm"].tolist()


@pytest.mark.parametrize(
    "exploration_type", ["ParallelCategoriesExplorer", "ParallelCordinatesExplorer"]
)
def test_the_parallel_plots_fail_on_a_colour_that_is_not_a_number(
    client, notebook, exploration_type
):
    """Their lines only take numbers. Plotly used to refuse a text colour
    ("Invalid element"); now the colour field takes only columns of numbers,
    numeric or categorical, so a saved exploration with a text one fails before
    plotly runs, and the API refuses to create it. Changed on purpose when the
    colour became a column field; a categorical column of numbers is accepted
    since, see ``test_numeric_categorical_columns.py``."""
    param, scope, others = COLOR_EXPLORERS[exploration_type]
    explorer_id = _create(
        client, notebook, exploration_type, scope, {**others, param: "Species"}
    )
    with pytest.raises(JobError) as raised:
        ExplorerJob(explorer_id=explorer_id).run()
    assert str(raised.value).startswith(
        "The column 'Species' of parameter 'color_column' is stored as "
        "'string', which the parameter does not take."
    )
    assert _status(client, explorer_id) == ExplorerStatus.ERROR

    response = client.post(
        "/api/v1/explorer/",
        json={
            "notebook_id": notebook["id"],
            "exploration_type": exploration_type,
            "columns": [{"columnName": name} for name in scope],
            "parameters": {**others, "color_column": "Species"},
        },
    )
    assert response.status_code == 400


# --------------------------------------------------------------------------- #
# ClassOverlap
# --------------------------------------------------------------------------- #

CLASS_OVERLAP_PARAMS = {"max_samples": 2000, "random_state": 0}


def _overlap_table(client, notebook, columns, target_column) -> dict:
    explorer_id = _run(
        client,
        notebook,
        "ClassOverlapExplorer",
        columns,
        {**CLASS_OVERLAP_PARAMS, "target_column": target_column},
    )
    artifact = _artifact(client, explorer_id)
    assert artifact["type"] == "table"
    return artifact["payload"]


def test_class_overlap_with_its_class_column(client, notebook):
    table = _overlap_table(client, notebook, IRIS_NUMERIC, "Species")

    frame = load_dataset(f"{notebook['file_path']}/dataset").to_pandas()
    expected = compute_class_overlap(
        frame[IRIS_NUMERIC].to_numpy(),
        frame["Species"].to_numpy(),
        **CLASS_OVERLAP_PARAMS,
    )
    rows = {row[0]: row[1] for row in table["rows"]}
    for measure in ("F1", "N1", "N2"):
        assert rows[measure] == round(expected["measures"][measure], 6)
    GOLDEN.pin("ClassOverlapExplorer/column", table)


def test_class_overlap_with_its_class_column_also_selected(client, notebook):
    """The class column is dropped from the features: same table."""
    by_name = _overlap_table(client, notebook, IRIS_NUMERIC, "Species")
    in_scope = _overlap_table(client, notebook, [*IRIS_NUMERIC, "Species"], "Species")
    assert in_scope == by_name


def test_class_overlap_without_its_class_column_fails(client, notebook):
    """Without its class column, ClassOverlap fails with the message of a
    required column field left unset. The empty value an old exploration
    carries is read by the compatibility module, and tested with it."""
    explorer_id = _create(
        client, notebook, "ClassOverlapExplorer", IRIS_NUMERIC, CLASS_OVERLAP_PARAMS
    )
    with pytest.raises(JobError) as error:
        ExplorerJob(explorer_id=explorer_id).run()
    assert str(error.value).startswith(
        "This exploration has no 'Class column' column, which explorer "
        "ClassOverlapExplorer requires"
    )
    assert _status(client, explorer_id) == ExplorerStatus.ERROR


# --------------------------------------------------------------------------- #
# Symbol, size, pattern, facet and group columns
# --------------------------------------------------------------------------- #

#: (explorer, its column parameter): scope, other parameters, the column it is
#: drawn with. The other column parameters of the explorer are left unset.
OTHER_PARAMS = {
    ("ScatterPlotExplorer", "symbol_column"): (
        [],
        {**SCATTER_AXES, "color_column": None, "size_column": None},
        "Species",
    ),
    ("ScatterPlotExplorer", "size_column"): (
        [],
        {**SCATTER_AXES, "color_column": None, "symbol_column": None},
        "PetalLengthCm",
    ),
    ("ScatterMatrixExplorer", "symbol_column"): (
        IRIS_NUMERIC,
        {"color_column": None},
        "Species",
    ),
    ("HistogramPlotExplorer", "pattern_column"): (
        ["SepalLengthCm"],
        {"nbins": None, "histfunc": "count", "histnorm": "", "color_column": None},
        "Species",
    ),
    ("HistogramPlotExplorer", "weight_column"): (
        ["SepalLengthCm"],
        {
            "nbins": None,
            "histfunc": "sum",
            "histnorm": "",
            "color_column": None,
            "pattern_column": None,
        },
        "PetalLengthCm",
    ),
    ("ECDFPlotExplorer", "facet_col"): (
        ["SepalLengthCm"],
        {"color_column": None, "facet_row": None, "ecdf_norm": "probability"},
        "Species",
    ),
    ("ECDFPlotExplorer", "facet_row"): (
        ["SepalLengthCm"],
        {"color_column": None, "facet_col": None, "ecdf_norm": "probability"},
        "Species",
    ),
    ("MultiColumnBoxPlotExplorer", "group_column"): (
        ["SepalLengthCm", "SepalWidthCm"],
        {"horizontal": False, "points": "outliers"},
        "Species",
    ),
}

#: A column of the scope for the parameter, for the explorers whose scope has a
#: fixed size: the column then plays its role and is drawn as selected. For
#: the scatter plot, a column that is also on an axis.
OTHER_IN_SCOPE = {
    ("ScatterPlotExplorer", "symbol_column"): "SepalWidthCm",
    ("ScatterPlotExplorer", "size_column"): "SepalWidthCm",
    ("HistogramPlotExplorer", "pattern_column"): "SepalLengthCm",
    ("HistogramPlotExplorer", "weight_column"): "SepalLengthCm",
}

#: The explorers whose scope takes one more column: there the column is also
#: selected, after the scope. On the base they drew a column they were given
#: but that was not selected as one more selected column, the same figure as
#: selecting it too, which ``/also_selected`` keeps.
OTHER_ALSO_SELECTED = [
    ("ScatterMatrixExplorer", "symbol_column"),
    ("ECDFPlotExplorer", "facet_col"),
    ("ECDFPlotExplorer", "facet_row"),
    ("MultiColumnBoxPlotExplorer", "group_column"),
]


#: The parameter each pin was recorded under, on the base, before it became a
#: column field: the pins keep their names.
PIN_NAMES = {
    "symbol_column": "simbol_group",
    "size_column": "point_size",
    "pattern_column": "pattern_group",
    "group_column": "opposite_axis",
}


def _key(case) -> str:
    return f"{case[0]}/{PIN_NAMES.get(case[1], case[1])}"


def _other_figure(client, notebook, case, column, scope=None) -> dict:
    default_scope, others, _ = OTHER_PARAMS[case]
    explorer_id = _run(
        client,
        notebook,
        case[0],
        scope if scope is not None else default_scope,
        {**others, case[1]: column},
    )
    return _figure(client, explorer_id)


def test_the_box_plot_without_a_group_column(client, notebook):
    case = ("MultiColumnBoxPlotExplorer", "group_column")
    GOLDEN.pin(f"{_key(case)}/none", _other_figure(client, notebook, case, None))


#: An optional column field left empty, as the text box the form falls back
#: to submits it, and the pin of the explorer without the column. Before the
#: column field, the box plot turned an empty group into None itself, and the
#: others passed it to plotly; now the field turns it into None.
EMPTY_CASES = {
    ("MultiColumnBoxPlotExplorer", "group_column"): (
        "MultiColumnBoxPlotExplorer/opposite_axis/none"
    ),
    ("HistogramPlotExplorer", "color_column"): "HistogramPlotExplorer/none",
}


def _scope_and_others(case):
    if case in OTHER_PARAMS:
        scope, others, _ = OTHER_PARAMS[case]
    else:
        _, scope, others = COLOR_EXPLORERS[case[0]]
    return scope, others


@pytest.mark.parametrize("case", list(EMPTY_CASES), ids=_key)
def test_an_empty_optional_column_draws_as_without_it(client, notebook, case):
    scope, others = _scope_and_others(case)
    explorer_id = _run(client, notebook, case[0], scope, {**others, case[1]: ""})
    GOLDEN.pin(EMPTY_CASES[case], _figure(client, explorer_id))


@pytest.mark.parametrize("case", list(EMPTY_CASES), ids=_key)
def test_the_api_stores_an_empty_optional_column_as_none(client, notebook, case):
    scope, others = _scope_and_others(case)
    response = client.post(
        "/api/v1/explorer/",
        json={
            "notebook_id": notebook["id"],
            "exploration_type": case[0],
            "columns": [{"columnName": name} for name in scope],
            "parameters": {**others, case[1]: ""},
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["parameters"][case[1]] is None


@pytest.mark.parametrize("case", list(OTHER_PARAMS), ids=_key)
def test_with_the_column_by_name(client, notebook, case):
    figure = _other_figure(client, notebook, case, OTHER_PARAMS[case][2])
    GOLDEN.pin(f"{_key(case)}/column", figure)


@pytest.mark.parametrize("case", list(OTHER_IN_SCOPE), ids=_key)
def test_with_the_column_inside_the_scope(client, notebook, case):
    figure = _other_figure(client, notebook, case, OTHER_IN_SCOPE[case])
    GOLDEN.pin(f"{_key(case)}/in_scope", figure)


@pytest.mark.parametrize("case", OTHER_ALSO_SELECTED, ids=_key)
def test_with_the_column_also_selected(client, notebook, case):
    scope, _, column = OTHER_PARAMS[case]
    figure = _other_figure(client, notebook, case, column, [*scope, column])
    GOLDEN.pin(f"{_key(case)}/also_selected", figure)


#: Changed on purpose when the parameter became a column field: the column
#: only plays its role, and is no longer drawn as one more selected column.
#: Their ``/column`` pins were recorded again then; ``/also_selected`` keeps
#: the figure they drew before.
NO_LONGER_DRAWN = OTHER_ALSO_SELECTED


@pytest.mark.parametrize("case", NO_LONGER_DRAWN, ids=_key)
def test_a_column_not_selected_is_no_longer_drawn(client, notebook, case):
    scope, _, column = OTHER_PARAMS[case]
    not_selected = _other_figure(client, notebook, case, column)
    also_selected = _other_figure(client, notebook, case, column, [*scope, column])
    assert not_selected != also_selected


def test_the_scatter_plot_fails_on_a_size_that_is_not_a_number(client, notebook):
    """Plotly sizes points only by numbers. It used to fail in plotly ("Error
    launching the exploration ScatterPlotExplorer."); now the size field takes
    only columns of numbers, numeric or categorical, so a saved exploration
    with a text one fails before plotly runs, and the API refuses to create
    it. Changed on purpose when the size became a column field."""
    case = ("ScatterPlotExplorer", "size_column")
    scope, others, _ = OTHER_PARAMS[case]
    explorer_id = _create(
        client, notebook, case[0], scope, {**others, case[1]: "Species"}
    )
    with pytest.raises(JobError) as raised:
        ExplorerJob(explorer_id=explorer_id).run()
    assert str(raised.value).startswith(
        "The column 'Species' of parameter 'size_column' is stored as 'string', "
        "which the parameter does not take."
    )
    assert _status(client, explorer_id) == ExplorerStatus.ERROR

    response = client.post(
        "/api/v1/explorer/",
        json={
            "notebook_id": notebook["id"],
            "exploration_type": case[0],
            "columns": [{"columnName": name} for name in scope],
            "parameters": {**others, "size_column": "Species"},
        },
    )
    assert response.status_code == 400


def test_the_histogram_refuses_a_weight_that_is_not_a_number(client, notebook):
    """The binning function aggregates numbers. The histogram used to refuse a
    text weight itself when it ran ("Weight column 'Species' holds Categorical
    values"); now the weight field takes only numeric columns, so the API
    refuses to create it, and a saved exploration with one fails before the
    explorer runs. Changed on purpose when the weight became a column
    field."""
    case = ("HistogramPlotExplorer", "weight_column")
    scope, others, _ = OTHER_PARAMS[case]

    response = client.post(
        "/api/v1/explorer/",
        json={
            "notebook_id": notebook["id"],
            "exploration_type": case[0],
            "columns": [{"columnName": name} for name in scope],
            "parameters": {**others, case[1]: "Species"},
        },
    )
    assert response.status_code == 400
    assert response.json()["detail"] == (
        "The column 'Species' of parameter 'weight_column' is Categorical, and "
        "the parameter takes a column of type Float, Integer"
    )

    explorer_id = _create(
        client, notebook, case[0], scope, {**others, case[1]: "Species"}
    )
    with pytest.raises(JobError) as raised:
        ExplorerJob(explorer_id=explorer_id).run()
    assert str(raised.value) == (
        "The column 'Species' of parameter 'weight_column' is Categorical, and "
        "the parameter takes a column of type Float, Integer."
    )
    assert _status(client, explorer_id) == ExplorerStatus.ERROR
