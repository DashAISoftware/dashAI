"""ClassOverlap run end to end, from the explorer row to the served table.

The measures themselves are tested in ``tests/back/exploration``; this file
checks that the explorer reaches them with the class column it was given.
"""

import pandas as pd

from DashAI.back.core.enums.status import ExplorerStatus
from DashAI.back.dataloaders.classes.dashai_dataset import load_dataset
from DashAI.back.exploration.complexity_measures import compute_class_overlap
from DashAI.back.job.explorer_job import ExplorerJob
from tests.back.api.test_clustering_notebook_net import (
    IRIS_NUMERIC,
    _create_explorer,
    _explorer,
    create_notebook,  # noqa: F401 - the ``notebook`` fixture
)


def _table(client, explorer_id) -> dict:
    response = client.post(
        f"/api/v1/explorer/{explorer_id}/results/", json={"options": {}}
    )
    assert response.status_code == 200, response.text
    (artifact,) = response.json()
    return artifact


def test_class_overlap_measures_the_class_column_it_is_given(
    client, notebook, dataset_1
):
    explorer_id = _create_explorer(
        client,
        notebook["id"],
        "ClassOverlapExplorer",
        IRIS_NUMERIC,
        {"target_column": "Species", "max_samples": 2000, "random_state": 0},
    )

    ExplorerJob(explorer_id=explorer_id).run()

    assert _explorer(client, explorer_id).status == ExplorerStatus.FINISHED
    frame = load_dataset(f"{dataset_1.file_path}/dataset").to_pandas()
    expected = compute_class_overlap(
        frame[IRIS_NUMERIC].to_numpy(),
        frame["Species"].to_numpy(),
        max_samples=2000,
        random_state=0,
    )
    artifact = _table(client, explorer_id)
    assert artifact["type"] == "table"
    payload = artifact["payload"]
    table = pd.DataFrame(payload["rows"], columns=payload["columns"]).set_index(
        payload["columns"][0]
    )
    for measure in ("F1", "N1", "N2"):
        assert table.loc[measure, "value"] == round(expected["measures"][measure], 6)
    assert table.loc["Classes", "value"] == 3
    assert table.loc["Samples", "value"] == 150


def _post(client, notebook, columns, parameters):
    return client.post(
        "/api/v1/explorer/",
        json={
            "notebook_id": notebook["id"],
            "exploration_type": "ClassOverlapExplorer",
            "columns": [{"columnName": name} for name in columns],
            "parameters": {"max_samples": 2000, "random_state": 0, **parameters},
        },
    )


def test_the_class_column_is_a_required_column_field(client):
    response = client.get("/api/v1/component/ClassOverlapExplorer/")
    assert response.status_code == 200, response.text

    field = response.json()["schema"]["properties"]["target_column"]
    assert field["x-dashai-column"] == {
        "allowed_types": [],
        "non_allowed_dtypes": [],
        "required": True,
        "scope": "outside",
    }


def test_the_api_refuses_an_exploration_without_its_class_column(client, notebook):
    response = _post(client, notebook, IRIS_NUMERIC, {})

    assert response.status_code == 400
    assert response.json()["detail"] == "Parameter 'target_column' requires a column"


def test_the_api_refuses_the_class_column_among_the_features(client, notebook):
    response = _post(
        client, notebook, [*IRIS_NUMERIC, "Species"], {"target_column": "Species"}
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "The column 'Species' of parameter 'target_column' is also among the "
        "selected columns"
    )
