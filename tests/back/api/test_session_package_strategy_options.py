"""Importing a session whose preprocessing its strategy's options derive.

For a full-dataset session the scaling option is the source of truth and the
preprocessing steps follow from it (CLUSTERING_CHANGES §4.1). A file whose two
disagree carries a fitted ``final.pkl`` no option stands for, so the import
refuses it, as it refuses a file written before options existed that has
steps. Files of other strategies are not looked at.
"""

import json
import os

import pytest
from fastapi.testclient import TestClient

from DashAI.back.dependencies.database.models import ModelSession
from DashAI.back.model_package.manifest import ModelPackageError
from tests.back.api.test_model_job_clustering_net import (
    NUMERIC_SCHEMA,
    _blobs_frame,
    _create_dataset,
    _train,
)
from tests.back.api.test_session_package import _build, _counts, _import, _rewrite

KMEANS = {"n_clusters": 3, "random_state": 0}
STANDARD = {
    "component": "StandardScaler",
    "params": {"with_mean": True, "with_std": True},
}
MAX_ABS = {"component": "MaxAbsScaler", "params": {}}


@pytest.fixture(scope="module", name="packages")
def fixture_packages(client: TestClient, tmp_path_factory) -> dict:
    """A trained clustering session per scaling, each exported with its model."""
    directory = tmp_path_factory.mktemp("package_strategy_options")
    _blobs_frame().to_csv(directory / "blobs.csv", index=False)
    dataset_id = _create_dataset(
        client, directory / "blobs.csv", "package options blobs", NUMERIC_SCHEMA
    )
    packages = {}
    for key, scaling in (("standard", STANDARD), ("none", None)):
        response = client.post(
            "/api/v1/model-session/",
            json={
                "dataset_id": dataset_id,
                "task_name": "ClusteringTask",
                "name": f"package options {key}",
                "column_roles": {
                    "features": [
                        {"kind": "raw", "name": column} for column in ("hours", "score")
                    ]
                },
                "train_metrics": [],
                "validation_metrics": [],
                "test_metrics": [],
                "evaluation_strategy": "FullDatasetEvaluationStrategy",
                "strategy_params": {"scaling": scaling},
                "splits": json.dumps({}),
                "preprocessing": [],
            },
        )
        assert response.status_code == 201, response.text
        session_id = response.json()["id"]
        run_id = _train(client, session_id, "KMeansClustering", KMEANS)
        package = directory / f"{key}.dashai"
        _build(client, session_id, [run_id], package)
        packages[key] = package
    return packages


def _imported(client: TestClient, result) -> ModelSession:
    with client.app.container["session_factory"]() as db:
        return db.get(ModelSession, result["session_id"])


def _without_options(recipe):
    del recipe["session"]["strategy_params"]
    for run in recipe["runs"]:
        run.pop("strategy_params", None)
    return recipe


def _refused(client: TestClient, package, message: str) -> None:
    before = _counts(client)
    with pytest.raises(ModelPackageError, match=message) as raised:
        _import(client, package)
    assert type(raised.value) is ModelPackageError
    assert raised.value.code == "invalid_file"
    assert _counts(client) == before


def test_a_consistent_file_imports_with_its_fitted_scaler(client, packages):
    session = _imported(client, _import(client, packages["standard"]))

    assert session.strategy_params == {"scaling": STANDARD}
    assert session.preprocessing_status == "ready"
    assert os.listdir(session.preprocessing_artifacts_path) == ["final.pkl"]


def test_a_file_without_scaling_imports_without_steps(client, packages):
    session = _imported(client, _import(client, packages["none"]))

    assert session.strategy_params == {"scaling": None}
    assert session.preprocessing == {"steps": []}
    assert session.preprocessing_status == "ready"
    assert session.preprocessing_artifacts_path is None


def _with_scaling(scaling):
    def change(recipe):
        recipe["session"]["strategy_params"] = {"scaling": scaling}
        return recipe

    return change


def _with_scope(names):
    def change(recipe):
        (step,) = recipe["session"]["preprocessing"]["steps"]
        step["scope"] = [{"kind": "raw", "name": name} for name in names]
        return recipe

    return change


@pytest.mark.parametrize(
    ("source", "change"),
    [
        # Options that give another scaler than the fitted one.
        ("standard", _with_scaling(MAX_ABS)),
        # Options of no scaling over a fitted scaler.
        ("standard", _with_scaling(None)),
        # The same scaler, fitted on fewer columns than the session's inputs.
        ("standard", _with_scope(["hours"])),
        # A scaler the options do not ask for.
        ("none", _with_scaling(STANDARD)),
    ],
    ids=["other-scaler", "none-over-steps", "fewer-columns", "steps-missing"],
)
def test_options_and_steps_that_disagree_are_refused(
    client, packages, tmp_path, source, change
):
    package = _rewrite(packages[source], tmp_path / "edited.dashai", recipe=change)

    _refused(
        client,
        package,
        "The preprocessing of this FullDatasetEvaluationStrategy session is not "
        "the one its options give",
    )


def test_options_that_do_not_validate_are_refused(client, packages, tmp_path):
    package = _rewrite(
        packages["standard"],
        tmp_path / "invalid.dashai",
        recipe=_with_scaling({"component": "Normalizer", "params": {"norm": "l2"}}),
    )

    _refused(client, package, "'Normalizer' cannot be the scaling of a session")


def test_a_file_from_before_options_without_steps_imports_with_null(
    client, packages, tmp_path
):
    """NULL marks a session created before the change, as it does in the DB."""
    package = _rewrite(
        packages["none"], tmp_path / "old.dashai", recipe=_without_options
    )

    result = _import(client, package)

    with client.app.container["session_factory"]() as db:
        session = db.get(ModelSession, result["session_id"])
        assert session.strategy_params is None
        assert [run.strategy_params for run in session.runs] == [None]
        assert session.preprocessing_status == "ready"


def test_a_file_from_before_options_with_steps_is_refused(client, packages, tmp_path):
    """Its scaling happened inside the run: no step could stand for it."""
    package = _rewrite(
        packages["standard"], tmp_path / "old.dashai", recipe=_without_options
    )

    _refused(
        client,
        package,
        "A session of FullDatasetEvaluationStrategy saved without its options "
        "cannot have preprocessing steps.",
    )
