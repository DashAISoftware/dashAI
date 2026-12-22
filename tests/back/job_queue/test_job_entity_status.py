"""Every job leaves its entity cancelled on a cancel and in error on a failure."""

import pytest

from DashAI.back.core.enums.status import DatafileStatus
from DashAI.back.job.base_job import BaseJob
from DashAI.back.job.converter_job import ConverterJob
from DashAI.back.job.datafile_job import DatafileJob
from DashAI.back.job.dataset_job import DatasetJob
from DashAI.back.job.document_job import DocumentJob
from DashAI.back.job.explainer_job import ExplainerJob
from DashAI.back.job.explorer_job import ExplorerJob
from DashAI.back.job.generative_job import GenerativeJob
from DashAI.back.job.model_job import ModelJob
from DashAI.back.job.predict_job import PredictJob
from DashAI.back.job.preprocessing_job import PreprocessingJob
from DashAI.back.job.RAG_job import RAGJob
from DashAI.back.job.report_job import ReportJob


class _Entity:
    """Row stand in that records which status setter a job called."""

    def __init__(self):
        self.calls = []
        self.status = None
        self.error_message = "stale"
        self.preprocessing_status = "pending"

    def set_status_as_error(self, end_time=None) -> None:
        self.calls.append("error")

    def set_status_as_cancelled(self) -> None:
        self.calls.append("cancelled")

    def set_progress(self, progress) -> None:
        self.calls.append(f"progress={progress}")


class _Session:
    """Session stand in that hands out one entity for any lookup."""

    def __init__(self, entity: _Entity):
        self.entity = entity

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def get(self, *args):
        return self.entity

    def query(self, *args):
        return self

    def commit(self) -> None:
        return None


ENTITY_JOBS = [
    pytest.param(ModelJob, {"run_id": 1}, id="run"),
    pytest.param(PredictJob, {"prediction_id": 1}, id="prediction"),
    pytest.param(
        ExplainerJob,
        {"explainer_id": 1, "explainer_scope": "global"},
        id="global_explainer",
    ),
    pytest.param(
        ExplainerJob,
        {"explainer_id": 1, "explainer_scope": "local"},
        id="local_explainer",
    ),
    pytest.param(ExplorerJob, {"explorer_id": 1}, id="explorer"),
    pytest.param(ConverterJob, {"converter_id": 1}, id="converter"),
    pytest.param(DatasetJob, {"dataset_id": 1}, id="dataset"),
    pytest.param(DocumentJob, {"document_id": 1}, id="document"),
    pytest.param(ReportJob, {"report_id": 1}, id="report"),
]

PROCESS_JOBS = [GenerativeJob, RAGJob]


@pytest.mark.parametrize(("job_class", "kwargs"), ENTITY_JOBS)
def test_a_cancelled_job_leaves_its_entity_cancelled(job_class, kwargs):
    entity = _Entity()

    job_class(**kwargs).set_status_as_cancelled(
        session_factory=lambda: _Session(entity)
    )

    assert entity.calls == ["cancelled"]


@pytest.mark.parametrize(("job_class", "kwargs"), ENTITY_JOBS)
def test_a_failed_job_still_leaves_its_entity_in_error(job_class, kwargs):
    entity = _Entity()

    job_class(**kwargs).set_status_as_error(session_factory=lambda: _Session(entity))

    assert entity.calls == ["error"]


@pytest.mark.parametrize("job_class", PROCESS_JOBS)
def test_a_cancelled_chat_turn_is_cancelled_and_stops_its_progress(job_class):
    entity = _Entity()

    job_class(generative_process_id=1).set_status_as_cancelled(
        session_factory=lambda: _Session(entity)
    )

    assert entity.calls == ["cancelled", "progress=None"]


@pytest.mark.parametrize("job_class", PROCESS_JOBS)
def test_a_failed_chat_turn_is_still_in_error(job_class):
    entity = _Entity()

    job_class(generative_process_id=1).set_status_as_error(
        session_factory=lambda: _Session(entity)
    )

    assert entity.calls == ["error", "progress=None"]


def test_a_cancelled_download_is_cancelled_without_an_error_message():
    entity = _Entity()

    DatafileJob(datafile_id=1).set_status_as_cancelled(
        session_factory=lambda: _Session(entity)
    )

    assert entity.status == DatafileStatus.CANCELLED
    assert entity.error_message is None


def test_a_failed_download_is_still_in_error():
    entity = _Entity()

    DatafileJob(datafile_id=1).set_status_as_error(
        session_factory=lambda: _Session(entity)
    )

    assert entity.status == DatafileStatus.ERROR


def test_a_cancelled_preprocessing_is_cancelled_not_failed():
    entity = _Entity()

    PreprocessingJob(model_session_id=1).set_status_as_cancelled(
        session_factory=lambda: _Session(entity)
    )

    assert entity.preprocessing_status == "cancelled"


def test_a_failed_preprocessing_is_still_failed():
    entity = _Entity()

    PreprocessingJob(model_session_id=1).set_status_as_error(
        session_factory=lambda: _Session(entity)
    )

    assert entity.preprocessing_status == "failed"


class _JobWithoutCancelledStatus(BaseJob):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.marked = []

    def set_status_as_delivered(self) -> None:
        return None

    def set_status_as_error(self) -> None:
        self.marked.append("error")

    def get_job_name(self) -> str:
        return "No cancelled status"

    def run(self) -> None:
        return None


def test_a_job_without_a_cancelled_status_falls_back_to_error():
    job = _JobWithoutCancelledStatus()

    job.set_status_as_cancelled()

    assert job.marked == ["error"]
