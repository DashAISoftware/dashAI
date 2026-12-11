"""Regression net for the clustering explorers, before they read a label column.

Written against ``develop`` before the clustering explorers stop reading the
report of the last ``Clustering`` converter and take the label column through
a SET COLUMN instead. What a user sees is asserted through the results
endpoint, as the explorer card reads it:

- the numbers that must survive the change, each one checked against sklearn
  or pandas on the iris features and the KMeans labels;
- what changes on purpose (ClusteringProfile rendered as text, Dendrogram
  heights read from the report, the declared metadata), so that each change
  shows up as a deliberate edit of this file;
- explorations whose explorer is gone: stored results keep loading, a missing
  result is a 409.
"""

import base64
import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_samples

from DashAI.back.core.enums.status import ExplorerStatus
from DashAI.back.dataloaders.classes.dashai_dataset import load_dataset
from DashAI.back.dependencies.database.models import Explorer
from DashAI.back.exploration.artifact_store import write_artifacts
from DashAI.back.job.base_job import JobError
from DashAI.back.job.explorer_job import ExplorerJob
from tests.back.api.test_clustering_notebook_net import (
    AGGLOMERATIVE,
    IRIS_NUMERIC,
    _create_explorer,
    _explorer,
    _run_clustering,
    create_notebook,  # noqa: F401 - the ``notebook`` fixture
)

CLUSTERING_EXPLORERS = [
    "ClusterDistributionExplorer",
    "ClusteringHeatmapExplorer",
    "ClusteringProfileExplorer",
    "ClusteringScatterExplorer",
    "DendrogramExplorer",
    "SilhouettePlotExplorer",
]


def _iris(dataset_1) -> pd.DataFrame:
    return load_dataset(f"{dataset_1.file_path}/dataset").to_pandas()[IRIS_NUMERIC]


def _kmeans_labels(dataset_1) -> np.ndarray:
    return KMeans(n_clusters=3, random_state=0).fit_predict(_iris(dataset_1))


#: The label column the converter adds, set apart from the scope.
CLUSTER_TARGET = {
    "idx": 6,
    "columnName": "cluster",
    "valueType": "Integer",
    "dataType": "int64",
}


def _explore(
    client, notebook_id, exploration_type, columns, params, target=None
) -> int:
    explorer_id = _create_explorer(
        client, notebook_id, exploration_type, columns, params
    )
    if target is not None:
        with client.app.container["session_factory"]() as db:
            db.get(Explorer, explorer_id).target = target
            db.commit()
    ExplorerJob(explorer_id=explorer_id).run()
    assert _explorer(client, explorer_id).status == ExplorerStatus.FINISHED
    return explorer_id


def _artifacts(client, explorer_id) -> list:
    response = client.post(
        f"/api/v1/explorer/{explorer_id}/results/", json={"options": {}}
    )
    assert response.status_code == 200, response.text
    return response.json()


