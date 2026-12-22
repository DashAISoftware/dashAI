"""Predicting with clustering runs, through the API.

The run, its availability and its prediction, as the front sees them: the
runs API says whether a run can predict and into which column, the prediction
endpoints refuse before creating anything, and the job writes the cluster of
each row next to it.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from DashAI.back.core.enums.status import PredictionStatus
from DashAI.back.dataloaders.classes.dashai_dataset import load_dataset
from DashAI.back.dependencies.database.models import Prediction, Run
from DashAI.back.job.base_job import JobError
from DashAI.back.job.model_job import ModelJob
from DashAI.back.job.predict_job import PredictJob
from DashAI.back.models.scikit_learn.kmeans_clustering import KMeansClustering
from tests.back.api.test_model_job_clustering_net import (
    NUMERIC_SCHEMA,
    _blobs_frame,
    _create_dataset,
    _create_run,
    _create_session,
    _get,
    _store_session,
    _train,
)

KMEANS = {"n_clusters": 3, "random_state": 0}
SCALINGS = {
    "standard": {
        "component": "StandardScaler",
        "params": {"with_mean": True, "with_std": True},
    },
    "min-max": {
        "component": "MinMaxScaler",
        "params": {"min_range": 0, "max_range": 1, "clip": False},
    },
    "max-abs": {"component": "MaxAbsScaler", "params": {}},
    "none": None,
}
TRAINED_BEFORE = (
    "This run's session was created before sessions stored their scaling: its "
    "runs scale their features during training and do not save it, so new rows "
    "cannot be put in the same space. Create a new session to predict with this "
    "model."
)


@pytest.fixture(scope="module", name="dataset_id")
def fixture_dataset_id(client: TestClient, tmp_path_factory) -> int:
    directory = tmp_path_factory.mktemp("clustering_prediction")
    _blobs_frame().to_csv(directory / "blobs.csv", index=False)
    return _create_dataset(client, directory / "blobs.csv", "blobs", NUMERIC_SCHEMA)


@pytest.fixture(scope="module", name="session_id")
def fixture_session_id(client: TestClient, dataset_id: int) -> int:
    return _create_session(client, dataset_id, "prediction", ["hours", "score"])


def _session_with_scaling(client, dataset_id, name, scaling) -> int:
    response = client.post(
        "/api/v1/model-session/",
        json={
            "dataset_id": dataset_id,
            "task_name": "ClusteringTask",
            "name": name,
            "column_roles": {
                "features": [
                    {"kind": "raw", "name": column} for column in ("hours", "score")
                ]
            },
            "train_metrics": [],
            "validation_metrics": [],
            "test_metrics": [],
            "evaluation_strategy": "FullDatasetEvaluationStrategy",
            "splits": json.dumps({}),
            "preprocessing": [],
            "strategy_params": {"scaling": scaling},
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _predict(client, run_id, dataset_id) -> Prediction:
    response = client.post(
        "/api/v1/predict/", json={"run_id": run_id, "dataset_id": dataset_id}
    )
    assert response.status_code == 200, response.text
    prediction_id = response.json()["id"]
    PredictJob(prediction_id=prediction_id).run()
    return _get(client, Prediction, prediction_id)


def _saved(prediction: Prediction):
    return load_dataset(str(Path(prediction.results_path) / "dataset"))


@pytest.mark.parametrize("scaling", SCALINGS.values(), ids=SCALINGS.keys())
def test_predicting_the_training_rows_gives_back_their_labels(
    client, dataset_id, scaling
):
    """The session's ``final.pkl`` is applied to the rows before the model.

    The model was fitted on the scaled rows, so predicting the training rows
    gives exactly the labels of the fit only if they reach it scaled the same
    way. With no scaling, the rows reach it raw, as it was fitted.
    """
    session_id = _session_with_scaling(
        client, dataset_id, f"labels back {scaling}", scaling
    )
    run_id = _train(client, session_id, "KMeansClustering", KMEANS)
    run = _get(client, Run, run_id)
    labels = KMeansClustering.load(run.run_path).get_cluster_labels()

    prediction = _predict(client, run_id, dataset_id)

    assert prediction.status == PredictionStatus.FINISHED
    assert _saved(prediction)["cluster"] == [int(label) for label in labels]


def test_a_run_says_it_can_predict_and_into_which_column(client, session_id):
    run_id = _train(client, session_id, "KMeansClustering", KMEANS)

    by_id = client.get(f"/api/v1/run/{run_id}").json()
    listed = client.get("/api/v1/run/", params={"model_session_id": session_id})

    expected = {"available": True, "reason": None, "detail": None, "column": "cluster"}
    assert by_id["prediction"] == expected
    assert next(r for r in listed.json() if r["id"] == run_id)["prediction"] == (
        expected
    )
    assert "model_session" not in by_id


def test_a_run_of_a_model_that_cannot_assign_new_rows_says_why(client, session_id):
    run_id = _train(client, session_id, "DBSCANClustering", {"eps": 0.5})

    prediction = client.get(f"/api/v1/run/{run_id}").json()["prediction"]

    assert prediction["available"] is False
    assert prediction["reason"] == "model_cannot_predict"
    assert prediction["column"] == "cluster"


def _age(client, run_id) -> None:
    """Make a run look trained before the session stored its scaling."""
    with client.app.container["session_factory"]() as db:
        db.get(Run, run_id).strategy_params = None
        db.commit()


def test_a_run_of_a_session_stored_before_the_scaling_stays_refused(client, dataset_id):
    """A ``full`` run with no recorded options cannot predict.

    Its session was stored before sessions stored their scaling, so training
    the run again scales inside the run as it always did and still records no
    options: it stays refused. A new session on the same data predicts.
    """
    session_id = _store_session(
        client, dataset_id, "prediction stored session", ["hours", "score"]
    )
    run_id = _train(client, session_id, "KMeansClustering", KMEANS)
    assert _get(client, Run, run_id).strategy_params is None

    prediction = client.get(f"/api/v1/run/{run_id}").json()["prediction"]
    assert prediction["reason"] == "trained_before_session_scaling"
    response = client.post(
        "/api/v1/predict/", json={"run_id": run_id, "dataset_id": dataset_id}
    )
    assert response.status_code == 422
    assert response.json()["detail"] == TRAINED_BEFORE
    with client.app.container["session_factory"]() as db:
        assert db.query(Prediction).filter(Prediction.run_id == run_id).count() == 0

    ModelJob(run_id=run_id).run()

    prediction = client.get(f"/api/v1/run/{run_id}").json()["prediction"]
    assert prediction["reason"] == "trained_before_session_scaling"

    new_session_id = _create_session(
        client, dataset_id, "prediction new session", ["hours", "score"]
    )
    new_run_id = _train(client, new_session_id, "KMeansClustering", KMEANS)
    assert client.get(f"/api/v1/run/{new_run_id}").json()["prediction"]["available"]
    assert _predict(client, new_run_id, dataset_id).status == (
        PredictionStatus.FINISHED
    )


def test_the_job_refuses_a_row_created_before_the_api_refused_it(
    client, session_id, dataset_id
):
    """The job's last line: a row created some other way ends in ERROR."""
    run_id = _train(client, session_id, "DBSCANClustering", {"eps": 0.5})
    with client.app.container["session_factory"]() as db:
        row = Prediction(run_id=run_id, dataset_id=dataset_id)
        db.add(row)
        db.commit()
        prediction_id = row.id

    with pytest.raises(JobError, match="only labels the rows it was fitted on"):
        PredictJob(prediction_id=prediction_id).run()

    prediction = _get(client, Prediction, prediction_id)
    assert prediction.status == PredictionStatus.ERROR
    assert prediction.results_path is None


