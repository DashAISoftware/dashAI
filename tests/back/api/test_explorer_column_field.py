"""Explorers whose parameters name a column, declared with ``column_field``.

The API checks the columns when the exploration is created, the job checks
them again before it runs, and ``prepare_dataset`` loads them after the scope
columns without adding them to the selected columns.

Two explorers are registered for these tests only: one whose column is
required and may not be in the scope, and one whose column is optional and
may be.
"""

import json
import pathlib

import pytest
from fastapi.testclient import TestClient

from DashAI.back.core.artifacts import TextArtifact
from DashAI.back.core.data_kinds import DATASET, DOCUMENT
from DashAI.back.core.enums.status import ExplorerStatus
from DashAI.back.core.schema_fields import column_field, schema_field
from DashAI.back.core.utils import MultilingualString
from DashAI.back.dependencies.database.models import Explorer
from DashAI.back.exploration.base_explorer import BaseExplorer, BaseExplorerSchema
from DashAI.back.job.base_job import JobError
from DashAI.back.job.explorer_job import ExplorerJob
from DashAI.back.types.categorical import Categorical
from DashAI.back.types.value_types import Integer, Text
from tests.back.document_fixtures import create_document_notebook


class _GroupSchema(BaseExplorerSchema):
    group_column: schema_field(
        column_field(allowed_types=(Integer, Categorical)),
        None,
        description=MultilingualString(en="The group of each row."),
        alias=MultilingualString(en="Group labels"),
    )  # type: ignore


class _ColourSchema(BaseExplorerSchema):
    colour_column: schema_field(
        column_field(required=False, scope="any"),
        None,
        description=MultilingualString(en="Colours the rows."),
        alias=MultilingualString(en="Colour"),
    )  # type: ignore


class _GroupExplorer(BaseExplorer):
    """Reports the columns it was prepared with and the ones it draws."""

    SCHEMA = _GroupSchema
    metadata = {"input_cardinality": {"min": 1}}

    def launch_exploration(self, dataset, explorer_info):
        return {
            "loaded": dataset.column_names,
            "selected": [column["columnName"] for column in explorer_info.columns],
        }

    def save_notebook(self, notebook_info, explorer_info, save_path, result):
        path = pathlib.Path(save_path) / f"{explorer_info.id}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result))
        return path.as_posix()

    def get_results(self, exploration_path, options):
        return [TextArtifact(payload=pathlib.Path(exploration_path).read_text())]


class _ColourExplorer(_GroupExplorer):
    SCHEMA = _ColourSchema


class _DocumentColourExplorer(_ColourExplorer):
    """Runs on documents too, and takes an optional column."""

    metadata = {
        "allowed_types": [Text],
        "input_cardinality": {"min": 1},
        "data_kinds": [DATASET, DOCUMENT],
    }


class _EchoColourExplorer(_ColourExplorer):
    """Reports the colour column it receives."""

    def launch_exploration(self, dataset, explorer_info):
        return {"colour_column": self.kwargs.get("colour_column", "missing")}


@pytest.fixture(name="registered", autouse=True)
def register_column_explorers(client: TestClient):
    registry = client.app.container["component_registry"]
    registry.register_component(_GroupExplorer)
    registry.register_component(_ColourExplorer)
    registry.register_component(_EchoColourExplorer)
    registry.register_component(_DocumentColourExplorer)
    yield
    registry.unregister_component(_DocumentColourExplorer)
    registry.unregister_component(_EchoColourExplorer)
    registry.unregister_component(_ColourExplorer)
    registry.unregister_component(_GroupExplorer)