def _decode(value):
    """Undo plotly's typed-array encoding (``{"dtype", "bdata", "shape"}``)."""
    if isinstance(value, dict) and "bdata" in value:
        array = np.frombuffer(base64.b64decode(value["bdata"]), dtype=value["dtype"])
        if "shape" in value:
            array = array.reshape([int(n) for n in str(value["shape"]).split(",")])
        return array
    if isinstance(value, dict):
        return {key: _decode(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_decode(item) for item in value]
    return value


def _figure(client, explorer_id):
    """The figure the card renders: its traces, each as attributes."""
    (artifact,) = _artifacts(client, explorer_id)
    assert artifact["type"] == "plotly"
    figure = _decode(json.loads(artifact["payload"]))
    return SimpleNamespace(
        data=[
            SimpleNamespace(**{"name": None, "mode": None, **trace})
            for trace in figure["data"]
        ]
    )


# --------------------------------------------------------------------------- #
# Numbers that must survive
# --------------------------------------------------------------------------- #


def test_the_silhouette_plot_draws_sklearn_samples(client, notebook, dataset_1):
    _run_clustering(client, notebook)
    explorer_id = _explore(
        client,
        notebook["id"],
        "SilhouettePlotExplorer",
        IRIS_NUMERIC,
        {},
        CLUSTER_TARGET,
    )

    figure = _figure(client, explorer_id)

    labels = _kmeans_labels(dataset_1)
    scores = silhouette_samples(_iris(dataset_1), labels)
    assert [trace.name for trace in figure.data] == [
        "Cluster 0",
        "Cluster 1",
        "Cluster 2",
    ]
    for trace, label in zip(figure.data, range(3), strict=True):
        # Each band is closed at zero on both ends.
        drawn = np.asarray(trace.x)[1:-1]
        np.testing.assert_allclose(drawn, np.sort(scores[labels == label]))


@pytest.mark.parametrize("plot_type", ["violin", "box"])
def test_the_distribution_draws_each_feature_per_cluster(
    client, notebook, dataset_1, plot_type
):
    _run_clustering(client, notebook)
    explorer_id = _explore(
        client,
        notebook["id"],
        "ClusterDistributionExplorer",
        IRIS_NUMERIC,
        {"plot_type": plot_type},
        CLUSTER_TARGET,
    )

    figure = _figure(client, explorer_id)

    frame = _iris(dataset_1)
    labels = _kmeans_labels(dataset_1)
    expected = [
        (str(label), frame.loc[labels == label, feature].tolist())
        for feature in IRIS_NUMERIC
        for label in range(3)
    ]
    drawn = [(trace.name, list(trace.y)) for trace in figure.data]
    assert drawn == pytest.approx(expected)


@pytest.mark.parametrize("normalize", [False, True])
def test_the_heatmap_draws_the_mean_of_each_cluster(
    client, notebook, dataset_1, normalize
):
    _run_clustering(client, notebook)
    explorer_id = _explore(
        client,
        notebook["id"],
        "ClusteringHeatmapExplorer",
        IRIS_NUMERIC,
        {"normalize": normalize},
        CLUSTER_TARGET,
    )

    figure = _figure(client, explorer_id)

    means = _iris(dataset_1).groupby(_kmeans_labels(dataset_1)).mean()
    if normalize:
        means = (means - means.mean()) / means.std(ddof=0)
    (heatmap,) = figure.data
    assert list(heatmap.x) == IRIS_NUMERIC
    assert list(heatmap.y) == ["0", "1", "2"]
    np.testing.assert_allclose(np.asarray(heatmap.z), means.to_numpy())


def test_the_scatter_projects_the_rows_and_the_cluster_means(
    client, notebook, dataset_1
):
    _run_clustering(client, notebook)
    explorer_id = _explore(
        client,
        notebook["id"],
        "ClusteringScatterExplorer",
        IRIS_NUMERIC,
        {"reduction_method": "pca"},
        CLUSTER_TARGET,
    )

    figure = _figure(client, explorer_id)

    frame = _iris(dataset_1)
    labels = _kmeans_labels(dataset_1)
    pca = PCA(n_components=2, random_state=42)
    coords = pca.fit_transform(frame)
    points = {trace.name: trace for trace in figure.data if trace.mode == "markers"}
    for label in range(3):
        trace = points[str(label)]
        np.testing.assert_allclose(
            np.column_stack([trace.x, trace.y]), coords[labels == label]
        )

    # The mean of each cluster, which for a converged KMeans is its centre:
    # the same points the report's centres gave before the change.
    centres = [points[f"Cluster mean {label}"] for label in range(3)]
    means = pca.transform(frame.groupby(labels).mean())
    np.testing.assert_allclose(
        [[centre.x[0], centre.y[0]] for centre in centres], means, rtol=1e-6
    )


# --------------------------------------------------------------------------- #
# What changes on purpose
# --------------------------------------------------------------------------- #


def test_the_profile_is_a_table_of_the_clusters(client, notebook, dataset_1):
    _run_clustering(client, notebook)
    explorer_id = _explore(
        client,
        notebook["id"],
        "ClusteringProfileExplorer",
        IRIS_NUMERIC,
        {},
        CLUSTER_TARGET,
    )

    (artifact,) = _artifacts(client, explorer_id)

    frame = _iris(dataset_1)
    labels = _kmeans_labels(dataset_1)
    z = (frame.groupby(labels).mean() - frame.mean()) / frame.std()
    rows = []
    for label, size in zip(*np.unique(labels, return_counts=True), strict=True):
        top = z.loc[label].abs().nlargest(3).index
        distinctive = "; ".join(
            f"{feature} {'above' if z.loc[label, feature] > 0 else 'below'} "
            f"average (z = {abs(z.loc[label, feature]):.2f})"
            for feature in top
        )
        rows.append([str(label), int(size), round(100 * size / 150, 1), distinctive])
    assert artifact["type"] == "table"
    assert artifact["payload"]["columns"] == [
        "Cluster",
        "Size",
        "Share (%)",
        "Distinctive features",
    ]
    assert artifact["payload"]["rows"] == rows


def _dendrogram_heights(client, explorer_id):
    """Heights of the merges drawn: the rightmost point of each segment.

    The tree is drawn sideways as one trace whose segments are separated by
    gaps (``None``)."""
    (trace,) = _figure(client, explorer_id).data
    heights, segment = [], []
    for x in trace.x:
        if x is None:
            heights.append(max(segment))
            segment = []
        else:
            segment.append(x)
    return sorted(heights)


def test_the_dendrogram_draws_the_merge_distances(client, notebook, dataset_1):
    explorer_id = _explore(
        client, notebook["id"], "DendrogramExplorer", IRIS_NUMERIC, {}
    )

    heights = _dendrogram_heights(client, explorer_id)

    # Ward on the four iris features, as Agglomerative clustering computes it.
    # Only the last 50 leaves are drawn: the 49 highest merges.
    model = AgglomerativeClustering(n_clusters=3, compute_distances=True)
    model.fit(_iris(dataset_1))
    np.testing.assert_allclose(heights, np.sort(model.distances_)[-49:])


def test_the_merge_heights_no_longer_depend_on_the_converter(
    client, notebook, dataset_1
):
    """The converter used to forward only the parameters it was given, so
    without ``compute_distances`` the dendrogram drew the merge index as the
    height. The tree is now built from the selected columns, whatever ran
    before."""
    _run_clustering(client, notebook, AGGLOMERATIVE)
    explorer_id = _explore(
        client, notebook["id"], "DendrogramExplorer", IRIS_NUMERIC, {}
    )

    heights = _dendrogram_heights(client, explorer_id)

    model = AgglomerativeClustering(n_clusters=3, compute_distances=True)
    model.fit(_iris(dataset_1))
    np.testing.assert_allclose(heights, np.sort(model.distances_)[-49:])


def test_the_clustering_explorers_declare_their_inputs(client):
    registry = client.app.container["component_registry"]
    declared = {}
    for name in CLUSTERING_EXPLORERS:
        explorer = registry[name]["class"]
        metadata = explorer.get_metadata()
        target = metadata["target_column"]
        declared[name] = {
            "requires_converter_report": metadata["requires_converter_report"],
            "requires_converter_class": metadata["requires_converter_class"],
            "requires_algorithm": metadata.get("requires_algorithm"),
            "restricts_to_converter_columns": metadata.get(
                "restricts_to_converter_columns"
            ),
            "input_cardinality": metadata["input_cardinality"],
            "allowed_types": metadata["allowed_types"],
            "target_column": target and (target["allowed_types"], target["required"]),
            "parameters": sorted(explorer.SCHEMA.model_json_schema()["properties"]),
        }

    labelled = {
        "requires_converter_report": False,
        "requires_converter_class": None,
        "requires_algorithm": None,
        "restricts_to_converter_columns": None,
        "target_column": (["Integer", "Categorical"], True),
    }
    numeric = ["Float", "Integer"]
    assert declared == {
        "ClusterDistributionExplorer": {
            **labelled,
            "input_cardinality": {"min": 1},
            "allowed_types": numeric,
            "parameters": ["plot_type"],
        },
        "ClusteringHeatmapExplorer": {
            **labelled,
            "input_cardinality": {"min": 1},
            "allowed_types": numeric,
            "parameters": ["normalize"],
        },
        "ClusteringProfileExplorer": {
            **labelled,
            "input_cardinality": {"min": 1},
            "allowed_types": numeric,
            "parameters": [],
        },
        "ClusteringScatterExplorer": {
            **labelled,
            "input_cardinality": {"min": 2},
            "allowed_types": numeric,
            "parameters": ["reduction_method"],
        },
        "DendrogramExplorer": {
            **labelled,
            "target_column": None,
            "input_cardinality": {"min": 1},
            "allowed_types": numeric,
            "parameters": ["linkage", "max_samples", "metric", "random_state"],
        },
        "SilhouettePlotExplorer": {
            **labelled,
            "input_cardinality": {"min": 1},
            "allowed_types": numeric,
            "parameters": [],
        },
    }


# --------------------------------------------------------------------------- #
# Explorations whose explorer is gone
# --------------------------------------------------------------------------- #


def _finished_row(client, notebook, exploration_type, tmp_path, artifacts=None):
    exploration_path = tmp_path / "exploration.json"
    exploration_path.write_text(json.dumps({"raw": "result"}))
    session_factory = client.app.container["session_factory"]
    with session_factory() as db:
        row = Explorer(
            notebook_id=notebook["id"],
            exploration_type=exploration_type,
            columns=[],
            parameters={},
            name=exploration_type,
            exploration_path=exploration_path.as_posix(),
            status=ExplorerStatus.FINISHED,
        )
        db.add(row)
        db.commit()
        if artifacts is not None:
            row.artifacts_path = write_artifacts(
                tmp_path / f"{row.id}_artifacts.json", artifacts
            )
            db.commit()
        return row.id


def test_stored_results_load_without_their_explorer(client, notebook, tmp_path):
    """ClusterStability is gone: its explorations with stored artifacts still
    render."""
    stored = [{"type": "text", "payload": "stored", "index": 0}]
    explorer_id = _finished_row(
        client, notebook, "ClusterStabilityExplorer", tmp_path, artifacts=stored
    )

    (artifact,) = _artifacts(client, explorer_id)

    assert artifact["type"] == "text"
    assert artifact["payload"] == "stored"


def test_a_result_without_artifacts_and_without_its_explorer_is_a_409(
    client, notebook, tmp_path
):
    explorer_id = _finished_row(client, notebook, "ClusterStabilityExplorer", tmp_path)

    response = client.post(
        f"/api/v1/explorer/{explorer_id}/results/", json={"options": {}}
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Explorer ClusterStabilityExplorer is not installed and this exploration "
        "has no stored results to render"
    )


def test_running_an_exploration_of_a_removed_explorer_fails(client, notebook, tmp_path):
    explorer_id = _finished_row(client, notebook, "ClusterStabilityExplorer", tmp_path)

    with pytest.raises(JobError) as raised:
        ExplorerJob(explorer_id=explorer_id).run()

    assert "ClusterStabilityExplorer" in str(raised.value)
    assert _explorer(client, explorer_id).status == ExplorerStatus.ERROR
