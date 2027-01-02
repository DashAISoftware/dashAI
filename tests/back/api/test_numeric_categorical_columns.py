"""A categorical column whose values are numbers colours and sizes as a number.

The colour of ParallelCategories and ParallelCordinates and the size of
ScatterPlot draw each value on a scale, so they take numbers. A categorical
column stored as numbers, such as a grade from 1 to 7, has them: these
fields take Float, Integer and Categorical columns, except the dtypes that are
not numbers (``string``, ``bool`` and an unnamed one), the same rule as the
scatter plot's axes. A categorical column of text is still refused.
"""

from pathlib import Path

import pandas as pd
import pytest

from DashAI.back.core.enums.status import ExplorerStatus
from DashAI.back.dataloaders.classes.dashai_dataset import (
    get_columns_spec,
    load_dataset,
)
from DashAI.back.dependencies.database.models import Dataset
from DashAI.back.job.dataset_job import DatasetJob
from DashAI.back.job.explorer_job import ExplorerJob
from tests.back.api.test_explorer_column_params_net import (
    _create,
    _figure,
    _status,
)

IRIS_NUMERIC = ["SepalLengthCm", "SepalWidthCm", "PetalLengthCm", "PetalWidthCm"]
SCHEMA = {
    **{name: {"type": "Float", "dtype": "float64"} for name in IRIS_NUMERIC},
    "Species": {"type": "Categorical", "dtype": "string"},
    "PetalBand": {"type": "Categorical", "dtype": "string"},
    "SepalBand": {"type": "Categorical", "dtype": "string"},
    # A grade stored as integers, and a score stored as floats.
    "PetalGrade": {"type": "Categorical", "dtype": "int64"},
    "SepalScore": {"type": "Categorical", "dtype": "float64"},
}

#: (explorer, the field, scope, other parameters)
#: The title of the field of each case, which its messages name.
TITLES = {
    "ParallelCategoriesExplorer": "Line color",
    "ParallelCordinatesExplorer": "Line color",
    "ScatterPlotExplorer": "Point size",
}

CASES = {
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
    "ScatterPlotExplorer": (
        "size_column",
        [],
        {
            "x_column": "SepalLengthCm",
            "y_column": "SepalWidthCm",
            "color_column": None,
            "symbol_column": None,
        },
    ),
}


@pytest.fixture(scope="module", name="notebook")
def fixture_notebook(client, test_path):
    frame = pd.read_csv(Path(__file__).with_name("iris.csv"))
    frame["PetalBand"] = pd.cut(
        frame["PetalLengthCm"], 3, labels=["short", "medium", "long"]
    ).astype(str)
    frame["SepalBand"] = pd.cut(
        frame["SepalLengthCm"], 3, labels=["short", "medium", "long"]
    ).astype(str)
    frame["PetalGrade"] = frame["PetalLengthCm"].round().astype(int)
    frame["SepalScore"] = (frame["SepalLengthCm"] / 2).round(1)
    csv_path = Path(test_path) / "numeric_categorical_columns.csv"
    frame.to_csv(csv_path, index=False)

    session_factory = client.app.container["session_factory"]
    with session_factory() as db:
        dataset = Dataset(name="numeric_categorical_columns", file_path="")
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
                    "inferred_types": SCHEMA,
                },
                "file_path": csv_path,
            },
            db=db,
        ).run()
        dataset_id = dataset.id

    response = client.post(
        "/api/v1/notebook/",
        json={"dataset_id": dataset_id, "name": "numeric categorical columns"},
    )
    assert response.status_code == 201, response.text
    notebook = response.json()
    spec = get_columns_spec(f"{notebook['file_path']}/dataset")
    assert spec["PetalGrade"]["type"] == "Categorical", spec["PetalGrade"]
    assert spec["PetalGrade"]["dtype"] == "int64", spec["PetalGrade"]
    assert spec["SepalScore"]["dtype"] == "float64", spec["SepalScore"]
    assert spec["Species"]["dtype"] == "string", spec["Species"]
    return notebook


def _post(client, notebook, exploration_type, column):
    field, scope, others = CASES[exploration_type]
    return client.post(
        "/api/v1/explorer/",
        json={
            "notebook_id": notebook["id"],
            "exploration_type": exploration_type,
            "columns": [{"columnName": name} for name in scope],
            "parameters": {**others, field: column},
        },
    )


def _drawn_values(figure, exploration_type):
    """The values the field puts on its scale, as plotly got them."""
    (trace,) = figure["data"]
    if exploration_type == "ScatterPlotExplorer":
        return trace["marker"]["size"]
    return trace["line"]["color"]


@pytest.mark.parametrize("column", ["PetalGrade", "SepalScore"])
@pytest.mark.parametrize("exploration_type", sorted(CASES))
def test_a_categorical_column_of_numbers_is_drawn_with_its_values(
    client, notebook, exploration_type, column
):
    response = _post(client, notebook, exploration_type, column)
    assert response.status_code == 201, response.text

    field, scope, others = CASES[exploration_type]
    explorer_id = _create(
        client, notebook, exploration_type, scope, {**others, field: column}
    )
    ExplorerJob(explorer_id=explorer_id).run()
    assert _status(client, explorer_id) == ExplorerStatus.FINISHED

    expected = load_dataset(f"{notebook['file_path']}/dataset").to_pandas()[column]
    drawn = _drawn_values(_figure(client, explorer_id), exploration_type)
    assert drawn == pytest.approx(expected.astype(float).tolist())


@pytest.mark.parametrize("exploration_type", sorted(CASES))
def test_a_categorical_column_of_text_is_refused(client, notebook, exploration_type):
    response = _post(client, notebook, exploration_type, "Species")

    assert response.status_code == 400
    title = TITLES[exploration_type]
    assert response.json()["detail"] == (
        f"The column 'Species' of “{title}” is stored as 'string', "
        "which the parameter does not take"
    )
