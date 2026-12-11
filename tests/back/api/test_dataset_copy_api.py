import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from DashAI.back.core.enums.status import DatasetStatus
from DashAI.back.dependencies.database.models import Dataset

URL = "/api/v1/dataset/copy"


def test_a_finished_dataset_is_copied_with_its_files(
    client: TestClient, dataset_1: Dataset
) -> None:
    response = client.post(URL, json={"dataset_id": dataset_1.id})

    assert response.status_code == 201, response.text
    copied = Path(response.json()["file_path"])
    assert copied.name == f"{dataset_1.name}_copy"
    assert (copied / "dataset" / "data.arrow").is_file()


@pytest.mark.parametrize(
    ("status", "stored", "detail"),
    [
        (DatasetStatus.ERROR, "empty", "Original dataset is not in finished state"),
        (DatasetStatus.FINISHED, "empty", "Original dataset has no stored files"),
        (DatasetStatus.FINISHED, "missing", "Original dataset has no stored files"),
    ],
)
def test_a_dataset_without_stored_files_is_not_copied(
    client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    status: DatasetStatus,
    stored: str,
    detail: str,
) -> None:
    (tmp_path / "pyproject.toml").write_text("[project]", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    file_path = {"empty": "", "missing": str(tmp_path / "gone")}[stored]
    name = f"failed_{uuid.uuid4().hex[:8]}"
    with client.app.container["session_factory"]() as db:
        dataset = Dataset(name=name, file_path=file_path, status=status)
        db.add(dataset)
        db.commit()
        dataset_id = dataset.id

    response = client.post(URL, json={"dataset_id": dataset_id})

    assert response.status_code == 422, response.text
    assert response.json()["detail"] == detail
    datasets_path = Path(client.app.container["config"]["DATASETS_PATH"])
    assert not (datasets_path / f"{name}_copy").exists()
