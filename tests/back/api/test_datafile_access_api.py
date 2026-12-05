"""Datafiles belong to the user who downloaded them.

A download uses the credential of the user who asked for it and may hold
private or gated data, so only that user and the administrators see it, read
its files, delete it, download into it or import datasets from it. Each user
downloads a dataset once: another user's download of the same dataset is a
datafile of their own.

The queue is replaced so the jobs are only enqueued, never run.
"""

import itertools
import json
from types import SimpleNamespace

import pytest

from DashAI.back.core.enums.status import DatafileStatus
from DashAI.back.dependencies.database.models import Datafile, Dataset
from tests.back.api.as_admin import as_admin
from tests.back.api.member_project import member_project_id

PASSWORD = "secret-pass-123"
URL = "/api/v1/datafile/"
SOURCE = "OpenMLDatasetSource"
_counter = itertools.count()


def _login(client, username):
    client.cookies.clear()
    response = client.post(
        "/api/v1/auth/login", json={"identifier": username, "password": PASSWORD}
    )
    assert response.status_code == 200, response.text


@pytest.fixture(scope="module")
def stranger(client):
    """Another user, signed in only inside the ``as_stranger`` blocks."""
    username = f"datafilestranger{next(_counter)}"
    client.cookies.clear()
    response = client.post(
        "/api/v1/auth/register",
        json={
            "username": username,
            "email": f"{username}@example.com",
            "password": PASSWORD,
            "social_name": username,
        },
    )
    assert response.status_code == 201, response.text
    _login(client, "testmember")
    return username


@pytest.fixture
def as_stranger(client, stranger):
    class _Block:
        def __enter__(self):
            _login(client, stranger)

        def __exit__(self, *_):
            _login(client, "testmember")

    return _Block()


@pytest.fixture
def enqueued(client, monkeypatch):
    jobs = []

    def put(job):
        jobs.append(job)
        return SimpleNamespace(id="captured")

    monkeypatch.setattr(client.app.container["job_queue"], "put", put)
    return jobs


