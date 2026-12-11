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
