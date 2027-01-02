"""Tests for the dataset_source API endpoints."""

import json
import os
import shutil
from typing import Any, Dict

import pytest
from fastapi.testclient import TestClient

from DashAI.back.core.enums.status import DatafileStatus
from DashAI.back.dataloaders.classes.arff_dataloader import ARFFDataLoader
from DashAI.back.dataloaders.classes.dataloader import BaseDataLoader
from DashAI.back.dataset_sources.base_dataset_source import (
    BaseDatasetSource,
    DatasetEntry,
    SearchPage,
)
from DashAI.back.dependencies.database.models import Datafile, Dataset
from DashAI.back.dependencies.registry import ComponentRegistry
from DashAI.back.job.dataset_job import DatasetJob


class MockDataLoader(BaseDataLoader):
    """Minimal DataLoader for testing the hub import path."""

    name = "MockDataLoader"

    @classmethod
    def get_schema(cls):
        return {}

    def load_data(
        self,
        filepath_or_buffer: str,
        temp_path: str,
        params: Dict[str, Any],
        n_sample=None,
    ):
        import pandas as pd

        from DashAI.back.dataloaders.classes.dashai_dataset import (
            to_dashai_dataset,
        )

        dataset_df = pd.read_csv(filepath_or_buffer)
        return to_dashai_dataset(dataset_df)


class CachingDataLoader(MockDataLoader):
    """DataLoader that leaves a cache file in temp_path, like CSVDataLoader."""

    name = "CachingDataLoader"

    def load_data(self, filepath_or_buffer, temp_path, params, n_sample=None):
        with open(os.path.join(temp_path, "loader-cache.arrow"), "w") as f:
            f.write("cache")
        return super().load_data(filepath_or_buffer, temp_path, params, n_sample)


class MockDatasetSource(BaseDatasetSource):
    DISPLAY_NAME = "Mock Source"
    DESCRIPTION = "Mock for testing"

    def search(self, query, limit=20, cursor=None, **filters):
        if query == "error":
            return SearchPage()
        if query == "refused":
            raise ConnectionError("The source refused the search.")
        return SearchPage(
            entries=[
                DatasetEntry(
                    id="mock/dataset",
                    name="Mock Dataset",
                    description="A mock dataset",
                    tags=["tabular"],
                    size_bytes=1024,
                    url="https://mock.example.com/mock-dataset",
                    source="MockDatasetSource",
                )
            ]
        )

    def get_info(self, dataset_id):
        if dataset_id != "mock/dataset":
            return None
        entry = self.search("").entries[0]
        entry.license = "CC0"
        entry.version = "3"
        return entry

    def download_dataset(self, dataset_id, temp_path):
        csv_path = os.path.join(temp_path, "mock.csv")
        with open(csv_path, "w") as f:
            f.write("col_a,col_b\n1,x\n2,y\n3,z\n")
        return csv_path

    @classmethod
    def get_schema(cls):
        return {}


@pytest.fixture(autouse=True, name="test_registry_hub")
def setup_test_registry(client, monkeypatch):
    container = client.app.container
    test_registry = ComponentRegistry(
        initial_components=[
            MockDatasetSource,
            MockDataLoader,
            CachingDataLoader,
            ARFFDataLoader,
        ]
    )
    monkeypatch.setitem(container._services, "component_registry", test_registry)
    return test_registry


@pytest.fixture
def ready_datafile(client, tmp_path):
    """Create a READY Datafile record with a real CSV on disk."""
    local_dir = tmp_path / "datafile"
    local_dir.mkdir()
    (local_dir / "mock.csv").write_text("col_a,col_b\n1,x\n2,y\n3,z\n")

    resp = client.post(
        "/api/v1/datafile/",
        json={
            "source_name": "MockDatasetSource",
            "dataset_id": "mock/dataset",
            "name": "Mock Dataset",
        },
    )
    assert resp.status_code == 201
    datafile_id = resp.json()["id"]

    session_factory = client.app.container._services["session_factory"]
    with session_factory() as db:
        row = db.get(Datafile, datafile_id)
        row.status = DatafileStatus.READY
        row.local_path = str(local_dir)
        db.commit()

    return datafile_id