@pytest.fixture(name="notebook")
def create_notebook(client: TestClient, dataset_1):
    response = client.post(
        "/api/v1/notebook/",
        json={"dataset_id": dataset_1.id, "name": "explorer column field test"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _post(client, notebook, exploration_type, columns, parameters):
    return client.post(
        "/api/v1/explorer/",
        json={
            "notebook_id": notebook["id"],
            "exploration_type": exploration_type,
            "columns": [{"columnName": name} for name in columns],
            "parameters": parameters,
            "name": "with a column field",
        },
    )


def _row(client, explorer_id) -> Explorer:
    with client.app.container["session_factory"]() as db:
        row = db.get(Explorer, explorer_id)
        db.expunge(row)
        return row


def _set_parameters(client, explorer_id, parameters):
    with client.app.container["session_factory"]() as db:
        db.get(Explorer, explorer_id).parameters = parameters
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


def test_the_components_endpoint_serves_the_declaration(client):
    response = client.get(
        "/api/v1/component/_GroupExplorer/", headers={"Accept-Language": "en"}
    )
    assert response.status_code == 200, response.text

    field = response.json()["schema"]["properties"]["group_column"]
    assert field["x-dashai-column"] == {
        "allowed_types": ["Integer", "Categorical"],
        "non_allowed_dtypes": [],
        "required": True,
        "scope": "outside",
    }


# --------------------------------------------------------------------------- #
# Creation
# --------------------------------------------------------------------------- #


def test_the_column_is_stored_in_the_parameters(client, notebook):
    response = _post(
        client,
        notebook,
        "_GroupExplorer",
        ["SepalLengthCm"],
        {"group_column": "Species"},
    )

    assert response.status_code == 201, response.text
    assert _row(client, response.json()["id"]).parameters == {"group_column": "Species"}


@pytest.mark.parametrize("parameters", [{}, {"group_column": None}])
def test_a_required_column_cannot_be_left_out(client, notebook, parameters):
    response = _post(client, notebook, "_GroupExplorer", ["SepalLengthCm"], parameters)

    assert response.status_code == 400
    assert response.json()["detail"] == "Parameter 'group_column' requires a column"


def test_an_optional_column_can_be_left_out(client, notebook):
    response = _post(client, notebook, "_ColourExplorer", ["SepalLengthCm"], {})

    assert response.status_code == 201, response.text


def test_an_empty_optional_column_is_stored_as_none(client, notebook):
    response = _post(
        client, notebook, "_ColourExplorer", ["SepalLengthCm"], {"colour_column": ""}
    )

    assert response.status_code == 201, response.text
    assert response.json()["parameters"] == {"colour_column": None}
    assert _row(client, response.json()["id"]).parameters == {"colour_column": None}


def test_an_empty_required_column_is_refused_as_unset(client, notebook):
    response = _post(
        client, notebook, "_GroupExplorer", ["SepalLengthCm"], {"group_column": ""}
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Parameter 'group_column' requires a column"


def test_a_column_that_is_not_in_the_dataset_is_refused(client, notebook):
    response = _post(
        client, notebook, "_GroupExplorer", ["SepalLengthCm"], {"group_column": "Genus"}
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "The column 'Genus' of parameter 'group_column' is not a column of the dataset"
    )


def test_a_column_of_another_type_is_refused(client, notebook):
    response = _post(
        client,
        notebook,
        "_GroupExplorer",
        ["SepalLengthCm"],
        {"group_column": "SepalWidthCm"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "The column 'SepalWidthCm' of parameter 'group_column' is Float, and the "
        "parameter takes a column of type Integer, Categorical"
    )


def test_a_column_inside_the_scope_is_refused_unless_the_field_allows_it(
    client, notebook
):
    refused = _post(
        client,
        notebook,
        "_GroupExplorer",
        ["SepalLengthCm", "Species"],
        {"group_column": "Species"},
    )
    allowed = _post(
        client,
        notebook,
        "_ColourExplorer",
        ["SepalLengthCm", "Species"],
        {"colour_column": "Species"},
    )

    assert refused.status_code == 400
    assert refused.json()["detail"] == (
        "The column 'Species' of parameter 'group_column' is also among the "
        "selected columns"
    )
    assert allowed.status_code == 201, allowed.text


def test_a_patch_checks_the_column_it_sends(client, notebook):
    response = _post(
        client,
        notebook,
        "_GroupExplorer",
        ["SepalLengthCm"],
        {"group_column": "Species"},
    )

    response = client.patch(
        f"/api/v1/explorer/{response.json()['id']}/",
        json={
            "columns": [{"columnName": "SepalLengthCm"}],
            "parameters": {"group_column": "SepalWidthCm"},
        },
    )

    assert response.status_code == 400


def test_a_patch_keeps_the_name_it_does_not_send(client, notebook):
    explorer_id = _post(
        client,
        notebook,
        "_GroupExplorer",
        ["SepalLengthCm"],
        {"group_column": "Species"},
    ).json()["id"]
    body = {
        "columns": [{"columnName": "SepalLengthCm"}],
        "parameters": {"group_column": "Species"},
    }

    kept = client.patch(f"/api/v1/explorer/{explorer_id}/", json=body)
    cleared = client.patch(
        f"/api/v1/explorer/{explorer_id}/", json={**body, "name": None}
    )

    assert kept.status_code == 200, kept.text
    assert kept.json()["name"] == "with a column field"
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["name"] is None
    assert _row(client, explorer_id).name is None


def test_a_document_notebook_refuses_a_column(client):
    notebook = {
        "id": create_document_notebook(
            client, "column_field_document", ["alpha beta", "gamma"]
        )
    }

    with_column = _post(
        client, notebook, "_DocumentColourExplorer", ["Text"], {"colour_column": "Text"}
    )
    without_column = _post(client, notebook, "_DocumentColourExplorer", ["Text"], {})

    assert with_column.status_code == 400, with_column.text
    assert with_column.json()["detail"] == (
        "Parameter 'colour_column' takes a column, and documents have no columns"
    )
    assert without_column.status_code == 201, without_column.text


# --------------------------------------------------------------------------- #
# Running
# --------------------------------------------------------------------------- #


def test_the_column_is_loaded_after_the_scope_and_not_selected(client, notebook):
    response = _post(
        client,
        notebook,
        "_GroupExplorer",
        ["PetalWidthCm", "SepalLengthCm", "PetalWidthCm"],
        {"group_column": "Species"},
    )

    result = _explore(client, response.json()["id"])

    assert result == {
        "loaded": ["PetalWidthCm", "SepalLengthCm", "Species"],
        "selected": ["PetalWidthCm", "SepalLengthCm", "PetalWidthCm"],
    }


def test_a_column_also_in_the_scope_is_loaded_once(client, notebook):
    response = _post(
        client,
        notebook,
        "_ColourExplorer",
        ["Species", "SepalLengthCm"],
        {"colour_column": "Species"},
    )

    result = _explore(client, response.json()["id"])

    assert result["loaded"] == ["Species", "SepalLengthCm"]


def test_an_optional_column_left_out_loads_only_the_scope(client, notebook):
    response = _post(client, notebook, "_ColourExplorer", ["SepalLengthCm"], {})

    result = _explore(client, response.json()["id"])

    assert result == {"loaded": ["SepalLengthCm"], "selected": ["SepalLengthCm"]}


@pytest.mark.parametrize("stored", ["", None])
def test_the_explorer_receives_an_empty_column_as_none(client, notebook, stored):
    response = _post(client, notebook, "_EchoColourExplorer", ["SepalLengthCm"], {})
    explorer_id = response.json()["id"]
    # As an exploration stored before the API cleaned the column fields.
    _set_parameters(client, explorer_id, {"colour_column": stored})

    assert _explore(client, explorer_id) == {"colour_column": None}


@pytest.mark.parametrize("parameters", [{}, {"group_column": None}])
def test_an_exploration_saved_before_its_column_must_be_created_again(
    client, notebook, parameters
):
    response = _post(
        client,
        notebook,
        "_GroupExplorer",
        ["SepalLengthCm"],
        {"group_column": "Species"},
    )
    explorer_id = response.json()["id"]
    # As every exploration stored before its explorer asked for the column.
    _set_parameters(client, explorer_id, parameters)

    with pytest.raises(JobError) as raised:
        ExplorerJob(explorer_id=explorer_id).run()

    assert str(raised.value) == (
        "This exploration has no 'Group labels' column, which explorer "
        "_GroupExplorer requires: it was created before the explorer asked for "
        "that column. Create the exploration again to choose it."
    )
    assert _row(client, explorer_id).status == ExplorerStatus.ERROR


def test_a_column_no_longer_in_the_dataset_is_refused(client, notebook):
    response = _post(
        client,
        notebook,
        "_GroupExplorer",
        ["SepalLengthCm"],
        {"group_column": "Species"},
    )
    explorer_id = response.json()["id"]
    _set_parameters(client, explorer_id, {"group_column": "Removed"})

    with pytest.raises(JobError) as raised:
        ExplorerJob(explorer_id=explorer_id).run()

    assert str(raised.value) == (
        "The column 'Removed' of parameter 'group_column' is not a column of the "
        "dataset. Create the exploration again with a column the dataset has."
    )
    assert _row(client, explorer_id).status == ExplorerStatus.ERROR


def test_a_column_whose_type_changed_is_refused(client, notebook):
    response = _post(
        client,
        notebook,
        "_GroupExplorer",
        ["SepalLengthCm"],
        {"group_column": "Species"},
    )
    explorer_id = response.json()["id"]
    _set_parameters(client, explorer_id, {"group_column": "SepalWidthCm"})

    with pytest.raises(JobError) as raised:
        ExplorerJob(explorer_id=explorer_id).run()

    # The column is still there: the advice to choose a column the dataset
    # has would be wrong, and the message already names the allowed types.
    assert str(raised.value) == (
        "The column 'SepalWidthCm' of parameter 'group_column' is Float, and the "
        "parameter takes a column of type Integer, Categorical."
    )
