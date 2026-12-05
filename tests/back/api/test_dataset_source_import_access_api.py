"""Importing from an external source writes a dataset, so it is checked.

The import route enqueues a ``DatasetJob`` on the dataset given in the body
without going through ``/job/``. It must check the job the same way: the
dataset must be in a project where the user writes datasets, and universal
datasets are written only by administrators. Otherwise a client could
overwrite another project's dataset, or delete its files by cancelling.

The queue is replaced so the jobs are only enqueued, never run.
"""

import itertools
from types import SimpleNamespace

import pytest

from DashAI.back.dependencies.database.models import Dataset, Project
from tests.back.api.member_project import member_project_id

PASSWORD = "secret-pass-123"
URL = "/api/v1/dataset-source/OpenMLDatasetSource/61/import"
_counter = itertools.count()


@pytest.fixture
def enqueued(client, monkeypatch):
    jobs = []

    def put(job):
        jobs.append(job)
        return SimpleNamespace(id="captured")

    monkeypatch.setattr(client.app.container["job_queue"], "put", put)
    return jobs


def _dataset(client, project_id):
    with client.app.container["session_factory"]() as db:
        dataset = Dataset(
            name=f"import_target{next(_counter)}", file_path="", project_id=project_id
        )
        db.add(dataset)
        db.commit()
        return dataset.id


def _foreign_project(client):
    with client.app.container["session_factory"]() as db:
        project = Project(name=f"Foreign import {next(_counter)}")
        db.add(project)
        db.commit()
        return project.id


def _import(client, dataset_id):
    return client.post(URL, json={"dataset_id": dataset_id, "params": {}})


def test_importing_into_a_dataset_of_the_project(client, enqueued):
    dataset_id = _dataset(client, member_project_id(client))

    response = _import(client, dataset_id)

    assert response.status_code == 201, response.text
    assert len(enqueued) == 1


def test_datasets_of_other_projects_look_missing(client, enqueued):
    dataset_id = _dataset(client, _foreign_project(client))

    response = _import(client, dataset_id)

    assert response.status_code == 404, response.text
    assert enqueued == []


def test_only_administrators_import_into_universal_datasets(client, enqueued):
    dataset_id = _dataset(client, None)

    response = _import(client, dataset_id)

    assert response.status_code == 403, response.text
    assert enqueued == []
