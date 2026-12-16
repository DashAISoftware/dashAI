"""The target column of explorers: a column set apart from the scope.

An explorer that declares ``TARGET_COLUMN`` takes one column outside its
scope, as a supervised converter does with SET COLUMN. The API checks it when
the explorer is created, the job resolves it against the dataset, and
``prepare_dataset`` adds it after the scope columns.

Two declared explorers are registered for these tests only: one whose target
is required and one whose target is optional. No explorer of DashAI declares a
target yet.
"""

import json
import pathlib

import pytest
from fastapi.testclient import TestClient

from DashAI.back.core.artifacts import TextArtifact
from DashAI.back.core.enums.status import ExplorerStatus
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.database.models import Explorer
from DashAI.back.exploration.base_explorer import (
    BaseExplorer,
    BaseExplorerSchema,
    TargetColumn,
)
from DashAI.back.job.base_job import JobError
from DashAI.back.job.explorer_job import ExplorerJob
from DashAI.back.types.categorical import Categorical
from DashAI.back.types.value_types import Integer

DESCRIBE_PARAMETERS = {"percentiles": "25, 50, 75", "include": "all", "exclude": None}
SPECIES = {
    "idx": 5,
    "columnName": "Species",
    "valueType": "Categorical",
    "dataType": "string",
}


class _ColumnsExplorer(BaseExplorer):
    """Reports the columns it was prepared with and its target column."""

    SCHEMA = BaseExplorerSchema
    TARGET_COLUMN = TargetColumn(
        label=MultilingualString(en="Group labels"),
        description=MultilingualString(en="The group of each row."),
        allowed_types=(Integer, Categorical),
    )
    metadata = {"input_cardinality": {"min": 1}}

    def launch_exploration(self, dataset, explorer_info):
        return {"columns": dataset.column_names, "target": self.declared_column}

    def save_notebook(self, notebook_info, explorer_info, save_path, result):
        path = pathlib.Path(save_path) / f"{explorer_info.id}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result))
        return path.as_posix()

    def get_results(self, exploration_path, options):
        return [TextArtifact(payload=pathlib.Path(exploration_path).read_text())]


class _OptionalTargetExplorer(_ColumnsExplorer):
    TARGET_COLUMN = TargetColumn(
        label=MultilingualString(en="Color"),
        description=MultilingualString(en="Colors the rows."),
        required=False,
    )


@pytest.fixture(name="registered", autouse=True)
def register_target_explorers(client: TestClient):
    registry = client.app.container["component_registry"]
    registry.register_component(_ColumnsExplorer)
    registry.register_component(_OptionalTargetExplorer)
    yield
    registry.unregister_component(_OptionalTargetExplorer)
    registry.unregister_component(_ColumnsExplorer)


@pytest.fixture(name="notebook")
def create_notebook(client: TestClient, dataset_1):
    response = client.post(
        "/api/v1/notebook/",
        json={"dataset_id": dataset_1.id, "name": "explorer target test"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _post(client, notebook, exploration_type, columns, target, parameters=None):
    body = {
        "notebook_id": notebook["id"],
        "exploration_type": exploration_type,
        "columns": [{"columnName": name} for name in columns],
        "parameters": parameters or {},
        "name": "with a target",
    }
    if target is not None:
        body["target"] = target
    return client.post("/api/v1/explorer/", json=body)


def _row(client, explorer_id) -> Explorer:
    with client.app.container["session_factory"]() as db:
        row = db.get(Explorer, explorer_id)
        db.expunge(row)
        return row


def _set_target(client, explorer_id, target):
    with client.app.container["session_factory"]() as db:
        db.get(Explorer, explorer_id).target = target
        db.commit()


def _explore(client, explorer_id) -> dict:
    ExplorerJob(explorer_id=explorer_id).run()
    assert _row(client, explorer_id).status == ExplorerStatus.FINISHED
    response = client.post(
        f"/api/v1/explorer/{explorer_id}/results/", json={"options": {}}
    )
    assert response.status_code == 200, response.text
    (artifact,) = response.json()
    return json.loads(artifact["payload"])


# --------------------------------------------------------------------------- #
# Declaration
# --------------------------------------------------------------------------- #


def test_the_metadata_declares_the_target_column():
    assert _ColumnsExplorer.get_metadata()["target_column"] == {
        "label": MultilingualString(en="Group labels"),
        "description": MultilingualString(en="The group of each row."),
        "allowed_types": ["Integer", "Categorical"],
        "required": True,
    }


def test_the_components_endpoint_serves_it_localized(client):
    response = client.get(
        "/api/v1/component/_ColumnsExplorer/", headers={"Accept-Language": "en"}
    )
    assert response.status_code == 200, response.text

    assert response.json()["metadata"]["target_column"] == {
        "label": "Group labels",
        "description": "The group of each row.",
        "allowed_types": ["Integer", "Categorical"],
        "required": True,
    }


def test_an_explorer_without_a_declaration_has_none():
    class _PlainExplorer(_ColumnsExplorer):
        TARGET_COLUMN = None

    assert _PlainExplorer.get_metadata()["target_column"] is None


# --------------------------------------------------------------------------- #
# Creation
# --------------------------------------------------------------------------- #


def test_the_target_is_stored_and_served(client, notebook):
    response = _post(client, notebook, "_ColumnsExplorer", ["SepalLengthCm"], SPECIES)

    assert response.status_code == 201, response.text
    assert response.json()["target"] == SPECIES
    assert _row(client, response.json()["id"]).target == SPECIES


def test_a_required_target_cannot_be_left_out(client, notebook):
    response = _post(client, notebook, "_ColumnsExplorer", ["SepalLengthCm"], None)

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Explorer _ColumnsExplorer requires a target column, set apart from the "
        "selected columns"
    )


def test_an_optional_target_can_be_left_out(client, notebook):
    response = _post(
        client, notebook, "_OptionalTargetExplorer", ["SepalLengthCm"], None
    )

    assert response.status_code == 201, response.text
    assert response.json()["target"] is None


def test_an_explorer_that_declares_none_refuses_a_target(client, notebook):
    response = _post(
        client,
        notebook,
        "DescribeExplorer",
        ["SepalLengthCm"],
        SPECIES,
        parameters=DESCRIBE_PARAMETERS,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Explorer DescribeExplorer does not take a target column"
    )


def test_a_target_that_is_not_a_column_is_refused(client, notebook):
    target = {**SPECIES, "columnName": "Genus"}

    response = _post(client, notebook, "_ColumnsExplorer", ["SepalLengthCm"], target)

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "The target column 'Genus' is not a column of the notebook"
    )


