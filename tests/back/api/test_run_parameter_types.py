"""A run trains with the types its model's schema declares, not JavaScript's.

The browser sends the decimal 1.0 as 1. scikit-learn reads ``max_features=1``
as one feature and ``max_features=1.0`` as all of them, so a random forest or
a bagging classifier configured in the run dialog with its defaults trained on
one feature, or one row, at a time. The run API now stores each value with the
type its field declares, and ``ModelFactory`` does the same for the runs that
were stored before.
"""

import json

import pytest
from fastapi.testclient import TestClient
from pydantic import AfterValidator
from typing_extensions import Annotated

from DashAI.back.api.api_v1.endpoints import runs
from DashAI.back.core.enums.status import RunStatus
from DashAI.back.core.schema_fields import float_field, schema_field
from DashAI.back.core.schema_fields.defaults import resolve_component_defaults
from DashAI.back.dependencies.database.models import Dataset, Run
from DashAI.back.job.model_job import ModelJob
from DashAI.back.models.scikit_learn.bagging_classifier import (
    BaggingClassifier,
    BaggingClassifierSchema,
)
from DashAI.back.session_package.export import build_session_package
from DashAI.back.session_package.load import import_session_package
from tests.back.javascript_json import through_javascript

FEATURES = ["SepalLengthCm", "SepalWidthCm", "PetalLengthCm"]

#: The interval GradientBoostingR's ``min_samples_split`` had when it was a
#: fraction of the samples, as the dialog stored it: 1.0 became 1.
FRACTIONAL_SEARCH = {
    "optimize": True,
    "fixed_value": 0.5,
    "lower_bound": 0.1,
    "upper_bound": 1,
}


class PercentageBaggingSchema(BaggingClassifierSchema):
    max_samples: schema_field(  # type: ignore
        Annotated[
            float_field(gt=0.0, le=100.0), AfterValidator(lambda value: value / 100)
        ],
        100.0,
        description="Percentage of the rows each tree trains on.",
    )


class PercentageBagging(BaggingClassifier):
    """A plugin's model that takes a percentage and hands on a fraction."""

    SCHEMA = PercentageBaggingSchema

    def __init__(self, **kwargs):
        super().__init__(**self.validate_and_transform(kwargs))


