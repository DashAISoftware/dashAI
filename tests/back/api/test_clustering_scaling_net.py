"""Regression net for the scaling of a clustering session, before it changes.

Written against ``develop`` ``91520353f``, before scaling leaves
``PrepareWithoutTargetUnit`` and becomes the session's declared preprocessing
(CLUSTERING_CHANGES §4). ``test_model_job_clustering_net.py`` already pins the
runs of a session created through the API, and
``test_session_preprocessing_net.py`` the artifacts a holdout and a K-fold
session fit on their training rows. This pins what neither does:

- how the evaluation strategies are served to the frontend: today none of
  them is a configurable object, so none carries a schema;
- a clustering session written straight to the database, the way every
  session created before the change is stored, and how its run is scaled;
- a clustering session exported and imported back.

The first two are edited on purpose by slices 1 and 5 of the PR; the third
must keep passing (slices 2 and 4 extended what it compares).
"""

import os

import pytest
from fastapi.testclient import TestClient
from sklearn.metrics import calinski_harabasz_score, silhouette_score

from DashAI.back.core.enums.status import RunStatus
from DashAI.back.dependencies.database.models import ModelSession, Run
from DashAI.back.models.scikit_learn.kmeans_clustering import KMeansClustering
from DashAI.back.session_package.export import SESSION_FIELDS, build_session_package
from DashAI.back.session_package.load import import_session_package
from tests.back.api.test_model_job_clustering_net import (
    NUMERIC_SCHEMA,
    _blobs_frame,
    _create_dataset,
    _create_session,
    _get,
    _metric_rows,
    _partition,
    _scaled_blobs,
    _store_session,
    _train,
)

KMEANS = {"n_clusters": 3, "random_state": 0}


@pytest.fixture(scope="module", name="dataset_id")
def fixture_dataset_id(client: TestClient, tmp_path_factory) -> int:
    directory = tmp_path_factory.mktemp("clustering_scaling_net")
    _blobs_frame().to_csv(directory / "blobs.csv", index=False)
    return _create_dataset(
        client, directory / "blobs.csv", "scaling net blobs", NUMERIC_SCHEMA
    )


# --------------------------------------------------------------------------- #
# How the strategies are served
# --------------------------------------------------------------------------- #


def test_only_the_full_dataset_strategy_declares_options(client: TestClient):
    """Edited on purpose in slice 1: before it, no strategy was a configurable
    object and every one was served with ``schema`` None."""
    response = client.get(
        "/api/v1/component/", params={"select_types": ["EvaluationStrategy"]}
    )
    assert response.status_code == 200, response.text
    served = {
        component["name"]: (
            component["configurable_object"],
            sorted(component["schema"]["properties"]),
        )
        for component in response.json()
    }

    assert served.pop("FullDatasetEvaluationStrategy") == (True, ["scaling"])
    assert served
    assert all(value == (True, []) for value in served.values()), served


# --------------------------------------------------------------------------- #
# A session stored before the change
# --------------------------------------------------------------------------- #


def test_a_session_stored_before_the_change_keeps_standardising_in_the_run(
    client: TestClient, dataset_id: int
):
    """A session stored before options existed trains as it always did.

    Its runs standardised inside ``PrepareWithoutTargetUnit``, and re-training
    one, or adding a run, must give the labels and metrics that gave, not
    switch it to the raw columns. That scaling is saved nowhere, so the run
    records no options: the prediction stage refuses such a run.
    """
    session_id = _store_session(
        client, dataset_id, "scaling net stored session", ["hours", "score"]
    )
    session = _get(client, ModelSession, session_id)
    assert session.preprocessing is None
    assert session.preprocessing_artifacts_path is None
    assert session.strategy_params is None

    run_id = _train(client, session_id, "KMeansClustering", KMEANS)
    run = _get(client, Run, run_id)
    assert run.status == RunStatus.FINISHED
    assert run.strategy_params is None

    labels = KMeansClustering.load(run.run_path).get_cluster_labels()
    stored = {row.name: row.value for row in _metric_rows(client, run_id)}
    scaled = _scaled_blobs()
    assert stored["Silhouette"] == pytest.approx(
        silhouette_score(scaled, labels), rel=1e-9
    )
    assert stored["CalinskiHarabasz"] == pytest.approx(
        calinski_harabasz_score(scaled, labels), rel=1e-9
    )
    raw = _blobs_frame()[["hours", "score"]].to_numpy()
    assert stored["Silhouette"] != pytest.approx(
        silhouette_score(raw, labels), rel=1e-6
    )


def test_a_run_records_the_options_of_its_session(client: TestClient, dataset_id: int):
    """Slice 5: what the run trained with, for the prediction stage to read."""
    session_id = _create_session(
        client, dataset_id, "scaling net run options", ["hours", "score"]
    )

    run = _get(client, Run, _train(client, session_id, "KMeansClustering", KMEANS))

    assert run.strategy_params == _get(client, ModelSession, session_id).strategy_params
    assert run.strategy_params == {
        "scaling": {
            "component": "StandardScaler",
            "params": {"with_mean": True, "with_std": True},
        }
    }


# --------------------------------------------------------------------------- #
# A clustering session through a session package
# --------------------------------------------------------------------------- #


def test_a_clustering_session_survives_a_round_trip(
    client: TestClient, dataset_id: int, tmp_path
):
    container = client.app.container
    session_id = _create_session(
        client, dataset_id, "scaling net round trip", ["hours", "score"]
    )
    run_id = _train(client, session_id, "KMeansClustering", KMEANS)
    package = tmp_path / "clustering.dashai"
    build_session_package(
        session_id,
        [run_id],
        True,
        package,
        container["session_factory"],
        container["component_registry"],
    )

    result = import_session_package(
        package,
        container["session_factory"],
        container["component_registry"],
        container["config"],
        container["job_queue"],
        trusted=True,
    )

    with container["session_factory"]() as db:
        original = db.get(ModelSession, session_id)
        imported = db.get(ModelSession, result["session_id"])
        for field in SESSION_FIELDS[1:]:
            assert getattr(imported, field) == getattr(original, field), field
        # Slice 2: the options travel too, on the session and on the run.
        assert imported.strategy_params == original.strategy_params
        assert imported.runs[0].strategy_params == original.runs[0].strategy_params
        assert imported.preprocessing_status == "ready"
        # Edited on purpose in slice 4: the session's scaling is its
        # preprocessing, and the package carries its fitted final.pkl.
        # Before, a clustering session had no artifacts to carry.
        assert os.listdir(imported.preprocessing_artifacts_path) == ["final.pkl"]
        assert (
            imported.preprocessing_artifacts_path
            != original.preprocessing_artifacts_path
        )
        (imported_run,) = imported.runs
        assert imported_run.status == RunStatus.FINISHED
        imported_path = imported_run.run_path
        imported_run_id = imported_run.id

    original_labels = KMeansClustering.load(_get(client, Run, run_id).run_path)
    imported_labels = KMeansClustering.load(imported_path)
    assert _partition(imported_labels.get_cluster_labels()) == _partition(
        original_labels.get_cluster_labels()
    )
    assert sorted(
        (row.name, row.value) for row in _metric_rows(client, imported_run_id)
    ) == sorted((row.name, row.value) for row in _metric_rows(client, run_id))