def _create(client, dataset_id=None):
    response = client.post(
        URL,
        json={
            "source_name": SOURCE,
            "dataset_id": dataset_id or f"ds{next(_counter)}",
            "name": "a download",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _ready(client, datafile_id, tmp_path):
    folder = tmp_path / f"datafile{datafile_id}"
    folder.mkdir()
    (folder / "data.csv").write_text("a,b\n1,x\n", encoding="utf-8")
    with client.app.container["session_factory"]() as db:
        row = db.get(Datafile, datafile_id)
        row.status = DatafileStatus.READY
        row.local_path = str(folder)
        db.commit()
    return folder


def _ids(response):
    assert response.status_code == 200, response.text
    return {row["id"] for row in response.json()}


def test_each_user_lists_their_own_datafiles(client, as_stranger):
    mine = _create(client)
    with as_stranger:
        theirs = _create(client)
        assert _ids(client.get(URL)) & {mine, theirs} == {theirs}

    assert _ids(client.get(URL)) & {mine, theirs} == {mine}
    assert {mine, theirs} <= _ids(as_admin(client).get(URL))


def test_each_user_downloads_a_dataset_once(client, as_stranger):
    dataset_id = f"shared{next(_counter)}"
    mine = _create(client, dataset_id)
    assert _create(client, dataset_id) == mine
    with as_stranger:
        assert _create(client, dataset_id) != mine


def test_the_datafiles_of_others_look_missing(client, as_stranger, tmp_path):
    datafile_id = _create(client)
    folder = _ready(client, datafile_id, tmp_path)

    with as_stranger:
        assert client.get(f"{URL}{datafile_id}").status_code == 404
        assert client.get(f"{URL}{datafile_id}/files").status_code == 404
        assert client.delete(f"{URL}{datafile_id}").status_code == 404
    assert folder.exists()

    assert as_admin(client).get(f"{URL}{datafile_id}").status_code == 200
    assert client.get(f"{URL}{datafile_id}/files").json() == ["data.csv"]
    assert client.delete(f"{URL}{datafile_id}").status_code == 204


def _download(client, datafile_id, dataset_source_id=None):
    if dataset_source_id is None:
        with client.app.container["session_factory"]() as db:
            dataset_source_id = db.get(Datafile, datafile_id).dataset_id
    # Nested under "kwargs", as the frontend sends it
    kwargs = {
        "kwargs": {
            "datafile_id": datafile_id,
            "source_name": SOURCE,
            "dataset_source_id": dataset_source_id,
        }
    }
    return client.post(
        "/api/v1/job/", data={"job_type": "DatafileJob", "kwargs": json.dumps(kwargs)}
    )


def test_only_the_owner_downloads_into_a_datafile(client, as_stranger, enqueued):
    datafile_id = _create(client)

    with as_stranger:
        assert _download(client, datafile_id).status_code == 404
    assert enqueued == []

    response = _download(client, datafile_id)
    assert response.status_code == 201, response.text
    assert len(enqueued) == 1


def test_a_download_gets_what_the_datafile_records(client, enqueued):
    datafile_id = _create(client)

    response = _download(client, datafile_id, dataset_source_id="something/else")

    assert response.status_code == 422, response.text
    assert enqueued == []


def _dataset(client):
    with client.app.container["session_factory"]() as db:
        dataset = Dataset(
            name=f"from_datafile{next(_counter)}",
            file_path="",
            project_id=member_project_id(client),
        )
        db.add(dataset)
        db.commit()
        return dataset.id


def _import(client, datafile_id):
    return client.post(
        f"/api/v1/dataset-source/{SOURCE}/61/import",
        json={
            "dataset_id": _dataset(client),
            "params": {"datafile_id": datafile_id, "dataloader": "CSVDataLoader"},
        },
    )


def test_only_the_owner_imports_from_a_datafile(client, as_stranger, enqueued):
    with as_stranger:
        theirs = _create(client)
    response = _import(client, theirs)
    assert response.status_code == 404, response.text
    assert enqueued == []

    response = _import(client, _create(client))
    assert response.status_code == 201, response.text
    assert len(enqueued) == 1


def _preview(client, datafile_id, selected_file=None):
    return client.post(
        f"/api/v1/dataset-source/{SOURCE}/61/preview",
        json={
            "datafile_id": datafile_id,
            "dataloader": "CSVDataLoader",
            "params": {"separator": ","},
            "selected_file": selected_file,
        },
    )


def test_only_the_owner_previews_a_datafile(client, as_stranger, tmp_path):
    datafile_id = _create(client)
    _ready(client, datafile_id, tmp_path)

    with as_stranger:
        assert _preview(client, datafile_id).status_code == 404
    response = _preview(client, datafile_id, "data.csv")
    assert response.status_code == 200, response.text


@pytest.mark.parametrize("escape", ["relative", "absolute"])
def test_a_preview_reads_only_files_in_the_download(client, tmp_path, escape):
    datafile_id = _create(client)
    _ready(client, datafile_id, tmp_path)
    outside = tmp_path / "outside.csv"
    outside.write_text("secret,data\n1,2\n", encoding="utf-8")
    selected = "../outside.csv" if escape == "relative" else str(outside)

    response = _preview(client, datafile_id, selected)

    assert response.status_code == 404, response.text


@pytest.mark.parametrize("escape", ["relative", "absolute"])
def test_an_import_reads_only_files_in_the_download(tmp_path, escape):
    from DashAI.back.job.base_job import JobError
    from DashAI.back.units.load_datafile_dataset_unit import _resolve_source_file

    folder = tmp_path / "download"
    folder.mkdir()
    (folder / "data.csv").write_text("a\n1\n", encoding="utf-8")
    outside = tmp_path / "outside.csv"
    outside.write_text("secret\n1\n", encoding="utf-8")
    selected = "../outside.csv" if escape == "relative" else str(outside)

    assert _resolve_source_file(str(folder), "data.csv").endswith("data.csv")
    with pytest.raises(JobError):
        _resolve_source_file(str(folder), selected)
