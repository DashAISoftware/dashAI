"""The clustering explorers read the cluster of each row from a label column.

The column is set apart from the scope, as the target of a supervised
converter is, and holds the label of each row: the column the ``Clustering``
converter adds, or one the dataset already had. No converter has to run
first, and nothing about the notebook's last converter matters. A label of
``-1`` is noise.

The numbers each explorer draws are pinned in
``test_clustering_explorers_net.py``; this file covers what the label column
changes.
"""

import json

import numpy as np
import pytest
from sklearn.cluster import DBSCAN
from sklearn.metrics import silhouette_samples

from DashAI.back.core.enums.status import ConverterStatus, ExplorerStatus
from DashAI.back.job.base_job import JobError
from DashAI.back.job.converter_job import ConverterJob
from DashAI.back.job.explorer_job import ExplorerJob
from tests.back.api.test_clustering_explorers_net import (
    CLUSTER_TARGET,
    _figure,
    _iris,
)
from tests.back.api.test_clustering_notebook_net import (
    IRIS_NUMERIC,
    _converter_status,
    _create_converter,
    _create_explorer,
    _explorer,
    _notebook_frame,
    _run_clustering,
    create_notebook,  # noqa: F401 - the ``notebook`` fixture
)

LABEL_EXPLORERS = {
    "ClusterDistributionExplorer": {"plot_type": "violin"},
    "ClusteringHeatmapExplorer": {"normalize": True},
    "ClusteringProfileExplorer": {},
    "ClusteringScatterExplorer": {"reduction_method": "pca"},
    "SilhouettePlotExplorer": {},
}

SPECIES_TARGET = {
    "idx": 5,
    "columnName": "Species",
    "valueType": "Categorical",
    "dataType": "string",
}

#: Leaves 17 of the 150 iris rows as noise (checked against sklearn below).
DBSCAN_PARAMS = {
    "algorithm": "DBSCANClustering",
    "algorithm_params": {"eps": 0.5, "min_samples": 5},
    "output_column_name": "cluster",
}


def _post(client, notebook, exploration_type, columns, params, target):
    body = {
        "notebook_id": notebook["id"],
        "exploration_type": exploration_type,
        "columns": [{"columnName": name} for name in columns],
        "parameters": params,
    }
    if target is not None:
        body["target"] = target
    return client.post("/api/v1/explorer/", json=body)


def _explore(client, notebook, exploration_type, params, target) -> int:
    response = _post(client, notebook, exploration_type, IRIS_NUMERIC, params, target)
    assert response.status_code == 201, response.text
    explorer_id = response.json()["id"]
    ExplorerJob(explorer_id=explorer_id).run()
    assert _explorer(client, explorer_id).status == ExplorerStatus.FINISHED
    return explorer_id


# --------------------------------------------------------------------------- #
# No converter required
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("exploration_type", sorted(LABEL_EXPLORERS))
def test_a_label_column_of_the_dataset_is_enough(client, notebook, exploration_type):
    _explore(
        client,
        notebook,
        exploration_type,
        LABEL_EXPLORERS[exploration_type],
        SPECIES_TARGET,
    )


def test_categorical_labels_are_scored_as_clusters(client, notebook, dataset_1):
    explorer_id = _explore(
        client, notebook, "SilhouettePlotExplorer", {}, SPECIES_TARGET
    )

    figure = _figure(client, explorer_id)

    species = _notebook_frame(notebook)["Species"]
    scores = silhouette_samples(_iris(dataset_1), species)
    names = sorted(species.unique())
    assert [trace.name for trace in figure.data] == [f"Cluster {n}" for n in names]
    for trace, name in zip(figure.data, names, strict=True):
        drawn = np.asarray(trace.x)[1:-1]
        np.testing.assert_allclose(drawn, np.sort(scores[species == name]))


@pytest.mark.parametrize("exploration_type", sorted(LABEL_EXPLORERS))
def test_another_converter_after_the_clustering_changes_nothing(
    client, notebook, exploration_type
):
    _run_clustering(client, notebook)
    other = _create_converter(
        client,
        notebook["id"],
        "ColumnRemover",
        {},
        scope={"columns": [{"idx": 5}], "rows": []},
    )
    ConverterJob(converter_id=other).run()
    assert _converter_status(client, other) == ConverterStatus.FINISHED

    _explore(
        client,
        notebook,
        exploration_type,
        LABEL_EXPLORERS[exploration_type],
        # Species is gone, so the cluster column moved up one place.
        {**CLUSTER_TARGET, "idx": 5},
    )


