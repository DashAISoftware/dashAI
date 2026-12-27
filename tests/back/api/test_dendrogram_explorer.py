"""Dendrogram builds the hierarchical tree from the selected columns.

No converter is involved: scipy's ``linkage`` runs on the scope, with the
linkage criterion and metric the explorer is given, on at most
``max_samples`` rows, and only the last merges are drawn.
"""

import json
from types import SimpleNamespace

import numpy as np
import pyarrow as pa
import pytest
from scipy.cluster.hierarchy import dendrogram, linkage

from DashAI.back.core.enums.status import ExplorerStatus
from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset
from DashAI.back.dependencies.database.models import Explorer
from DashAI.back.exploration.explorers.dendrogram import DendrogramExplorer
from DashAI.back.job.base_job import JobError
from DashAI.back.job.explorer_job import ExplorerJob
from DashAI.back.types.value_types import Float
from tests.back.api.test_clustering_explorers_net import (
    _dendrogram_heights,
    _iris,
)
from tests.back.api.test_clustering_notebook_net import (
    IRIS_NUMERIC,
    _explorer,
    create_notebook,  # noqa: F401 - the ``notebook`` fixture
    create_notebook_with_nan,  # noqa: F401 - the ``notebook_with_nan`` fixture
)

#: What the form sends untouched: the schema declares every field required.
DEFAULTS = {
    "linkage": "ward",
    "metric": "euclidean",
    "max_samples": 2000,
    "random_state": 0,
}


def _post(client, notebook, params, columns=IRIS_NUMERIC):
    params = {**DEFAULTS, **params}
    return client.post(
        "/api/v1/explorer/",
        json={
            "notebook_id": notebook["id"],
            "exploration_type": "DendrogramExplorer",
            "columns": [{"columnName": name} for name in columns],
            "parameters": params,
        },
    )


def _explore(client, notebook, params, columns=IRIS_NUMERIC) -> int:
    response = _post(client, notebook, params, columns)
    assert response.status_code == 201, response.text
    explorer_id = response.json()["id"]
    ExplorerJob(explorer_id=explorer_id).run()
    assert _explorer(client, explorer_id).status == ExplorerStatus.FINISHED
    return explorer_id


def _layout(client, explorer_id) -> dict:
    (artifact,) = client.post(
        f"/api/v1/explorer/{explorer_id}/results/", json={"options": {}}
    ).json()
    assert artifact["type"] == "plotly"
    return json.loads(artifact["payload"])


def _last_merges(rows: np.ndarray, method: str, metric: str) -> list:
    tree = linkage(rows, method=method, metric=metric)
    return sorted(tree[-49:, 2])


def test_the_tree_needs_no_converter(client, notebook, dataset_1):
    explorer_id = _explore(client, notebook, {})

    heights = _dendrogram_heights(client, explorer_id)

    np.testing.assert_allclose(
        heights, _last_merges(_iris(dataset_1).to_numpy(), "ward", "euclidean")
    )


def test_the_tree_is_one_trace_with_the_leaves_named(client, notebook, dataset_1):
    explorer_id = _explore(client, notebook, {})

    figure = _layout(client, explorer_id)

    assert len(figure["data"]) == 1
    tree = dendrogram(
        linkage(_iris(dataset_1).to_numpy(), method="ward"),
        no_plot=True,
        truncate_mode="lastp",
        p=50,
    )
    yaxis = figure["layout"]["yaxis"]
    assert yaxis["ticktext"] == tree["ivl"]
    assert yaxis["title"]["text"] == "Leaves (rows, or merged rows in parentheses)"
    assert figure["layout"]["title"]["text"] == "Dendrogram (ward, euclidean)"


@pytest.mark.parametrize(
    ("method", "metric", "scipy_metric"),
    [
        ("average", "manhattan", "cityblock"),
        ("complete", "cosine", "cosine"),
        ("single", "euclidean", "euclidean"),
    ],
)
def test_the_linkage_and_metric_are_scipys(
    client, notebook, dataset_1, method, metric, scipy_metric
):
    explorer_id = _explore(client, notebook, {"linkage": method, "metric": metric})

    heights = _dendrogram_heights(client, explorer_id)

    np.testing.assert_allclose(
        heights, _last_merges(_iris(dataset_1).to_numpy(), method, scipy_metric)
    )


def test_ward_takes_only_the_euclidean_metric(client, notebook):
    response = _post(client, notebook, {"linkage": "ward", "metric": "cosine"})

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "The 'ward' linkage only takes the 'euclidean' metric. Choose "
        "'euclidean', or another linkage to use this metric."
    )