def test_a_target_of_another_type_is_refused(client, notebook):
    target = {"idx": 2, "columnName": "SepalWidthCm"}

    response = _post(client, notebook, "_ColumnsExplorer", ["SepalLengthCm"], target)

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "The target column 'SepalWidthCm' is Float, and explorer _ColumnsExplorer "
        "takes a target of type Integer, Categorical"
    )


def test_a_target_inside_the_scope_is_refused(client, notebook):
    response = _post(
        client, notebook, "_ColumnsExplorer", ["SepalLengthCm", "Species"], SPECIES
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "The target column 'Species' is also among the selected columns"
    )


# --------------------------------------------------------------------------- #
# Running
# --------------------------------------------------------------------------- #


def test_the_explorer_gets_the_scope_in_order_and_the_target_last(client, notebook):
    response = _post(
        client,
        notebook,
        "_ColumnsExplorer",
        ["PetalWidthCm", "SepalLengthCm", "PetalWidthCm"],
        SPECIES,
    )
    assert response.status_code == 201, response.text

    result = _explore(client, response.json()["id"])

    assert result == {
        "columns": ["PetalWidthCm", "SepalLengthCm", "Species"],
        "target": "Species",
    }


def test_an_optional_target_left_out_runs_without_one(client, notebook):
    response = _post(
        client, notebook, "_OptionalTargetExplorer", ["SepalLengthCm"], None
    )

    result = _explore(client, response.json()["id"])

    assert result == {"columns": ["SepalLengthCm"], "target": None}


def test_an_exploration_created_before_its_target_must_be_created_again(
    client, notebook
):
    response = _post(client, notebook, "_ColumnsExplorer", ["SepalLengthCm"], SPECIES)
    explorer_id = response.json()["id"]
    # As every exploration stored before explorers took a target.
    _set_target(client, explorer_id, None)

    with pytest.raises(JobError) as raised:
        ExplorerJob(explorer_id=explorer_id).run()

    assert str(raised.value) == (
        "This exploration has no 'Group labels' column, which explorer "
        "_ColumnsExplorer requires: it was created before the explorer took "
        "that column apart from the selected columns. Create the exploration "
        "again to set it."
    )
    assert _row(client, explorer_id).status == ExplorerStatus.ERROR


def test_a_target_no_longer_in_the_dataset_is_refused(client, notebook):
    response = _post(client, notebook, "_ColumnsExplorer", ["SepalLengthCm"], SPECIES)
    explorer_id = response.json()["id"]
    _set_target(client, explorer_id, {**SPECIES, "columnName": "Removed"})

    with pytest.raises(JobError) as raised:
        ExplorerJob(explorer_id=explorer_id).run()

    assert str(raised.value) == (
        "The target column 'Removed' is no longer in the notebook's dataset. "
        "Create the exploration again with a column it has."
    )


# --------------------------------------------------------------------------- #
# Editing
# --------------------------------------------------------------------------- #


def test_a_patch_keeps_what_it_does_not_send(client, notebook):
    response = _post(client, notebook, "_ColumnsExplorer", ["SepalLengthCm"], SPECIES)
    explorer_id = response.json()["id"]

    response = client.patch(
        f"/api/v1/explorer/{explorer_id}/",
        json={"columns": [{"columnName": "SepalLengthCm"}], "parameters": {}},
    )

    assert response.status_code == 200, response.text
    row = _row(client, explorer_id)
    assert row.target == SPECIES
    assert row.name == "with a target"


def test_a_patch_checks_the_target_it_sends(client, notebook):
    response = _post(client, notebook, "_ColumnsExplorer", ["SepalLengthCm"], SPECIES)
    explorer_id = response.json()["id"]

    response = client.patch(
        f"/api/v1/explorer/{explorer_id}/",
        json={
            "columns": [{"columnName": "SepalLengthCm"}],
            "parameters": {},
            "target": {"idx": 2, "columnName": "SepalWidthCm"},
        },
    )

    assert response.status_code == 400
    assert "is Float" in response.json()["detail"]
