"""A failed job's details name the entity it ran for and carry its error.

Lives under ``tests/back/api`` to reuse the ``client`` and ``dataset_1``
fixtures from this package's ``conftest.py``.
"""

import json

import numpy as np
from fastapi.testclient import TestClient

from tests.back.api.test_document_converter_job import UNDERSCORES, add_converter
from tests.back.api.test_forecasting_acceptance import CV, ROLLING, _monthly
from tests.back.api.test_preprocessing_job_cuts import _create
from tests.back.document_fixtures import create_document_notebook, image


def _enqueue_converter(client: TestClient, converter_id: int) -> str:
    response = client.post(
        "/api/v1/job/",
        data={
            "job_type": "ConverterJob",
            "kwargs": json.dumps({"converter_id": converter_id}),
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _details(client: TestClient, job_id: str) -> dict:
    response = client.get(f"/api/v1/job/{job_id}/details")
    assert response.status_code == 200, response.text
    return response.json()


def test_a_failed_dataset_converter_job_names_its_converter(
    client: TestClient, dataset_1
):
    notebook = client.post(
        "/api/v1/notebook/",
        json={"dataset_id": dataset_1.id, "name": "job details converter"},
    )
    assert notebook.status_code == 201, notebook.text
    converter = client.post(
        "/api/v1/converter/",
        json={
            "notebook_id": notebook.json()["id"],
            "converter": "ColumnRemover",
            "parameters": {
                "order": 0,
                "params": {},
                "scope": {"columns": [{"idx": 99}], "rows": []},
                "target": None,
            },
        },
    )
    assert converter.status_code == 201, converter.text
    converter_id = converter.json()["id"]

    details = _details(client, _enqueue_converter(client, converter_id))

    assert details["entity_type"] == "converter"
    assert details["entity_id"] == converter_id
    assert details["entity_name"] == "ColumnRemover"
    assert details["status"] == "error"
    assert "Error applying converters to dataset" in details["error"]


def test_a_failed_document_converter_job_names_its_converter(client: TestClient):
    notebook_id = create_document_notebook(
        client, "job_details_refused", ["a", image()]
    )
    converter_id = add_converter(
        client,
        notebook_id,
        "CharacterReplacer",
        UNDERSCORES,
        [{"columnName": "Text", "kinds": ["code"]}],
    )

    details = _details(client, _enqueue_converter(client, converter_id))

    assert details["entity_type"] == "converter"
    assert details["entity_id"] == converter_id
    assert details["status"] == "error"
    assert "Error applying CharacterReplacer to the document" in details["error"]


def test_a_failed_preprocessing_job_names_its_model_session(client, tmp_path):
    frame = _monthly().assign(promo=np.arange(48, dtype=float))
    frame.loc[5, "date"] = frame.loc[4, "date"]
    session = _create(client, tmp_path, frame, CV, ROLLING).json()

    details = _details(client, session["preprocessing_job_id"])

    assert details["entity_type"] == "model_session"
    assert details["entity_id"] == session["id"]
    assert details["status"] == "error"
    assert "The time index repeats 1 date(s)" in details["error"]
