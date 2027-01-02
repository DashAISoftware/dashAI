"""The name a hub download shows in the job queue."""

import pytest
from kink import di
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from DashAI.back.core.enums.status import DatafileStatus
from DashAI.back.dependencies.database.models import Datafile
from DashAI.back.job.datafile_job import DatafileJob


@pytest.fixture(name="sessions")
def _sessions(monkeypatch):
    engine = create_engine("sqlite://")
    Datafile.__table__.create(engine)
    factory = sessionmaker(engine)
    monkeypatch.setitem(di._services, "session_factory", factory)
    return factory


def _job(datafile_id):
    return DatafileJob(
        kwargs={
            "datafile_id": datafile_id,
            "source_name": "OpenMLDatasetSource",
            "dataset_source_id": "42585",
        }
    )


def test_a_hub_download_is_named_after_its_dataset(sessions):
    with sessions() as db:
        row = Datafile(
            source_name="OpenMLDatasetSource",
            dataset_id="42585",
            name="penguins",
            status=DatafileStatus.DOWNLOADING,
        )
        db.add(row)
        db.commit()
        datafile_id = row.id

    assert _job(datafile_id).get_job_name() == "Hub download: penguins"


def test_a_hub_download_without_a_record_does_not_show_an_id(sessions):
    assert _job(1).get_job_name() == "Hub download"
