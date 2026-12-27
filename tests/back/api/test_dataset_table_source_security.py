"""Stored-table endpoints find the folder by id, never from a request path.

They used to read whatever folder a ``path`` query parameter named, so any
DashAI dataset folder on the disk could be read or exported. The request now
names the row (``source`` and ``id``) and the folder comes from the database.
"""

import pytest

from DashAI.back.dependencies.database.models import LocalExplainer, Notebook

ENDPOINTS = [
    "/api/v1/dataset/filter/",
    "/api/v1/dataset/sample/file",
    "/api/v1/dataset/file/info",
    "/api/v1/dataset/types/file",
    "/api/v1/dataset/file/",
    "/api/v1/dataset/export/csv",
]


@pytest.fixture(name="other_sources", scope="module")
def fixture_other_sources(client, dataset_1):
    """A notebook and a local explainer whose tables are dataset_1's folder."""
    with client.app.container["session_factory"]() as db:
        notebook = Notebook(dataset_id=dataset_1.id, file_path=dataset_1.file_path)
        explainer = LocalExplainer(
            run_id=0,
            explainer_name="Test",
            dataset_id=dataset_1.id,
            input_dataset_path=dataset_1.file_path,
            parameters={},
            fit_parameters={},
            scope={},
        )
        db.add_all([notebook, explainer])
        db.commit()
        ids = {"notebook": notebook.id, "explainer": explainer.id}
    yield ids
    with client.app.container["session_factory"]() as db:
        db.delete(db.get(Notebook, ids["notebook"]))
        db.delete(db.get(LocalExplainer, ids["explainer"]))
        db.commit()


@pytest.mark.parametrize("endpoint", ENDPOINTS)
def test_a_dataset_table_is_read_by_id(client, dataset_1, endpoint):
    response = client.get(endpoint, params={"source": "dataset", "id": dataset_1.id})

    assert response.status_code == 200, response.text


@pytest.mark.parametrize("source", ["notebook", "explainer"])
def test_other_tables_are_read_by_id(client, other_sources, source):
    response = client.get(
        "/api/v1/dataset/file/",
        params={"source": source, "id": other_sources[source]},
    )

    assert response.status_code == 200, response.text


@pytest.mark.parametrize("endpoint", ENDPOINTS)
def test_a_path_is_no_longer_accepted(client, dataset_1, endpoint):
    response = client.get(endpoint, params={"path": dataset_1.file_path})

    assert response.status_code == 422


@pytest.mark.parametrize("source", ["dataset", "notebook", "prediction", "explainer"])
def test_a_missing_row_answers_404(client, source):
    response = client.get(
        "/api/v1/dataset/file/", params={"source": source, "id": 999999}
    )

    assert response.status_code == 404


def test_an_unknown_source_is_refused(client, dataset_1):
    response = client.get(
        "/api/v1/dataset/file/", params={"source": "folder", "id": dataset_1.id}
    )

    assert response.status_code == 422