def _session(client, dataset_id, task_name, target, metric):
    response = client.post(
        "/api/v1/model-session/",
        json={
            "dataset_id": dataset_id,
            "task_name": task_name,
            "name": f"parameter types {task_name}",
            "column_roles": {
                "features": [{"kind": "raw", "name": name} for name in FEATURES],
                "target": [{"kind": "raw", "name": target}],
            },
            "train_metrics": [metric],
            "validation_metrics": [metric],
            "test_metrics": [metric],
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


@pytest.fixture(scope="module", name="classification")
def classification_session(client: TestClient, dataset_1: Dataset) -> int:
    return _session(
        client, dataset_1.id, "TabularClassificationTask", "Species", "Accuracy"
    )


@pytest.fixture(scope="module", name="regression")
def regression_session(client: TestClient, dataset_1: Dataset) -> int:
    return _session(client, dataset_1.id, "RegressionTask", "PetalWidthCm", "R2")


@pytest.fixture(name="registry")
def component_registry(client):
    return client.app.container["component_registry"]


def _run_body(session_id, model_name, parameters, **changes):
    return {
        "model_session_id": session_id,
        "model_name": model_name,
        "name": f"{model_name} types",
        "parameters": parameters,
        "optimizer_name": "",
        "optimizer_parameters": {},
        "goal_metric": "",
        **changes,
    }


def _post(client, body):
    response = client.post("/api/v1/run/", json=body)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _stored(client, run_id):
    """The run's columns as they are in the database, types included."""
    with client.app.container["session_factory"]() as db:
        run = db.get(Run, run_id)
        return run.parameters, run.optimizer_parameters


def _store_as_sent(client, session_id, model_name, parameters, **columns):
    """A run stored before the API typed its parameters."""
    with client.app.container["session_factory"]() as db:
        run = Run(
            **{**_run_body(session_id, model_name, parameters), **columns},
        )
        db.add(run)
        db.commit()
        return run.id


def _train(client, registry, run_id):
    """Train a run and return its row and its model."""
    ModelJob(run_id=run_id).run()
    with client.app.container["session_factory"]() as db:
        run = db.get(Run, run_id)
        assert run.status == RunStatus.FINISHED
        return run, registry[run.model_name]["class"].load(run.run_path)


def _is_decimal(value, expected):
    return type(value) is float and value == expected


def test_a_forest_from_the_dialog_looks_at_every_feature(client, regression, registry):
    sent = through_javascript(
        resolve_component_defaults("RandomForestRegression", registry)
    )
    assert type(sent["max_features"]["fixed_value"]) is int

    run_id = _post(client, _run_body(regression, "RandomForestRegression", sent))

    parameters, _ = _stored(client, run_id)
    assert _is_decimal(parameters["max_features"]["fixed_value"], 1.0)
    _, model = _train(client, registry, run_id)
    assert model.estimators_[0].max_features_ == len(FEATURES)


def test_a_bagging_from_the_dialog_trains_on_every_row(
    client, classification, registry
):
    sent = through_javascript(resolve_component_defaults("BaggingClassifier", registry))

    run_id = _post(client, _run_body(classification, "BaggingClassifier", sent))

    parameters, _ = _stored(client, run_id)
    assert _is_decimal(parameters["max_samples"]["fixed_value"], 1.0)
    assert _is_decimal(parameters["max_samples"]["upper_bound"], 1.0)
    _, model = _train(client, registry, run_id)
    assert len(model.estimators_samples_[0]) == 90
    assert len(model.estimators_features_[0]) == len(FEATURES)


def test_an_update_stores_the_declared_types(client, classification):
    run_id = _post(client, _run_body(classification, "BaggingClassifier", {}))

    response = client.patch(
        f"/api/v1/run/{run_id}",
        json={"parameters": {"max_samples": 1, "n_estimators": 5.0}},
    )

    assert response.status_code == 200, response.text
    parameters, _ = _stored(client, run_id)
    assert _is_decimal(parameters["max_samples"], 1.0)
    assert _is_decimal(parameters["max_features"]["fixed_value"], 1.0)
    assert type(parameters["n_estimators"]) is int


def test_an_update_corrects_the_types_of_a_run_stored_before(
    client, classification, registry
):
    """The values sent are equal to the stored ones: only the type changes."""
    stored = through_javascript(
        resolve_component_defaults("BaggingClassifier", registry)
    )
    run_id = _store_as_sent(client, classification, "BaggingClassifier", stored)

    response = client.patch(f"/api/v1/run/{run_id}", json={"parameters": stored})

    assert response.status_code == 200, response.text
    parameters, _ = _stored(client, run_id)
    assert _is_decimal(parameters["max_samples"]["fixed_value"], 1.0)


def test_an_update_corrects_the_types_of_the_optimizer_parameters(
    client, classification
):
    stored = {"n_trials": 3.0, "sampler": "TPESampler", "pruner": "None"}
    run_id = _store_as_sent(
        client,
        classification,
        "BaggingClassifier",
        {},
        optimizer_name="OptunaOptimizer",
        optimizer_parameters=stored,
        goal_metric="Accuracy",
    )
    assert type(_stored(client, run_id)[1]["n_trials"]) is float

    response = client.patch(
        f"/api/v1/run/{run_id}", json={"optimizer_parameters": stored}
    )

    assert response.status_code == 200, response.text
    _, optimizer_parameters = _stored(client, run_id)
    assert repr(optimizer_parameters["n_trials"]) == "3"


@pytest.mark.parametrize("stored_before", [False, True], ids=["api", "stored_before"])
def test_a_plugins_percentage_becomes_a_fraction_once(
    client, classification, registry, stored_before
):
    registry.register_component(PercentageBagging)
    try:
        sent = {
            **resolve_component_defaults("PercentageBagging", registry),
            "max_samples": 50,
        }
        if stored_before:
            run_id = _store_as_sent(client, classification, "PercentageBagging", sent)
        else:
            run_id = _post(client, _run_body(classification, "PercentageBagging", sent))
            assert _is_decimal(_stored(client, run_id)[0]["max_samples"], 50.0)

        _, model = _train(client, registry, run_id)
    finally:
        registry.unregister_component(PercentageBagging)

    assert model.max_samples == 0.5
    assert len(model.estimators_samples_[0]) == 45


def test_a_run_stored_before_trains_with_the_declared_types(
    client, classification, registry
):
    stored = through_javascript(
        resolve_component_defaults("BaggingClassifier", registry)
    )
    run_id = _store_as_sent(client, classification, "BaggingClassifier", stored)

    _, model = _train(client, registry, run_id)

    assert len(model.estimators_samples_[0]) == 90


def test_the_result_of_a_search_keeps_its_type(client, classification, registry):
    """The best value is stored, sent back by the edit dialog and trained."""
    whole = {"optimize": True, "fixed_value": 1, "lower_bound": 1, "upper_bound": 1}
    run_id = _post(
        client,
        _run_body(
            classification,
            "BaggingClassifier",
            {"max_samples": whole},
            optimizer_name="OptunaOptimizer",
            optimizer_parameters={"n_trials": 1},
            goal_metric="Accuracy",
        ),
    )

    run, model = _train(client, registry, run_id)

    assert _is_decimal(run.parameters["max_samples"]["fixed_value"], 1.0)
    assert len(model.estimators_samples_[0]) == 90

    response = client.patch(
        f"/api/v1/run/{run_id}",
        json={"parameters": through_javascript(run.parameters)},
    )
    assert response.status_code == 200, response.text
    parameters, _ = _stored(client, run_id)
    assert _is_decimal(parameters["max_samples"]["fixed_value"], 1.0)


@pytest.mark.parametrize(
    ("optimizer", "sampler"),
    [("OptunaOptimizer", "RandomSampler"), ("HyperOptOptimizer", "rand")],
)
def test_a_stored_fractional_search_trains_again(
    client, regression, registry, optimizer, sampler
):
    """``min_samples_split`` of GradientBoostingR was a fraction of the rows;
    its schema now takes an integer from 2."""
    run_id = _store_as_sent(
        client,
        regression,
        "GradientBoostingR",
        {"min_samples_split": dict(FRACTIONAL_SEARCH)},
        optimizer_name=optimizer,
        optimizer_parameters={"n_trials": 3, "sampler": sampler},
        goal_metric="R2",
    )

    for _ in range(2):
        run, model = _train(client, registry, run_id)
        best = run.parameters["min_samples_split"]["fixed_value"]
        assert type(best) is float
        assert 0.1 <= best <= 1.0
        assert model.min_samples_split == best


@pytest.mark.parametrize(
    ("optimizer", "sampler"),
    [("OptunaOptimizer", "RandomSampler"), ("HyperOptOptimizer", "rand")],
)
def test_a_fractional_bound_on_a_count_still_draws_integers(
    client, classification, registry, optimizer, sampler
):
    """scikit-learn takes no fraction as ``max_depth``."""
    depth = {"fixed_value": 3, "lower_bound": 1.5, "upper_bound": 6.5}
    run_id = _store_as_sent(
        client,
        classification,
        "DecisionTreeClassifier",
        {"max_depth": {"optimize": True, **depth}},
        optimizer_name=optimizer,
        optimizer_parameters={"n_trials": 5, "sampler": sampler},
        goal_metric="Accuracy",
    )

    run, model = _train(client, registry, run_id)

    best = run.parameters["max_depth"]["fixed_value"]
    assert type(best) is int
    assert 1 <= best <= 6
    assert model.max_depth == best


def test_an_imported_fractional_search_trains_again(
    client, regression, registry, tmp_path
):
    container = client.app.container
    run_id = _store_as_sent(
        client,
        regression,
        "GradientBoostingR",
        {"min_samples_split": dict(FRACTIONAL_SEARCH)},
        optimizer_name="OptunaOptimizer",
        optimizer_parameters={
            "n_trials": 2,
            "sampler": "RandomSampler",
            "pruner": "None",
        },
        goal_metric="R2",
    )
    package = tmp_path / "fractional.dashai"
    build_session_package(
        regression, [run_id], False, package, container["session_factory"], registry
    )

    result = import_session_package(
        package,
        container["session_factory"],
        registry,
        container["config"],
        container["job_queue"],
        trusted=True,
    )

    with container["session_factory"]() as db:
        (imported,) = (
            db.query(Run).filter_by(model_session_id=result["session_id"]).all()
        )
        imported_id = imported.id
    run, _ = _train(client, registry, imported_id)
    assert 0.1 <= run.parameters["min_samples_split"]["fixed_value"] <= 1.0


@pytest.mark.parametrize("component", ["SVC", None, ["SVC"]])
@pytest.mark.parametrize("wrapped", [False, True], ids=["reference", "form_wrapper"])
def test_a_selection_that_is_not_an_object_is_refused(
    client, classification, component, wrapped, monkeypatch
):
    # The session is tabular: offer the text model so its parameters are read.
    monkeypatch.setattr(
        runs, "offered_components", lambda *_: ["BagOfWordsTextClassificationModel"]
    )
    selection = {
        "component": "TabularClassificationModel",
        "params": {"comp": component},
    }
    if wrapped:
        selection = {"properties": selection}
    body = _run_body(
        classification,
        "BagOfWordsTextClassificationModel",
        {"tabular_classifier": selection},
    )

    created = client.post("/api/v1/run/", json=body)
    assert created.status_code == 422, created.text
    assert "tabular_classifier.params.comp: must be an object" in created.text

    run_id = _store_as_sent(
        client, classification, "BagOfWordsTextClassificationModel", {}
    )
    updated = client.patch(
        f"/api/v1/run/{run_id}", json={"parameters": body["parameters"]}
    )
    assert updated.status_code == 422, updated.text
    assert "tabular_classifier.params.comp: must be an object" in updated.text
