"""A run's parameters are completed and checked against its model's schema.

A run seeded with Decision tree ``max_features`` fixed at ``"bogus"`` used to
be stored with 201 and then crash inside the fit with "cannot access local
variable 'max_features'", because nothing checked run parameters and the
sklearn wrapper skipped sklearn's own check. The run API now refuses such a
run with a 422 naming the parameter, on create and on update.

A parameter the run leaves out is stored with the default its model's schema
declares, and so is an optimizer parameter: the run names every value it
trains with, whoever created it.
"""

import json

import pytest
from fastapi.testclient import TestClient
from kink import di

from DashAI.back.core.schema_fields.defaults import resolve_component_defaults
from DashAI.back.dependencies.database.models import Dataset, Run
from DashAI.back.models.parameter_validation import (
    complete_parameters,
    run_parameter_errors,
)

IRIS_FEATURES = ["SepalLengthCm", "SepalWidthCm", "PetalLengthCm", "PetalWidthCm"]

OPTIMIZED_MAX_DEPTH = {
    "optimize": True,
    "fixed_value": 3,
    "lower_bound": 2,
    "upper_bound": 8,
}


@pytest.fixture(scope="module", name="session_id")
def classification_session(client: TestClient, dataset_1: Dataset) -> int:
    response = client.post(
        "/api/v1/model-session/",
        json={
            "dataset_id": dataset_1.id,
            "task_name": "TabularClassificationTask",
            "name": "run parameter validation",
            "column_roles": {
                "features": [
                    {"kind": "raw", "name": column} for column in IRIS_FEATURES
                ],
                "target": [{"kind": "raw", "name": "Species"}],
            },
            "train_metrics": [],
            "validation_metrics": [],
            "test_metrics": [],
            "evaluation_strategy": "HoldoutEvaluationStrategy",
            "splits": json.dumps(
                {
                    "splitter_name": "HoldoutSplitter",
                    "train": 0.6,
                    "validation": 0.2,
                    "test": 0.2,
                }
            ),
            "preprocessing": [],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _create_run(client, session_id, parameters, name):
    return client.post(
        "/api/v1/run/",
        json={
            "model_session_id": session_id,
            "model_name": "DecisionTreeClassifier",
            "name": name,
            "parameters": parameters,
            "optimizer_name": "OptunaOptimizer",
            "optimizer_parameters": {
                "n_trials": 1,
                "sampler": "TPESampler",
                "pruner": "None",
            },
            "goal_metric": "Accuracy",
        },
    )


@pytest.mark.parametrize(
    ("parameters", "reason"),
    [
        (
            {"max_features": {"optimize": False, "fixed_value": "bogus"}},
            "max_features.fixed_value: bogus is not in the enum",
        ),
        (
            {"max_depth": {**OPTIMIZED_MAX_DEPTH, "lower_bound": 8, "upper_bound": 2}},
            "max_depth: lower_bound must be at or below upper_bound, got 8 and 2",
        ),
    ],
    ids=["bogus_fixed_value", "inverted_search_range"],
)
def test_invalid_parameter_is_refused_naming_it(client, session_id, parameters, reason):
    response = _create_run(client, session_id, parameters, "refused")

    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert detail.startswith("Invalid parameters for model 'DecisionTreeClassifier'")
    assert reason in detail


def test_valid_run_with_search_range_and_omitted_defaults_is_stored(client, session_id):
    parameters = {
        "max_features": {"optimize": False, "fixed_value": "sqrt"},
        "max_depth": OPTIMIZED_MAX_DEPTH,
        "criterion": "entropy",
    }

    response = _create_run(client, session_id, parameters, "accepted")

    assert response.status_code == 201, response.text
    assert response.json()["parameters"] == {**_tree_defaults(), **parameters}


def _tree_defaults():
    registry = di["component_registry"]
    return resolve_component_defaults("DecisionTreeClassifier", registry)


def _optuna_defaults():
    return resolve_component_defaults("OptunaOptimizer", di["component_registry"])


def test_run_created_without_parameters_is_stored_with_every_default(
    client, session_id
):
    response = client.post(
        "/api/v1/run/",
        json={
            "model_session_id": session_id,
            "model_name": "DecisionTreeClassifier",
            "name": "all defaults",
            "parameters": {},
            "optimizer_name": "OptunaOptimizer",
            "optimizer_parameters": {"n_trials": 3},
            "goal_metric": "Accuracy",
        },
    )

    assert response.status_code == 201, response.text
    run = response.json()
    assert run["parameters"] == _tree_defaults()
    assert run["parameters"]["min_samples_split"]["fixed_value"] == 2
    assert run["optimizer_parameters"] == {**_optuna_defaults(), "n_trials": 3}


def test_run_without_a_search_keeps_its_empty_optimizer_parameters(client, session_id):
    response = client.post(
        "/api/v1/run/",
        json={
            "model_session_id": session_id,
            "model_name": "DecisionTreeClassifier",
            "name": "no search",
            "parameters": {"criterion": "log_loss"},
            "optimizer_name": "",
            "optimizer_parameters": {},
            "goal_metric": "",
        },
    )

    assert response.status_code == 201, response.text
    run = response.json()
    assert run["parameters"] == {**_tree_defaults(), "criterion": "log_loss"}
    assert run["optimizer_parameters"] == {}


def test_update_completes_parameters_and_optimizer_parameters(client, session_id):
    created = _create_run(client, session_id, {"criterion": "gini"}, "to complete")
    assert created.status_code == 201, created.text
    run_id = created.json()["id"]

    updated = client.patch(
        f"/api/v1/run/{run_id}",
        json={"parameters": {"max_depth": 4}, "optimizer_parameters": {}},
    )

    assert updated.status_code == 200, updated.text
    run = updated.json()
    assert run["parameters"] == {**_tree_defaults(), "max_depth": 4}
    assert run["optimizer_parameters"] == _optuna_defaults()


@pytest.mark.parametrize(
    ("optimizer", "optimizer_parameters", "reason"),
    [
        ("OptunaOptimizer", {"n_trials": 0}, "n_trials: Input should be greater"),
        ("OptunaOptimizer", {"n_trials": "abc"}, "n_trials: Input should be a valid"),
        ("OptunaOptimizer", {"sampler": "tpe"}, "sampler: tpe is not in the enum"),
        ("HyperOptOptimizer", {"trials": 3}, "trials: HyperOptOptimizer has no such"),
        ("NoSuchOptimizer", {}, "Unknown optimizer 'NoSuchOptimizer'"),
        ("SVC", {}, "Unknown optimizer 'SVC'"),
        ("Accuracy", {}, "Unknown optimizer 'Accuracy'"),
        ("RegressionTask", {}, "Unknown optimizer 'RegressionTask'"),
    ],
)
def test_invalid_optimizer_parameters_are_refused(
    client, session_id, optimizer, optimizer_parameters, reason
):
    body = {
        "model_session_id": session_id,
        "model_name": "DecisionTreeClassifier",
        "name": "bad optimizer",
        "parameters": {},
        "optimizer_name": optimizer,
        "optimizer_parameters": optimizer_parameters,
        "goal_metric": "Accuracy",
    }
    created = client.post("/api/v1/run/", json=body)
    assert created.status_code == 422, created.text
    assert reason in created.json()["detail"]

    run = _create_run(client, session_id, {}, "keeps its optimizer").json()
    updated = client.patch(
        f"/api/v1/run/{run['id']}",
        json={"optimizer": optimizer, "optimizer_parameters": optimizer_parameters},
    )
    assert updated.status_code == 422, updated.text
    assert reason in updated.json()["detail"]
    stored = client.get(f"/api/v1/run/{run['id']}").json()
    assert stored["optimizer_name"] == "OptunaOptimizer"
    assert stored["optimizer_parameters"] == run["optimizer_parameters"]


@pytest.mark.parametrize(
    ("sent", "expected"),
    [
        ({}, {"n_trials": 10, "sampler": "tpe"}),
        (
            {"optimizer_parameters": {"n_trials": 4}},
            {"n_trials": 4, "sampler": "tpe"},
        ),
        # HyperOpt has no pruner: the one stored for Optuna is dropped.
        (
            {
                "optimizer_parameters": {
                    "n_trials": 4,
                    "sampler": "rand",
                    "pruner": "None",
                }
            },
            {"n_trials": 4, "sampler": "rand"},
        ),
    ],
    ids=["only_the_optimizer", "some_parameters", "a_parameter_only_the_old_has"],
)
def test_changing_the_optimizer_drops_the_parameters_of_the_old_one(
    client, session_id, sent, expected
):
    run = _create_run(client, session_id, {}, "changes optimizer").json()

    response = client.patch(
        f"/api/v1/run/{run['id']}", json={"optimizer": "HyperOptOptimizer", **sent}
    )

    assert response.status_code == 200, response.text
    assert response.json()["optimizer_name"] == "HyperOptOptimizer"
    assert response.json()["optimizer_parameters"] == expected


def test_a_value_only_the_old_optimizer_accepts_is_refused(client, session_id):
    """Both have a sampler, and HyperOpt does not know Optuna's."""
    run = _create_run(client, session_id, {}, "sends the old values").json()
    stored = run["optimizer_parameters"]
    assert stored["sampler"] == "TPESampler"

    response = client.patch(
        f"/api/v1/run/{run['id']}",
        json={"optimizer": "HyperOptOptimizer", "optimizer_parameters": stored},
    )

    assert response.status_code == 422, response.text
    assert "sampler: TPESampler is not in the enum" in response.json()["detail"]
    assert "pruner" not in response.json()["detail"]
    kept = client.get(f"/api/v1/run/{run['id']}").json()
    assert kept["optimizer_name"] == "OptunaOptimizer"
    assert kept["optimizer_parameters"] == stored


def test_a_run_of_an_uninstalled_optimizer_can_only_change_it(client, session_id):
    run = _create_run(client, session_id, {}, "optimizer uninstalled").json()
    url = f"/api/v1/run/{run['id']}"
    with client.app.container["session_factory"]() as db:
        db.get(Run, run["id"]).optimizer_name = "UninstalledOptimizer"
        db.commit()

    for sent in ({"optimizer": "UninstalledOptimizer"}, {"optimizer_parameters": {}}):
        refused = client.patch(url, json=sent)
        assert refused.status_code == 422, refused.text
        assert "Unknown optimizer 'UninstalledOptimizer'" in refused.text

    assert client.patch(url, json={"run_name": "renamed"}).status_code == 200
    changed = client.patch(url, json={"optimizer": "HyperOptOptimizer"})
    assert changed.status_code == 200, changed.text
    assert changed.json()["optimizer_parameters"] == {"n_trials": 10, "sampler": "tpe"}


def test_sending_the_same_optimizer_keeps_its_parameters(client, session_id):
    run = _create_run(client, session_id, {}, "same optimizer").json()
    assert run["optimizer_parameters"]["n_trials"] == 1

    response = client.patch(
        f"/api/v1/run/{run['id']}", json={"optimizer": "OptunaOptimizer"}
    )

    assert response.status_code == 200, response.text
    assert response.json()["optimizer_parameters"] == run["optimizer_parameters"]


def test_clearing_the_optimizer_drops_its_parameters(client, session_id):
    run = _create_run(client, session_id, {}, "no longer searches").json()

    response = client.patch(f"/api/v1/run/{run['id']}", json={"optimizer": ""})

    assert response.status_code == 200, response.text
    assert response.json()["optimizer_name"] == ""
    assert response.json()["optimizer_parameters"] == {}


def test_a_value_the_old_default_allowed_is_now_refused(client, session_id):
    response = _create_run(client, session_id, {"min_samples_split": 1}, "old")

    assert response.status_code == 422, response.text
    assert "min_samples_split" in response.json()["detail"]


def test_update_with_invalid_parameter_is_refused_and_keeps_the_run(client, session_id):
    created = _create_run(client, session_id, {"criterion": "gini"}, "to update")
    assert created.status_code == 201, created.text
    run_id = created.json()["id"]

    refused = client.patch(
        f"/api/v1/run/{run_id}", json={"parameters": {"min_samples_leaf": 0}}
    )

    assert refused.status_code == 422, refused.text
    assert "min_samples_leaf" in refused.json()["detail"]
    stored = client.get(f"/api/v1/run/{run_id}").json()
    assert stored["parameters"] == {**_tree_defaults(), "criterion": "gini"}


@pytest.mark.parametrize(
    ("parameters", "reason"),
    [
        (
            {
                "tabular_classifier": {
                    "properties": {
                        "component": "TabularClassificationModel",
                        "params": {"comp": {"component": "SVC", "params": {"C": -1}}},
                    }
                }
            },
            "tabular_classifier.C: Input should be greater than 0",
        ),
        (
            {"ngram_min_n": 3, "ngram_max_n": 1},
            "ngram_min_n, ngram_max_n: The minimum n-gram size cannot be greater",
        ),
    ],
    ids=["nested_component_in_form_wrapper", "cross_field_rule"],
)
def test_nested_and_cross_field_errors_are_reported(parameters, reason):
    errors = run_parameter_errors(
        "BagOfWordsTextClassificationModel", parameters, di["component_registry"]
    )

    assert len(errors) == 1
    assert errors[0].startswith(reason)


@pytest.mark.parametrize(
    "tabular_classifier",
    [
        {"component": "SVC", "params": {"C": 2.0}},
        {
            "component": "TabularClassificationModel",
            "params": {"comp": {"component": "SVC", "params": {"C": 2.0}}},
        },
    ],
    ids=["reference", "form_shape"],
)
def test_nested_component_is_completed_with_its_own_defaults(tabular_classifier):
    registry = di["component_registry"]

    completed = complete_parameters(
        "BagOfWordsTextClassificationModel",
        {"tabular_classifier": tabular_classifier},
        registry,
    )

    svc = {**resolve_component_defaults("SVC", registry), "C": 2.0}
    nested = completed["tabular_classifier"]
    if nested["component"] == "SVC":
        assert nested == {"component": "SVC", "params": svc}
    else:
        assert nested["params"]["comp"] == {"component": "SVC", "params": svc}
    assert completed["ngram_min_n"] == 1
    assert (
        run_parameter_errors("BagOfWordsTextClassificationModel", completed, registry)
        == []
    )


def test_given_values_and_unknown_keys_are_kept():
    registry = di["component_registry"]

    completed = complete_parameters(
        "DecisionTreeClassifier",
        {"max_depth": None, "not_a_field": 7},
        registry,
    )

    assert completed["max_depth"] is None
    assert completed["not_a_field"] == 7
    assert completed["criterion"] == _tree_defaults()["criterion"]


def test_every_registered_model_accepts_its_own_defaults():
    registry = di["component_registry"]
    rejected = {}
    for entry in registry.get_components_by_types(select="Model"):
        defaults = resolve_component_defaults(entry["name"], registry)
        errors = run_parameter_errors(entry["name"], defaults, registry)
        if errors:
            rejected[entry["name"]] = errors

    assert rejected == {}
