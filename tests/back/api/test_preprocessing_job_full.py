"""``PreprocessingJob`` on a session whose strategy fits on every row.

Such a session has no splitter, and its splits payload is ``{}``. Read as a
splits payload, ``{}`` is the default holdout, which would fit the scaler on
that holdout's training rows only, while every run of the session is fitted on
all of them. So the job fits ``final.pkl`` alone, on every row
(CLUSTERING_CHANGES §4.1).
"""

import json
import os
import pickle

import numpy as np
import pytest
from fastapi.testclient import TestClient

from DashAI.back.dataloaders.classes.dashai_dataset import load_dataset
from DashAI.back.dependencies.database.models import Dataset, ModelSession
from DashAI.back.job.preprocessing_job import PreprocessingJob
from tests.back.api.test_model_job_clustering_net import (
    N_ROWS,
    NUMERIC_SCHEMA,
    _blobs_frame,
    _create_dataset,
    _get,
)
from tests.back.session_columns import xy_roles

FEATURES = ["hours", "score"]
SCALING = {
    "component": "StandardScaler",
    "params": {"with_mean": True, "with_std": True},
}


@pytest.fixture(scope="module", name="dataset_id")
def fixture_dataset_id(client: TestClient, tmp_path_factory) -> int:
    directory = tmp_path_factory.mktemp("preprocessing_job_full")
    _blobs_frame().to_csv(directory / "blobs.csv", index=False)
    return _create_dataset(
        client, directory / "blobs.csv", "preprocessing full blobs", NUMERIC_SCHEMA
    )


def _store_scaled_session(client: TestClient, dataset_id: int, name: str) -> int:
    """A clustering session with its scaling as its only step."""
    with client.app.container["session_factory"]() as db:
        session = ModelSession(
            dataset_id=dataset_id,
            name=name,
            task_name="ClusteringTask",
            column_roles=xy_roles(FEATURES),
            train_metrics=[],
            validation_metrics=[],
            test_metrics=[],
            evaluation_strategy="FullDatasetEvaluationStrategy",
            strategy_params={"scaling": SCALING},
            splits=json.dumps({}),
            preprocessing={
                "steps": [
                    {
                        "converter": "StandardScaler",
                        "params": SCALING["params"],
                        "scope": [{"kind": "raw", "name": c} for c in FEATURES],
                    }
                ]
            },
            preprocessing_status="pending",
        )
        db.add(session)
        db.commit()
        return session.id


def test_the_scaler_is_fitted_once_on_every_row(client: TestClient, dataset_id: int):
    session_id = _store_scaled_session(client, dataset_id, "full preprocessing")

    PreprocessingJob(model_session_id=session_id).run()

    session = _get(client, ModelSession, session_id)
    assert session.preprocessing_status == "ready"
    assert session.preprocessing_error is None
    assert os.listdir(session.preprocessing_artifacts_path) == ["final.pkl"]
    assert session.column_roles["features"]["columns"] == FEATURES

    with open(
        os.path.join(session.preprocessing_artifacts_path, "final.pkl"), "rb"
    ) as f:
        preprocessor = pickle.load(f)
    stored = _get(client, Dataset, dataset_id)
    dataset = load_dataset(f"{stored.file_path}/dataset")
    scaled = preprocessor.transform_dataset(dataset).to_pandas()[FEATURES].to_numpy()

    # Centred and scaled with the statistics of all the rows, not of a part.
    assert scaled.shape == (N_ROWS, 2)
    np.testing.assert_allclose(scaled.mean(axis=0), 0.0, atol=1e-12)
    np.testing.assert_allclose(scaled.std(axis=0), 1.0, rtol=1e-12)