# --------------------------------------------------------------------------- #
# The label column at creation
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("exploration_type", sorted(LABEL_EXPLORERS))
def test_the_label_column_is_required(client, notebook, exploration_type):
    response = _post(
        client,
        notebook,
        exploration_type,
        IRIS_NUMERIC,
        LABEL_EXPLORERS[exploration_type],
        None,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        f"Explorer {exploration_type} requires a target column, set apart from "
        "the selected columns"
    )


def test_a_float_column_is_not_a_label_column(client, notebook):
    response = _post(
        client,
        notebook,
        "ClusteringScatterExplorer",
        IRIS_NUMERIC[:2],
        {"reduction_method": "pca"},
        {"idx": 4, "columnName": "PetalWidthCm"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "The target column 'PetalWidthCm' is Float, and explorer "
        "ClusteringScatterExplorer takes a target of type Integer, Categorical"
    )


def test_the_heatmap_now_averages_the_selected_columns(client, notebook):
    response = _post(
        client,
        notebook,
        "ClusteringHeatmapExplorer",
        [],
        {"normalize": True},
        SPECIES_TARGET,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Selected columns do not satisfy the explorer's type constraints"
    )


# --------------------------------------------------------------------------- #
# Explorations stored before the label column
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("exploration_type", sorted(LABEL_EXPLORERS))
def test_an_exploration_stored_before_must_be_created_again(
    client, notebook, exploration_type
):
    _run_clustering(client, notebook)
    # Written as every clustering exploration was before: no target.
    explorer_id = _create_explorer(
        client,
        notebook["id"],
        exploration_type,
        IRIS_NUMERIC,
        LABEL_EXPLORERS[exploration_type],
    )

    with pytest.raises(JobError) as raised:
        ExplorerJob(explorer_id=explorer_id).run()

    assert str(raised.value) == (
        f"This exploration has no 'Cluster labels' column, which explorer "
        f"{exploration_type} requires: it was created before the explorer took "
        "that column apart from the selected columns. Create the exploration "
        "again to set it."
    )
    assert _explorer(client, explorer_id).status == ExplorerStatus.ERROR


# --------------------------------------------------------------------------- #
# Noise
# --------------------------------------------------------------------------- #


@pytest.fixture(name="dbscan_labels")
def run_dbscan(client, notebook) -> np.ndarray:
    _run_clustering(client, notebook, DBSCAN_PARAMS)
    labels = _notebook_frame(notebook)["cluster"].to_numpy()
    expected = DBSCAN(eps=0.5, min_samples=5).fit_predict(
        _notebook_frame(notebook)[IRIS_NUMERIC]
    )
    np.testing.assert_array_equal(labels, expected)
    assert (labels == -1).sum() == 17
    return labels


def test_noise_is_drawn_last_in_the_distribution(client, notebook, dbscan_labels):
    explorer_id = _explore(
        client,
        notebook,
        "ClusterDistributionExplorer",
        {"plot_type": "box"},
        CLUSTER_TARGET,
    )

    figure = _figure(client, explorer_id)

    clusters = [str(c) for c in sorted(set(dbscan_labels) - {-1})]
    names = [trace.name for trace in figure.data[: len(clusters) + 1]]
    assert names == [*clusters, "Noise"]


def test_noise_gets_no_row_in_the_heatmap(client, notebook, dbscan_labels):
    explorer_id = _explore(
        client,
        notebook,
        "ClusteringHeatmapExplorer",
        {"normalize": False},
        CLUSTER_TARGET,
    )

    (heatmap,) = _figure(client, explorer_id).data

    frame = _notebook_frame(notebook)
    clusters = frame[frame["cluster"] != -1]
    means = clusters.groupby("cluster")[IRIS_NUMERIC].mean()
    assert list(heatmap.y) == [str(c) for c in means.index]
    np.testing.assert_allclose(np.asarray(heatmap.z), means.to_numpy())


def test_noise_has_its_own_silhouette_band(client, notebook, dbscan_labels):
    explorer_id = _explore(
        client, notebook, "SilhouettePlotExplorer", {}, CLUSTER_TARGET
    )

    figure = _figure(client, explorer_id)

    assert figure.data[-1].name == "Noise"
    # Noise is scored as one more group, and its band closes at zero.
    assert len(figure.data[-1].x) == 17 + 2


def test_noise_has_no_mean_in_the_scatter(client, notebook, dbscan_labels):
    explorer_id = _explore(
        client,
        notebook,
        "ClusteringScatterExplorer",
        {"reduction_method": "pca"},
        CLUSTER_TARGET,
    )

    figure = _figure(client, explorer_id)

    clusters = sorted(set(dbscan_labels) - {-1})
    names = {trace.name for trace in figure.data}
    assert "Noise" in names
    assert {n for n in names if n.startswith("Cluster mean")} == {
        f"Cluster mean {c}" for c in clusters
    }


def test_noise_has_its_own_row_in_the_profile(client, notebook, dbscan_labels):
    explorer_id = _explore(
        client, notebook, "ClusteringProfileExplorer", {}, CLUSTER_TARGET
    )

    (artifact,) = client.post(
        f"/api/v1/explorer/{explorer_id}/results/", json={"options": {}}
    ).json()

    clusters = sorted(set(dbscan_labels) - {-1})
    rows = artifact["payload"]["rows"]
    assert [row[0] for row in rows] == [*map(str, clusters), "Noise"]
    assert rows[-1] == ["Noise", 17, round(100 * 17 / 150, 1), ""]
    assert sum(row[1] for row in rows) == 150


def test_a_profile_saved_before_the_table_asks_to_be_created_again(
    client, notebook, tmp_path
):
    """A profile without stored artifacts is backfilled from its result file,
    which held the converter report: it says so instead of failing."""
    from DashAI.back.dependencies.database.models import Explorer

    exploration_path = tmp_path / "profile.json"
    exploration_path.write_text(json.dumps({"algorithm": "KMeansClustering"}))
    with client.app.container["session_factory"]() as db:
        row = Explorer(
            notebook_id=notebook["id"],
            exploration_type="ClusteringProfileExplorer",
            columns=[],
            parameters={},
            exploration_path=exploration_path.as_posix(),
            status=ExplorerStatus.FINISHED,
        )
        db.add(row)
        db.commit()
        explorer_id = row.id

    response = client.post(
        f"/api/v1/explorer/{explorer_id}/results/", json={"options": {}}
    )

    assert response.status_code == 200, response.text
    (artifact,) = response.json()
    assert artifact["type"] == "text"
    assert artifact["payload"] == (
        "This profile was saved before clustering profiles became a table. "
        "Create the exploration again to see it."
    )


def test_the_results_name_no_algorithm(client, notebook):
    """Without the report, the explorer does not know which algorithm ran, so
    the default titles no longer name it."""
    _run_clustering(client, notebook)
    response = _post(
        client,
        notebook,
        "SilhouettePlotExplorer",
        IRIS_NUMERIC,
        {},
        CLUSTER_TARGET,
    )
    explorer_id = response.json()["id"]
    ExplorerJob(explorer_id=explorer_id).run()

    (artifact,) = client.post(
        f"/api/v1/explorer/{explorer_id}/results/", json={"options": {}}
    ).json()

    assert json.loads(artifact["payload"])["layout"]["title"]["text"] == (
        "Silhouette Plot"
    )


# --------------------------------------------------------------------------- #
# A label column the dataset brings
# --------------------------------------------------------------------------- #


def _notebook_from_frame(client, tmp_path, frame, schema, name) -> dict:
    from DashAI.back.dependencies.database.models import Dataset
    from DashAI.back.job.dataset_job import DatasetJob

    # Dataset names are unique, and the database lives for the module.
    name = f"{name} {tmp_path.name}"
    csv_path = tmp_path / "data.csv"
    frame.to_csv(csv_path, index=False)
    with client.app.container["session_factory"]() as db:
        entry = Dataset(name=name, file_path="")
        db.add(entry)
        db.commit()
        db.refresh(entry)
        DatasetJob(
            job_type="DatasetJob",
            kwargs={
                "dataset_id": entry.id,
                "url": "",
                "params": {
                    "dataloader": "CSVDataLoader",
                    "separator": ",",
                    "name": entry.name,
                    "schema": schema,
                },
                "file_path": csv_path,
            },
            db=db,
        ).run()
        dataset_id = entry.id
    response = client.post(
        "/api/v1/notebook/", json={"dataset_id": dataset_id, "name": name}
    )
    assert response.status_code == 201, response.text
    return response.json()


FEATURES_SCHEMA = {
    "a": {"type": "Float", "dtype": "float64"},
    "b": {"type": "Float", "dtype": "float64"},
}
GROUP_TARGET = {"idx": 3, "columnName": "group", "valueType": "Categorical"}


@pytest.fixture(name="notebook_with_gaps")
def create_notebook_with_gaps(client, tmp_path):
    """Categorical labels "c0" to "c2" and "-1", with two rows unlabelled.

    An integer column with a gap is loaded as Float, which the API refuses as
    labels, and so is a CSV column of numbers, so the gaps come in a column of
    names. With few rows per category the loader reads it as Text instead:
    hence 200 rows."""
    import pandas as pd

    rng = np.random.default_rng(seed=0)
    groups = ["c0", "c1", "c2", "-1"] * 50
    frame = pd.DataFrame(
        {
            "a": rng.normal(size=len(groups)),
            "b": rng.normal(size=len(groups)),
            "group": groups,
        }
    )
    frame.loc[[0, 5], "group"] = None
    schema = {**FEATURES_SCHEMA, "group": {"type": "Categorical", "dtype": "string"}}
    return _notebook_from_frame(client, tmp_path, frame, schema, "labels with gaps")


def _explore_ab(client, notebook, exploration_type, params, target=GROUP_TARGET):
    body = {
        "notebook_id": notebook["id"],
        "exploration_type": exploration_type,
        "columns": [{"columnName": "a"}, {"columnName": "b"}],
        "parameters": params,
        "target": target,
    }
    response = client.post("/api/v1/explorer/", json=body)
    assert response.status_code == 201, response.text
    explorer_id = response.json()["id"]
    ExplorerJob(explorer_id=explorer_id).run()
    assert _explorer(client, explorer_id).status == ExplorerStatus.FINISHED
    return explorer_id


def test_unlabelled_rows_are_left_out(client, notebook_with_gaps):
    explorer_id = _explore_ab(
        client, notebook_with_gaps, "ClusteringProfileExplorer", {}
    )

    (artifact,) = client.post(
        f"/api/v1/explorer/{explorer_id}/results/", json={"options": {}}
    ).json()

    rows = artifact["payload"]["rows"]
    # Text order for names, noise last, and no group for the missing labels.
    assert [row[0] for row in rows] == ["c0", "c1", "c2", "Noise"]
    # Rows 0 and 5 had labels c0 and c1: those clusters lose one row each.
    sizes = {row[0]: row[1] for row in rows}
    assert sizes == {"c0": 49, "c1": 49, "c2": 50, "Noise": 50}


def test_the_heatmap_skips_unlabelled_rows_and_noise(client, notebook_with_gaps):
    explorer_id = _explore_ab(
        client, notebook_with_gaps, "ClusteringHeatmapExplorer", {"normalize": False}
    )

    (heatmap,) = _figure(client, explorer_id).data

    assert list(heatmap.y) == ["c0", "c1", "c2"]


@pytest.fixture(name="notebook_all_noise")
def create_notebook_all_noise(client, tmp_path):
    import pandas as pd

    rng = np.random.default_rng(seed=1)
    frame = pd.DataFrame(
        {"a": rng.normal(size=30), "b": rng.normal(size=30), "group": [-1] * 30}
    )
    schema = {**FEATURES_SCHEMA, "group": {"type": "Integer", "dtype": "int64"}}
    return _notebook_from_frame(client, tmp_path, frame, schema, "all noise")


def test_whole_float_labels_keep_their_integer_names():
    """Integer labels read with a gap arrive as floats."""
    import pandas as pd

    from DashAI.back.exploration.clustering_labels import (
        label_names,
        ordered_names,
    )

    names = label_names(pd.Series([2.0, 10.0, -1.0, 9.0]))

    assert names.tolist() == ["2", "10", "Noise", "9"]
    assert ordered_names(names) == ["2", "9", "10", "Noise"]


def test_a_scatter_of_noise_only_draws_no_mean(client, notebook_all_noise):
    explorer_id = _explore_ab(
        client,
        notebook_all_noise,
        "ClusteringScatterExplorer",
        {"reduction_method": "pca"},
    )

    names = [trace.name for trace in _figure(client, explorer_id).data]

    assert names == ["Noise"]