def test_a_feature_named_cluster_keeps_its_name_and_the_prediction_takes_another(
    client, tmp_path
):
    frame = _blobs_frame().rename(columns={"hours": "cluster"})
    frame.to_csv(tmp_path / "named.csv", index=False)
    schema = {
        "cluster": {"type": "Float", "dtype": "float64"},
        "score": {"type": "Float", "dtype": "float64"},
    }
    dataset_id = _create_dataset(client, tmp_path / "named.csv", "named", schema)
    session_id = _create_session(client, dataset_id, "named", ["cluster", "score"])
    run_id = _create_run(client, session_id, "KMeansClustering", KMEANS)
    ModelJob(run_id=run_id).run()

    column = client.get(f"/api/v1/run/{run_id}").json()["prediction"]["column"]
    saved = _saved(_predict(client, run_id, dataset_id))

    assert column == "cluster_1"
    assert saved.column_names == ["cluster", "score", "cluster_1"]
    assert np.allclose(saved["cluster"], frame["cluster"])
    assert pd.Series(saved["cluster_1"]).nunique() == 3


def test_a_run_trained_before_the_scaling_was_stored_is_not_exported(
    client, session_id
):
    """B5: its package could not put new rows in the space it was fitted in."""
    run_id = _train(client, session_id, "KMeansClustering", KMEANS)
    _age(client, run_id)

    response = client.get(f"/api/v1/run/{run_id}/export")

    assert response.status_code == 409
    assert response.json()["detail"] == TRAINED_BEFORE


def test_a_run_whose_availability_cannot_be_decided_does_not_break_the_list(
    client, session_id, monkeypatch
):
    """Served without ``prediction``; the other runs keep theirs."""
    import DashAI.back.job.prediction_availability as availability_module

    run_id = _train(client, session_id, "KMeansClustering", KMEANS)

    def fail(*args, **kwargs):
        raise NotImplementedError("a plugin task without its translation")

    monkeypatch.setattr(availability_module, "prediction_availability", fail)
    response = client.get("/api/v1/run/", params={"model_session_id": session_id})

    assert response.status_code == 200, response.text
    assert "prediction" not in next(r for r in response.json() if r["id"] == run_id)
