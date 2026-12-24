"""Regression net for predicting with clustering runs (CLUSTERING_CHANGES §8).

Written against ``feat/clustering-session-scaling`` before clustering learns to
predict, and asserted against that implementation, so every change the PR
makes to it is either kept or edited here on purpose and recorded in §9.

It pins what must survive (the metrics each model is scored with, the labels
the converter gives the rows it was fitted on) and what changes on purpose
(the converter labelling other rows of the same length, the partitions a
``full`` run offers to predict on, exporting a clustering run).
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sklearn.metrics import (
    calinski_harabasz_score,
    davies_bouldin_score,
    silhouette_score,
)

from DashAI.back.converters.clustering.clustering import Clustering
from DashAI.back.dataloaders.classes.dashai_dataset import (
    load_dataset,
    to_dashai_dataset,
    transform_dataset_with_schema,
)
from DashAI.back.dependencies.database.models import Prediction, Run
from DashAI.back.job.predict_job import PredictJob
from tests.back.api.test_model_job_clustering_net import (
    NUMERIC_SCHEMA,
    _blobs_frame,
    _create_dataset,
    _create_session,
    _get,
    _metric_rows,
    _partition,
    _scaled_blobs,
    _train,
)

MODELS = [
    ("KMeansClustering", {"n_clusters": 3, "random_state": 0}),
    ("GaussianMixtureClustering", {"n_components": 3, "random_state": 0}),
    ("DBSCANClustering", {"eps": 0.5, "min_samples": 5}),
    ("FaissKMeansClustering", {"n_clusters": 3, "random_state": 0}),
]


@pytest.fixture(scope="module", name="dataset_id")
def fixture_dataset_id(client: TestClient, tmp_path_factory) -> int:
    directory = tmp_path_factory.mktemp("clustering_prediction_net")
    _blobs_frame().to_csv(directory / "blobs.csv", index=False)
    return _create_dataset(client, directory / "blobs.csv", "blobs", NUMERIC_SCHEMA)


@pytest.fixture(scope="module", name="session_id")
def fixture_session_id(client: TestClient, dataset_id: int) -> int:
    return _create_session(client, dataset_id, "prediction net", ["hours", "score"])


@pytest.mark.parametrize(("model", "params"), MODELS, ids=lambda v: str(v))
def test_each_model_is_scored_on_the_labels_of_its_fit(
    client, session_id, model, params
):
    """The metrics are those of the labels the saved model keeps for its fit.

    Must survive slice 1, where scoring stops handing the features back to
    the model and reads the labels of the fit instead.
    """
    run_id = _train(client, session_id, model, params)
    run = _get(client, Run, run_id)
    model_class = client.app.container["component_registry"][model]["class"]
    labels = np.asarray(model_class.load(run.run_path).get_cluster_labels())
    scaled = _scaled_blobs()

    expected = {
        "Silhouette": silhouette_score(scaled, labels),
        "DaviesBouldin": davies_bouldin_score(scaled, labels),
        "CalinskiHarabasz": calinski_harabasz_score(scaled, labels),
    }
    stored = {row.name: row.value for row in _metric_rows(client, run_id)}
    assert stored == pytest.approx(expected, rel=1e-9)


def _numbers(frame: pd.DataFrame):
    schema = {column: {"type": "Float", "dtype": "float64"} for column in frame}
    return transform_dataset_with_schema(to_dashai_dataset(frame), schema)


@pytest.mark.parametrize(
    ("algorithm", "params"),
    [
        ("KMeansClustering", {"n_clusters": 3, "random_state": 0}),
        ("DBSCANClustering", {"eps": 5.0, "min_samples": 5}),
    ],
    ids=["kmeans", "dbscan"],
)
def test_the_converter_keeps_the_labels_of_the_rows_it_was_fitted_on(algorithm, params):
    data = _numbers(_blobs_frame())
    converter = Clustering(algorithm=algorithm, algorithm_params=params)
    converter.fit(data)

    labels = converter.transform(data).to_pandas()["cluster"].to_numpy()

    assert list(labels) == list(np.asarray(converter._model.get_cluster_labels()))
    assert len(_partition(labels)) == 3


def test_the_converter_refuses_other_rows_of_the_same_length():
    """Inverted on purpose in slice 5 (B6).

    Before, DBSCAN in the converter gave other rows of the same length (the
    same rows shuffled) the labels of the fit, in silence. Now the converter
    recognises the rows of the fit by their content and refuses any other to
    a model that cannot assign them.
    """
    data = _numbers(_blobs_frame())
    converter = Clustering(
        algorithm="DBSCANClustering",
        algorithm_params={"eps": 5.0, "min_samples": 5},
    )
    converter.fit(data)

    shuffled = _blobs_frame().sample(frac=1.0, random_state=1).reset_index(drop=True)
    with pytest.raises(ValueError, match="only labels the rows it was fitted on"):
        converter.transform(_numbers(shuffled))


def test_a_full_run_offers_the_whole_dataset_to_predict_on(
    client, session_id, dataset_id
):
    """Replaced on purpose in slice 3 (decision 11, B8).

    Before, the empty splits payload of a ``full`` session fell back to
    ``HoldoutSplitter``, which found no indexes in the run and offered
    nothing (``[]``). Now the strategy decides: the whole dataset is the only
    set of rows, a named partition is refused before the row exists, and
    ``all`` predicts every row.
    """
    run_id = _train(client, session_id, "KMeansClustering", MODELS[0][1])

    response = client.get(f"/api/v1/predict/splits/{run_id}")

    assert response.status_code == 200, response.text
    assert response.json()["splits"] == [{"name": "all", "rows": 90}]

    refused = client.post(
        "/api/v1/predict/",
        json={"run_id": run_id, "dataset_id": dataset_id, "split": "test"},
    )
    assert refused.status_code == 422
    assert refused.json()["detail"] == (
        "FullDatasetEvaluationStrategy fits on the whole dataset and makes no "
        "partitions: predict on all of its rows."
    )

    created = client.post(
        "/api/v1/predict/",
        json={"run_id": run_id, "dataset_id": dataset_id, "split": "all"},
    )
    assert created.status_code == 200, created.text
    PredictJob(prediction_id=created.json()["id"]).run()
    prediction = _get(client, Prediction, created.json()["id"])
    saved = load_dataset(str(Path(prediction.results_path) / "dataset"))
    assert len(saved) == 90


def test_a_clustering_run_that_predicts_exports_a_package_that_predicts(
    client, session_id, dataset_id, tmp_path
):
    """Replaced on purpose in slice 4 (decision 9, B5).

    Before, the export answered 200 with ``output_columns: []`` and wrote a
    package whose ``predict`` failed on ``output_columns[0]``. Now a K-Means
    run exports a package that predicts, with its session's scaler, the
    clusters the app predicts.
    """
    from DashAI import load_model

    run_id = _train(client, session_id, "KMeansClustering", MODELS[0][1])
    response = client.get(f"/api/v1/run/{run_id}/export")
    assert response.status_code == 200, response.text
    package = tmp_path / "run.dashai-model"
    package.write_bytes(response.content)

    rows = _blobs_frame()
    predicted = load_model(str(package)).predict(rows)

    created = client.post(
        "/api/v1/predict/", json={"run_id": run_id, "dataset_id": dataset_id}
    )
    PredictJob(prediction_id=created.json()["id"]).run()
    prediction = _get(client, Prediction, created.json()["id"])
    in_app = load_dataset(str(Path(prediction.results_path) / "dataset"))["cluster"]
    assert predicted == in_app


def test_a_clustering_run_that_cannot_predict_is_not_exported(client, session_id):
    """Replaced on purpose in slice 4 (B5): 409 with the reason."""
    run_id = _train(client, session_id, "DBSCANClustering", MODELS[2][1])

    response = client.get(f"/api/v1/run/{run_id}/export")

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "DBSCANClustering only labels the rows it was fitted on, so it cannot "
        "predict new ones."
    )
