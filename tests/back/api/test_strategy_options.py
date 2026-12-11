"""The options an evaluation strategy declares for its sessions.

A strategy is a configurable object whose ``SCHEMA`` holds what a session
chooses once, for all its runs. Only ``FullDatasetEvaluationStrategy`` has
anything to choose: the column scaler fitted on every row before the model
sees them (CLUSTERING_CHANGES §4.1).
"""

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from DashAI.back.core.schema_fields import resolve_component_defaults
from DashAI.back.evaluation.full_dataset import FullDatasetEvaluationSchema
from tests.back.api.test_session_strategy_validation import _payload

SCALERS = ["MaxAbsScaler", "MinMaxScaler", "StandardScaler"]


def test_the_scalers_offered_are_the_column_scalers(client: TestClient):
    """What the form lists for the field: the converters of its parent."""
    scaling = client.app.container["component_registry"][
        "FullDatasetEvaluationStrategy"
    ]["schema"]["properties"]["scaling"]
    (component,) = [option for option in scaling["anyOf"] if "parent" in option]

    response = client.get(
        "/api/v1/component/",
        params={"select_types": ["Converter"], "component_parent": component["parent"]},
    )

    assert response.status_code == 200, response.text
    assert sorted(converter["name"] for converter in response.json()) == SCALERS


def test_a_normalizer_is_not_a_column_scaler(client: TestClient):
    """It rescales rows, so a value depends on the rest of its row."""
    registry = client.app.container["component_registry"]

    children = registry.get_child_components("ColumnScaler", recursive=True)

    assert "Normalizer" in registry
    assert "Normalizer" not in {child["name"] for child in children}


def test_the_default_is_the_standard_scaler_with_its_own_defaults(
    client: TestClient,
):
    registry = client.app.container["component_registry"]

    defaults = resolve_component_defaults("FullDatasetEvaluationStrategy", registry)

    assert defaults == {
        "scaling": {
            "component": "StandardScaler",
            "params": {"with_mean": True, "with_std": True},
        }
    }


@pytest.mark.parametrize(
    "scaling",
    [None, {"component": "MinMaxScaler", "params": {"min_range": 0, "max_range": 1}}],
)
def test_the_schema_takes_a_scaler_or_none(scaling):
    validated = FullDatasetEvaluationSchema.model_validate({"scaling": scaling})

    assert validated.model_dump() == {"scaling": scaling}


@pytest.mark.parametrize("given", [{}, {"scaling": "StandardScaler"}])
def test_the_schema_refuses_a_missing_or_malformed_scaling(given):
    with pytest.raises(ValidationError):
        FullDatasetEvaluationSchema.model_validate(given)


# --------------------------------------------------------------------------- #
# What a new session stores
# --------------------------------------------------------------------------- #


def _create(client: TestClient, dataset_1, task: str, strategy: str, name: str, **kw):
    return client.post(
        "/api/v1/model-session/",
        json=_payload(dataset_1.id, task, strategy, name, **kw),
    )


STANDARD = {
    "component": "StandardScaler",
    "params": {"with_mean": True, "with_std": True},
}


@pytest.mark.parametrize(
    ("given", "stored"),
    [
        # Left out: the strategy's defaults, written in full.
        (None, {"scaling": STANDARD}),
        # "None" is stored as a choice, never as a missing value.
        ({"scaling": None}, {"scaling": None}),
        ({"scaling": STANDARD}, {"scaling": STANDARD}),
        (
            {"scaling": {"component": "MaxAbsScaler", "params": {}}},
            {"scaling": {"component": "MaxAbsScaler", "params": {}}},
        ),
    ],
    ids=["left-out", "none", "standard", "max-abs"],
)
def test_a_clustering_session_stores_its_scaling(
    client: TestClient, dataset_1, given, stored
):
    extra = {} if given is None else {"strategy_params": given}
    response = _create(
        client,
        dataset_1,
        "ClusteringTask",
        "FullDatasetEvaluationStrategy",
        f"stores its scaling {given}",
        **extra,
    )

    assert response.status_code == 201, response.text
    assert response.json()["strategy_params"] == stored
    session_id = response.json()["id"]
    fetched = client.get(f"/api/v1/model-session/{session_id}").json()
    assert fetched["strategy_params"] == stored


def test_a_strategy_without_options_stores_an_empty_object(
    client: TestClient, dataset_1
):
    """Never NULL, which is kept for sessions created before options existed."""
    response = _create(
        client,
        dataset_1,
        "TabularClassificationTask",
        "HoldoutEvaluationStrategy",
        "holdout stores no options",
    )

    assert response.status_code == 201, response.text
    assert response.json()["strategy_params"] == {}


@pytest.mark.parametrize(
    ("task", "strategy", "given", "detail"),
    [
        (
            "ClusteringTask",
            "FullDatasetEvaluationStrategy",
            {"scaling": {"component": "Normalizer", "params": {"norm": "l2"}}},
            "'Normalizer' cannot be the scaling of a session",
        ),
        (
            "ClusteringTask",
            "FullDatasetEvaluationStrategy",
            {"scaling": {"component": "NoSuchScaler", "params": {}}},
            "'NoSuchScaler' cannot be the scaling of a session",
        ),
        (
            "ClusteringTask",
            "FullDatasetEvaluationStrategy",
            {"scaling": {"component": "StandardScaler", "params": {"with_mean": 3}}},
            "Invalid parameters for StandardScaler",
        ),
        (
            "ClusteringTask",
            "FullDatasetEvaluationStrategy",
            {},
            "Invalid options for evaluation strategy FullDatasetEvaluationStrategy",
        ),
        (
            "TabularClassificationTask",
            "HoldoutEvaluationStrategy",
            {"scaling": None},
            "Evaluation strategy HoldoutEvaluationStrategy takes no option scaling.",
        ),
    ],
    ids=["normalizer", "unknown", "bad-params", "empty", "holdout"],
)
def test_options_that_do_not_fit_the_strategy_are_refused(
    client: TestClient, dataset_1, task, strategy, given, detail
):
    response = _create(
        client,
        dataset_1,
        task,
        strategy,
        f"refused options {detail}",
        strategy_params=given,
    )

    assert response.status_code == 422, response.text
    assert detail in response.json()["detail"]