def test_list_sources(client: TestClient):
    response = client.get("/api/v1/component/?select_types=DatasetSource")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["name"] == "MockDatasetSource"
    assert data[0]["type"] == "DatasetSource"
    assert "compatible_components" not in data[0]


def test_search_returns_entries(client: TestClient):
    response = client.get(
        "/api/v1/dataset-source/MockDatasetSource/search?q=test&limit=5"
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data["results"]) == 1
    assert data["results"][0]["id"] == "mock/dataset"
    assert data["results"][0]["name"] == "Mock Dataset"
    assert data["results"][0]["rows"] is None
    assert data["results"][0]["license"] is None
    assert data["results"][0]["version"] is None


def test_info_returns_the_licence_and_version(client: TestClient):
    response = client.get(
        "/api/v1/dataset-source/MockDatasetSource/mock%2Fdataset/info"
    )
    assert response.status_code == 200
    assert response.json()["license"] == "CC0"
    assert response.json()["version"] == "3"


def test_search_empty_result(client: TestClient):
    response = client.get("/api/v1/dataset-source/MockDatasetSource/search?q=error")
    assert response.status_code == 200
    data = response.json()
    assert data["results"] == []


def test_search_that_fails_tells_the_reason(client: TestClient):
    response = client.get("/api/v1/dataset-source/MockDatasetSource/search?q=refused")
    assert response.status_code == 502
    assert response.json()["detail"] == "The source refused the search."


def test_search_unknown_source(client: TestClient):
    response = client.get("/api/v1/dataset-source/UnknownSource/search?q=test")
    assert response.status_code == 404


