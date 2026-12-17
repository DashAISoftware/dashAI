import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from DashAI.back.core.enums.status import DatasetStatus
from DashAI.back.dependencies.database.models import Dataset


def _stored_dataset(client: TestClient, status: DatasetStatus, file_path: str) -> int:
    with client.app.container["session_factory"]() as db:
        dataset = Dataset(
            name=f"stored_{uuid.uuid4().hex[:8]}", file_path=file_path, status=status
        )
        db.add(dataset)
        db.commit()
        return dataset.id


def test_delete_notebook(client: TestClient, dataset_1: Dataset) -> None:
    response = client.post(
        "/api/v1/notebook/",
        json={"name": "delete_me", "dataset_id": dataset_1.id},
    )
    assert response.status_code == 201, response.text
    notebook_id = response.json()["id"]

    response = client.delete(f"/api/v1/notebook/{notebook_id}")
    assert response.status_code == 204, response.text

    response = client.get(f"/api/v1/notebook/{notebook_id}")
    assert response.status_code == 404, response.text

    response = client.delete("/api/v1/notebook/10000")
    assert response.status_code == 404, response.text


def test_bulk_delete_notebooks(client: TestClient, dataset_1: Dataset) -> None:
    created_ids = []
    for name in ["bulk_delete_notebook_1", "bulk_delete_notebook_2"]:
        response = client.post(
            "/api/v1/notebook/",
            json={"name": name, "dataset_id": dataset_1.id},
        )
        assert response.status_code == 201, response.text
        created_ids.append(response.json()["id"])

    # A non-existent id mixed in should be skipped rather than failing the batch.
    response = client.request(
        "DELETE",
        "/api/v1/notebook/",
        json={"ids": [*created_ids, 999999]},
    )
    assert response.status_code == 204, response.text

    for notebook_id in created_ids:
        response = client.get(f"/api/v1/notebook/{notebook_id}")
        assert response.status_code == 404, response.text


@pytest.mark.parametrize(
    ("status", "stored"),
    [
        (DatasetStatus.ERROR, "empty"),
        (DatasetStatus.FINISHED, "empty"),
        (DatasetStatus.FINISHED, "missing"),
        (DatasetStatus.STARTED, "ready"),
    ],
)
def test_notebook_from_failed_iris_upload_is_refused_without_copying_files(
    client: TestClient,
    dataset_1: Dataset,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    status: DatasetStatus,
    stored: str,
) -> None:
    (tmp_path / "pyproject.toml").write_text("[project]", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    file_path = {
        "empty": "",
        "missing": str(tmp_path / "gone"),
        "ready": dataset_1.file_path,
    }[stored]
    dataset_id = _stored_dataset(client, status, file_path)
    datasets_path = Path(client.app.container["config"]["DATASETS_PATH"])
    before = set(datasets_path.iterdir())

    response = client.post(
        "/api/v1/notebook/", json={"name": "early", "dataset_id": dataset_id}
    )

    assert response.status_code == 422, response.text
    assert response.json()["detail"] == "Dataset is not ready"
    assert set(datasets_path.iterdir()) == before
