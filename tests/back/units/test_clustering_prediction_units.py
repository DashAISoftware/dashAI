"""The task names the predicted column and asks the model (CLUSTERING_CHANGES §8).

Decision 4: a clustering task declares the column its predictions are written
to, ``cluster`` and an integer, instead of the units reading
``output_columns[0]``, which a task without a target does not have. A task
with a target keeps writing under its target's name.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from kink import di

from DashAI.back.dataloaders.classes.dashai_dataset import (
    load_dataset,
    to_dashai_dataset,
)
from DashAI.back.models.scikit_learn.dbscan_clustering import DBSCANClustering
from DashAI.back.models.scikit_learn.kmeans_clustering import KMeansClustering
from DashAI.back.tasks.base_task import BaseTask
from DashAI.back.tasks.clustering_task import ClusteringTask
from DashAI.back.tasks.regression_task import RegressionTask
from DashAI.back.tasks.single_series_forecasting_task import (
    SingleSeriesForecastingTask,
)
from DashAI.back.tasks.tabular_classification_task import TabularClassificationTask
from DashAI.back.units.context import ExecutionContext
from DashAI.back.units.predict_unit import PredictUnit
from DashAI.back.units.save_prediction_unit import SavePredictionUnit


def _blobs(seed=0):
    rng = np.random.default_rng(seed)
    centres = [(0.0, 0.0), (10.0, 10.0), (-10.0, 10.0)]
    points = np.vstack([rng.normal(c, 0.1, size=(20, 2)) for c in centres])
    return to_dashai_dataset(pd.DataFrame({"x": points[:, 0], "y": points[:, 1]}))


@pytest.fixture(name="registry")
def fixture_registry():
    di["component_registry"] = {"ClusteringTask": {"class": ClusteringTask}}
    yield
    del di["component_registry"]


@pytest.fixture(name="datasets_path")
def fixture_datasets_path(tmp_path):
    di["config"] = {"DATASETS_PATH": tmp_path / "datasets"}
    yield
    del di["config"]


# --- what each task declares --------------------------------------------------


def test_a_task_with_a_target_writes_under_its_target():
    assert BaseTask.prediction_column(["a", "b"], ["target"]) == "target"
    assert BaseTask.prediction_column(["a", "b"], []) is None


@pytest.mark.parametrize(
    ("inputs", "expected"),
    [
        (["x", "y"], "cluster"),
        (["x", "cluster"], "cluster_1"),
        (["cluster", "cluster_1"], "cluster_2"),
    ],
)
def test_a_clustering_writes_under_cluster_clear_of_its_features(inputs, expected):
    assert ClusteringTask.prediction_column(inputs, []) == expected


@pytest.mark.parametrize(
    ("task_class", "declared"),
    [
        (TabularClassificationTask, None),
        (RegressionTask, {"type": "Float", "dtype": "float64"}),
        (SingleSeriesForecastingTask, {"type": "Float", "dtype": "float64"}),
        (ClusteringTask, {"type": "Integer", "dtype": "int64"}),
    ],
    ids=lambda v: getattr(v, "__name__", str(v)),
)
def test_the_task_declares_the_type_of_the_predicted_column(task_class, declared):
    assert task_class.prediction_column_type() == declared


# --- the units with a clustering ------------------------------------------------


def _predicted(model, rows):
    ctx = ExecutionContext()
    ctx.put("model_input", rows)
    ctx.put("model", model)
    ctx.put("train_dataset", rows)
    PredictUnit(
        task_name="ClusteringTask", input_columns=["x", "y"], output_columns=[]
    )(ctx)
    return ctx


def test_predict_assigns_the_rows_to_the_clusters_of_the_fit(registry):
    model = KMeansClustering(n_clusters=3, random_state=0)
    model.train(_blobs())
    new_rows = _blobs(seed=1)

    y_pred = _predicted(model, new_rows).require("y_pred")

    assert y_pred.dtype == np.int64
    assert list(y_pred) == list(model.assign_clusters(new_rows))


def test_predict_refuses_a_model_that_cannot_assign_new_rows(registry):
    model = DBSCANClustering(eps=1.0, min_samples=3)
    model.train(_blobs())

    with pytest.raises(TypeError, match="cannot assign rows it was not fitted on"):
        _predicted(model, _blobs(seed=1))


@pytest.mark.parametrize(
    ("feature", "column"),
    [("x", "cluster"), ("cluster", "cluster_1")],
    ids=["no-collision", "a-feature-named-cluster"],
)
def test_save_writes_an_integer_cluster_column_next_to_every_feature(
    registry, datasets_path, feature, column
):
    rows = to_dashai_dataset(pd.DataFrame({feature: [1.0, 2.0, 3.0], "y": [0.0] * 3}))
    ctx = ExecutionContext()
    ctx.put("dataset", rows)
    ctx.put("y_pred", np.array([0, 1, -1], dtype=np.int64))
    ctx.put(
        "train_dataset_types",
        {name: {"type": "Float", "dtype": "float64"} for name in (feature, "y")},
    )

    SavePredictionUnit(
        task_name="ClusteringTask", input_columns=[feature, "y"], output_columns=[]
    )(ctx)

    saved = load_dataset(str(Path(ctx.require("results_path")) / "dataset"))
    assert saved.column_names == [feature, "y", column]
    assert saved[feature] == [1.0, 2.0, 3.0]
    assert saved[column] == [0, 1, -1]
    assert saved.types[column].to_string() == {"type": "Integer", "dtype": "int64"}
