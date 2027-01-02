"""The API and the job with the explorers whose axes are column fields.

ScatterPlotExplorer, DensityHeatmapExplorer and BoxPlotExplorer take no scope:
their columns are the column fields ``x_column`` and ``y_column``, or
``value_column`` and ``group_column``. The API refuses an exploration created
the old way, with its axes as selected columns, one without a required axis,
and a scatter axis stored as text. The job checks the axes again before a run.
"""

import pytest
from fastapi.testclient import TestClient

from DashAI.back.core.enums.status import ExplorerStatus
from DashAI.back.dependencies.database.models import Explorer
from DashAI.back.job.base_job import JobError
from DashAI.back.job.converter_job import ConverterJob
from DashAI.back.job.explorer_job import ExplorerJob

#: Each explorer, its axes as the old scope took them, and the parameter the
#: first of them is now.
OLD_SHAPE = {
    "ScatterPlotExplorer": (["SepalLengthCm", "SepalWidthCm"], "x_column"),
    "DensityHeatmapExplorer": (["SepalLengthCm", "SepalWidthCm"], "x_column"),
    "BoxPlotExplorer": (["SepalLengthCm"], "value_column"),
}

#: The parameters of each explorer other than its axes, which the API
#: requires as the form sends them.
OTHERS = {
    "ScatterPlotExplorer": {
        "color_column": None,
        "symbol_column": None,
        "size_column": None,
    },
    "DensityHeatmapExplorer": {"nbinsx": None, "nbinsy": None},
    "BoxPlotExplorer": {"horizontal": False, "points": "outliers"},
}

#: Valid axes for each explorer.
AXES = {
    "ScatterPlotExplorer": {"x_column": "SepalLengthCm", "y_column": "SepalWidthCm"},
    "DensityHeatmapExplorer": {
        "x_column": "SepalLengthCm",
        "y_column": "SepalWidthCm",
    },
    "BoxPlotExplorer": {"value_column": "SepalLengthCm", "group_column": None},
}


@pytest.fixture(name="notebook")
def create_notebook(client: TestClient, dataset_1):
    response = client.post(
        "/api/v1/notebook/",
        json={"dataset_id": dataset_1.id, "name": "axis explorers test"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _post(client, notebook, exploration_type, columns, parameters):
    return client.post(
        "/api/v1/explorer/",
        json={
            "notebook_id": notebook["id"],
            "exploration_type": exploration_type,
            "columns": [{"columnName": name} for name in columns],
            "parameters": {**OTHERS[exploration_type], **parameters},
            "name": "axes",
        },
    )


@pytest.mark.parametrize("explorer", list(OLD_SHAPE))
def test_the_old_shape_is_refused_for_its_missing_axis(client, notebook, explorer):
    columns, first_axis = OLD_SHAPE[explorer]

    response = _post(client, notebook, explorer, columns, {})

    assert response.status_code == 400, response.text
    assert response.json()["detail"] == f"Parameter '{first_axis}' requires a column"


@pytest.mark.parametrize("explorer", list(AXES))
def test_selected_columns_are_refused_next_to_the_axes(client, notebook, explorer):
    response = _post(client, notebook, explorer, ["SepalLengthCm"], AXES[explorer])

    assert response.status_code == 400, response.text
    assert response.json()["detail"] == (
        "Selected columns do not satisfy the explorer's type constraints"
    )


@pytest.mark.parametrize("explorer", list(AXES))
def test_the_axes_alone_are_accepted(client, notebook, explorer):
    response = _post(client, notebook, explorer, [], AXES[explorer])

    assert response.status_code == 201, response.text


@pytest.mark.parametrize("explorer", ["ScatterPlotExplorer", "DensityHeatmapExplorer"])
def test_a_missing_axis_is_refused(client, notebook, explorer):
    response = _post(client, notebook, explorer, [], {"x_column": "SepalLengthCm"})

    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "Parameter 'y_column' requires a column"


def test_the_scatter_plot_refuses_an_axis_stored_as_text(client, notebook):
    response = _post(
        client,
        notebook,
        "ScatterPlotExplorer",
        [],
        {"x_column": "Species", "y_column": "SepalWidthCm"},
    )

    assert response.status_code == 400, response.text
    assert response.json()["detail"] == (
        "The column 'Species' of parameter 'x_column' is stored as 'string', which "
        "the parameter does not take"
    )


def test_a_scatter_axis_a_converter_cast_to_text_fails_when_it_runs_again(
    client, notebook
):
    response = _post(
        client, notebook, "ScatterPlotExplorer", [], AXES["ScatterPlotExplorer"]
    )
    assert response.status_code == 201, response.text
    explorer_id = response.json()["id"]

    # SepalWidthCm, the y axis, becomes a categorical column stored as text.
    response = client.post(
        "/api/v1/converter/",
        json={
            "notebook_id": notebook["id"],
            "converter": "TypeCast",
            "parameters": {
                "order": 0,
                "params": {"new_type": "Categorical"},
                "scope": {"columns": [{"idx": 2}], "rows": []},
                "target": None,
            },
        },
    )
    assert response.status_code == 201, response.text
    ConverterJob(converter_id=response.json()["id"]).run()

    with pytest.raises(JobError) as raised:
        ExplorerJob(explorer_id=explorer_id).run()

    assert str(raised.value) == (
        "The column 'SepalWidthCm' of parameter 'y_column' is stored as 'string', "
        "which the parameter does not take."
    )
    with client.app.container["session_factory"]() as db:
        assert db.get(Explorer, explorer_id).status == ExplorerStatus.ERROR