def test_post_preview_with_dataloader(client: TestClient, ready_datafile):
    response = client.post(
        "/api/v1/dataset-source/MockDatasetSource/mock%2Fdataset/preview",
        json={
            "dataloader": "MockDataLoader",
            "params": {},
            "n_rows": 3,
            "datafile_id": ready_datafile,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "sample" in data
    assert "inferred_types" in data
    assert "preview_row_count" in data
    assert len(data["sample"]) == 3


@pytest.mark.parametrize("outside", ["absolute", "relative"])
def test_preview_refuses_a_selected_file_outside_the_download(
    client: TestClient, ready_datafile, tmp_path, outside
):
    secret = tmp_path / "secret.csv"
    secret.write_text("col_a,col_b\nsecret,1\n")
    selected = str(secret) if outside == "absolute" else "../secret.csv"

    response = client.post(
        "/api/v1/dataset-source/MockDatasetSource/mock%2Fdataset/preview",
        json={
            "dataloader": "MockDataLoader",
            "params": {},
            "n_rows": 3,
            "datafile_id": ready_datafile,
            "selected_file": selected,
        },
    )

    assert response.status_code == 400
    assert "secret" not in response.text


def test_preview_reads_a_selected_file_inside_the_download(
    client: TestClient, ready_datafile
):
    response = client.post(
        "/api/v1/dataset-source/MockDatasetSource/mock%2Fdataset/preview",
        json={
            "dataloader": "MockDataLoader",
            "params": {},
            "n_rows": 3,
            "datafile_id": ready_datafile,
            "selected_file": "mock.csv",
        },
    )

    assert response.status_code == 200
    assert len(response.json()["sample"]) == 3


def test_post_preview_missing_datafile_id(client: TestClient):
    response = client.post(
        "/api/v1/dataset-source/MockDatasetSource/mock%2Fdataset/preview",
        json={"dataloader": "MockDataLoader", "params": {}, "n_rows": 3},
    )
    assert response.status_code == 422


def test_import_endpoint_creates_dataset_and_job(client: TestClient):
    """POST import creates a Dataset record and enqueues a DatasetJob."""
    create_resp = client.post("/api/v1/dataset/", json={"name": "hub_import_test"})
    assert create_resp.status_code == 201
    dataset_id = create_resp.json()["id"]

    response = client.post(
        "/api/v1/dataset-source/MockDatasetSource/mock%2Fdataset/import",
        json={
            "dataset_id": dataset_id,
            "params": {},
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert "job_id" in data
    assert data["dataset_id"] == dataset_id


def test_import_endpoint_unknown_source(client: TestClient):
    response = client.post(
        "/api/v1/dataset-source/Unknown/some%2Fdataset/import",
        json={"dataset_id": 999, "params": {}},
    )
    assert response.status_code == 404


def _datafile_contents(client, datafile_id):
    session_factory = client.app.container._services["session_factory"]
    with session_factory() as db:
        local_path = db.get(Datafile, datafile_id).local_path
    return sorted(os.listdir(local_path))


def test_preview_keeps_loader_cache_out_of_datafile(client, ready_datafile):
    response = client.post(
        "/api/v1/dataset-source/MockDatasetSource/mock%2Fdataset/preview",
        json={
            "dataloader": "CachingDataLoader",
            "params": {},
            "n_rows": 3,
            "datafile_id": ready_datafile,
        },
    )
    assert response.status_code == 200
    assert _datafile_contents(client, ready_datafile) == ["mock.csv"]


def test_import_job_keeps_loader_cache_out_of_datafile(client, ready_datafile):
    session_factory = client.app.container._services["session_factory"]
    with session_factory() as db:
        entry = Dataset(name="hub_cache_test", file_path="")
        db.add(entry)
        db.commit()
        db.refresh(entry)
        job = DatasetJob(
            job_type="DatasetJob",
            kwargs={
                "dataset_id": entry.id,
                "source_name": "MockDatasetSource",
                "params": {
                    "datafile_id": ready_datafile,
                    "dataloader": "CachingDataLoader",
                    "dataloader_params": {},
                    "compute_metadata": False,
                },
            },
            db=db,
        )
        job.run()
        db.refresh(entry)
        assert entry.total_rows == 3

    assert _datafile_contents(client, ready_datafile) == ["mock.csv"]
    shutil.rmtree(entry.file_path, ignore_errors=True)


ARFF_WITH_NATIVE_TYPES = (
    """@relation declared
@attribute grade {1,2,3}
@attribute size numeric
@attribute note string
@data
1,1,red
2,2,red
?,3,?
"""
    + "1,1,red\n2,2,red\n" * 20
)


@pytest.fixture
def ready_arff(client, ready_datafile):
    """Leave an ARFF file as the only file of a READY datafile."""
    session_factory = client.app.container._services["session_factory"]
    with session_factory() as db:
        local_path = db.get(Datafile, ready_datafile).local_path
    os.remove(os.path.join(local_path, "mock.csv"))
    with open(os.path.join(local_path, "mock.arff"), "w") as file:
        file.write(ARFF_WITH_NATIVE_TYPES)
    return ready_datafile


def _preview_types(client, datafile_id, params):
    response = client.post(
        "/api/v1/dataset-source/MockDatasetSource/mock%2Fdataset/preview",
        json={
            "dataloader": "ARFFDataLoader",
            "params": params,
            "n_rows": 100,
            "datafile_id": datafile_id,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["sample"][2] == {"grade": None, "size": 3.0, "note": None}
    return {
        name: (info["type"], info["inference_reason"].get("source"))
        for name, info in data["inferred_types"].items()
    }


def test_preview_shows_the_native_types_when_asked(client, ready_arff):
    """The types of the file header, the same an uploaded file shows."""
    assert _preview_types(client, ready_arff, {"use_native_types": True}) == {
        "grade": ("Categorical", "arff_metadata"),
        "size": ("Float", "arff_metadata"),
        "note": ("Text", "arff_metadata"),
    }

    uploaded = client.post(
        "/api/v1/dataset/preview_with_types",
        files={"file": ("mock.arff", ARFF_WITH_NATIVE_TYPES)},
        data={
            "params": json.dumps(
                {"dataloader_name": "ARFFDataLoader", "use_native_types": True}
            )
        },
    )
    assert {
        name: info["type"] for name, info in uploaded.json()["inferred_types"].items()
    } == {"grade": "Categorical", "size": "Float", "note": "Text"}


@pytest.mark.parametrize("params", [{}, {"use_native_types": False}])
def test_preview_infers_the_types_otherwise(client, ready_arff, params):
    """Without the option every column is inferred from its values."""
    types = _preview_types(client, ready_arff, params)

    assert all(source != "arff_metadata" for _, source in types.values())
