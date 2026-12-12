"""Whether a run can predict, and why not (CLUSTERING_CHANGES §8, decision 1).

Asked of ``prediction_availability`` directly, with stand-in rows: it reads a
handful of attributes of the run and its session, and resolves the task, the
model and the strategy from a registry.
"""

from types import SimpleNamespace

import pytest

from DashAI.back.evaluation.full_dataset import FullDatasetEvaluationStrategy
from DashAI.back.evaluation.holdout import HoldoutEvaluationStrategy
from DashAI.back.job.prediction_availability import (
    MODEL_CANNOT_ASSIGN_NEW_ROWS,
    NO_OUTPUT_COLUMNS,
    TRAINED_BEFORE_SESSION_SCALING,
    prediction_availability,
)
from DashAI.back.models.scikit_learn.dbscan_clustering import DBSCANClustering
from DashAI.back.models.scikit_learn.kmeans_clustering import KMeansClustering
from DashAI.back.models.scikit_learn.logistic_regression import LogisticRegression
from DashAI.back.tasks.clustering_task import ClusteringTask
from DashAI.back.tasks.tabular_classification_task import TabularClassificationTask
from tests.back.session_columns import xy_roles

REGISTRY = {
    cls.__name__: {"class": cls}
    for cls in (
        ClusteringTask,
        TabularClassificationTask,
        KMeansClustering,
        DBSCANClustering,
        LogisticRegression,
        FullDatasetEvaluationStrategy,
        HoldoutEvaluationStrategy,
    )
}

SCALED = {"scaling": {"component": "StandardScaler", "params": {}}}


def _clustering(model_name, strategy_params=SCALED, features=("x", "y")):
    session = SimpleNamespace(
        task_name="ClusteringTask",
        evaluation_strategy="FullDatasetEvaluationStrategy",
        column_roles=xy_roles(features),
        preprocessing=None,
    )
    run = SimpleNamespace(model_name=model_name, strategy_params=strategy_params)
    return run, session


def _supervised(outputs=("label",)):
    session = SimpleNamespace(
        task_name="TabularClassificationTask",
        evaluation_strategy="HoldoutEvaluationStrategy",
        column_roles=xy_roles(["x", "y"], outputs),
        preprocessing=None,
    )
    run = SimpleNamespace(model_name="LogisticRegression", strategy_params=None)
    return run, session


def test_a_clustering_run_whose_model_assigns_new_rows_predicts_into_cluster():
    availability = prediction_availability(*_clustering("KMeansClustering"), REGISTRY)

    assert availability.to_dict() == {
        "available": True,
        "reason": None,
        "detail": None,
        "column": "cluster",
    }


def test_the_column_stays_clear_of_a_feature_named_cluster():
    run, session = _clustering("KMeansClustering", features=("cluster", "y"))

    assert prediction_availability(run, session, REGISTRY).column == "cluster_1"


def test_a_model_that_only_labels_its_fit_cannot_predict():
    availability = prediction_availability(*_clustering("DBSCANClustering"), REGISTRY)

    assert availability.available is False
    assert availability.reason == MODEL_CANNOT_ASSIGN_NEW_ROWS
    assert availability.detail == (
        "DBSCANClustering only labels the rows it was fitted on, so it cannot "
        "predict new ones."
    )
    assert availability.column == "cluster"


@pytest.mark.parametrize("strategy_params", [{"scaling": None}, SCALED])
def test_a_clustering_run_trained_since_the_scaling_was_stored_predicts(
    strategy_params,
):
    """Also the one that scaled nothing: it recorded that it used none."""
    run, session = _clustering("KMeansClustering", strategy_params=strategy_params)

    assert prediction_availability(run, session, REGISTRY).available is True


def test_a_clustering_run_trained_before_the_scaling_was_stored_cannot_predict():
    run, session = _clustering("KMeansClustering", strategy_params=None)

    availability = prediction_availability(run, session, REGISTRY)

    assert availability.available is False
    assert availability.reason == TRAINED_BEFORE_SESSION_SCALING
    assert "Train it again" in availability.detail


def test_the_model_is_named_before_the_age_of_the_run():
    """Training again does not help a model that cannot assign new rows."""
    run, session = _clustering("DBSCANClustering", strategy_params=None)

    reason = prediction_availability(run, session, REGISTRY).reason

    assert reason == MODEL_CANNOT_ASSIGN_NEW_ROWS


def test_a_supervised_run_trained_before_strategy_options_still_predicts():
    """Its ``strategy_params`` is NULL too, and it predicts as it always did."""
    availability = prediction_availability(*_supervised(), REGISTRY)

    assert availability.available is True
    assert availability.column == "label"


def test_a_supervised_session_without_outputs_says_so():
    availability = prediction_availability(*_supervised(outputs=()), REGISTRY)

    assert availability.available is False
    assert availability.reason == NO_OUTPUT_COLUMNS
    assert availability.detail == "Model session has no output columns configured"


def test_an_unregistered_task_or_model_is_left_to_the_job():
    run, session = _clustering("KMeansClustering")
    session.task_name = "GoneTask"
    assert prediction_availability(run, session, REGISTRY).available is True

    run, session = _clustering("GoneModel")
    assert prediction_availability(run, session, REGISTRY).available is True