def test_the_ward_message_is_in_the_language_of_the_request(client, notebook):
    response = client.post(
        "/api/v1/explorer/",
        json={
            "notebook_id": notebook["id"],
            "exploration_type": "DendrogramExplorer",
            "columns": [{"columnName": name} for name in IRIS_NUMERIC],
            "parameters": {**DEFAULTS, "metric": "manhattan"},
        },
        headers={"Accept-Language": "es"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "El enlace 'ward' solo admite la métrica 'euclidean'. Elige "
        "'euclidean', u otro enlace para usar esta métrica."
    )


def test_the_form_gets_the_ward_rule_on_the_metric(client):
    schema = client.get("/api/v1/component/DendrogramExplorer/").json()["schema"]

    (rule,) = schema["x-dashai-rules"]
    assert rule["id"] == "dendrogram.ward_takes_euclidean"
    assert rule["targets"] == ["metric"]


@pytest.mark.parametrize("linkage", ["complete", "average", "single"])
def test_other_linkages_take_the_cosine_metric(client, notebook, linkage):
    response = _post(client, notebook, {"linkage": linkage, "metric": "cosine"})

    assert response.status_code == 201, response.text


def test_the_sample_cap_has_a_hard_limit(client, notebook):
    response = _post(client, notebook, {"max_samples": 10_001})

    assert response.status_code == 400


def test_a_larger_dataset_is_subsampled_and_the_axis_says_so(
    client, notebook, dataset_1
):
    explorer_id = _explore(client, notebook, {"max_samples": 100, "random_state": 3})

    heights = _dendrogram_heights(client, explorer_id)
    figure = _layout(client, explorer_id)

    sample = _iris(dataset_1).sample(n=100, random_state=3)
    np.testing.assert_allclose(
        heights, _last_merges(sample.to_numpy(), "ward", "euclidean")
    )
    # A leaf that is one row names that row of the dataset, not its place in
    # the sample.
    single_rows = [
        leaf for leaf in figure["layout"]["yaxis"]["ticktext"] if "(" not in leaf
    ]
    assert single_rows
    assert {int(leaf) for leaf in single_rows} <= set(sample.index)
    assert figure["layout"]["yaxis"]["title"]["text"] == (
        "Leaves (random sample of 100 of 150 rows)"
    )


def test_missing_values_are_refused(client, notebook_with_nan):
    explorer_id = _post(client, notebook_with_nan, {}, columns=["a", "b"]).json()["id"]

    with pytest.raises(JobError) as raised:
        ExplorerJob(explorer_id=explorer_id).run()

    assert str(raised.value) == (
        "Dendrogram cannot use rows with missing values in the selected "
        "columns. Remove or fill them first."
    )


def test_a_dendrogram_saved_without_columns_must_be_created_again(client, notebook):
    explorer_id = _post(client, notebook, {}).json()["id"]
    # As every dendrogram saved when it drew the Clustering converter's tree,
    # which took no column.
    with client.app.container["session_factory"]() as db:
        db.get(Explorer, explorer_id).columns = []
        db.commit()

    with pytest.raises(JobError) as raised:
        ExplorerJob(explorer_id=explorer_id).run()

    assert str(raised.value) == (
        "This dendrogram was created when Dendrogram drew the tree of the "
        "Clustering converter, and it has no selected columns. Create the "
        "exploration again, selecting the columns to build the tree from."
    )
    assert _explorer(client, explorer_id).status == ExplorerStatus.ERROR


def _dataset(rows: dict) -> DashAIDataset:
    return DashAIDataset(
        table=pa.table(rows),
        types={name: Float(pa.float64()) for name in rows},
    )


@pytest.mark.parametrize(
    ("metric", "rows", "hint"),
    [
        (
            "cosine",
            {"a": [0.0, 1.0, 2.0], "b": [0.0, 1.0, 0.5]},
            "the cosine distance is undefined for a row whose values are all "
            "zero; choose another metric or leave those rows out",
        ),
        (
            "euclidean",
            {"a": [np.inf, 1.0, 2.0], "b": [0.0, 1.0, 0.5]},
            "check the selected columns for infinite values",
        ),
    ],
)
def test_a_distance_that_is_not_finite_is_refused(metric, rows, hint):
    explorer = DendrogramExplorer(linkage="average", metric=metric)
    info = SimpleNamespace(columns=[{"columnName": "a"}, {"columnName": "b"}])

    with pytest.raises(ValueError, match="cannot measure") as raised:
        explorer.launch_exploration(_dataset(rows), info)

    assert str(raised.value) == (
        f"Dendrogram cannot measure the {metric} distance between some rows: {hint}."
    )
