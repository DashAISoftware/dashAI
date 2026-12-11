from datetime import datetime, timedelta, timezone

import pytest
from pydantic import TypeAdapter

from DashAI.back.api.api_v1.schemas.data_documents_params import DataDocumentSchema
from DashAI.back.api.api_v1.schemas.datasets_params import Dataset
from DashAI.back.api.api_v1.schemas.explorers_params import Explorer
from DashAI.back.api.api_v1.schemas.folders_params import Folder
from DashAI.back.api.api_v1.schemas.notebook_params import Notebook
from DashAI.back.api.api_v1.schemas.server_time import ServerDatetime
from DashAI.back.core.enums.status import DatasetStatus, DocumentStatus, ExplorerStatus

STORED = datetime(2025, 7, 15, 9, 30, 15, 123456)


@pytest.mark.parametrize(
    ("schema", "fields", "time_fields"),
    [
        pytest.param(
            Dataset,
            {"id": 1, "name": "d", "file_path": "p", "status": DatasetStatus.FINISHED},
            ("created", "last_modified"),
            id="dataset",
        ),
        pytest.param(
            DataDocumentSchema,
            {"id": 1, "name": "doc", "status": DocumentStatus.FINISHED},
            ("created", "last_modified"),
            id="document",
        ),
        pytest.param(
            Explorer,
            {
                "id": 1,
                "notebook_id": 1,
                "exploration_type": "DescribeExplorer",
                "columns": [],
                "parameters": {},
                "status": ExplorerStatus.FINISHED,
            },
            ("created", "last_modified", "delivery_time", "start_time", "end_time"),
            id="explorer",
        ),
        pytest.param(
            Folder,
            {"id": 1, "name": "f"},
            ("created", "last_modified"),
            id="folder",
        ),
        pytest.param(
            Notebook,
            {"id": 1, "data_kind": "dataset", "file_path": "p"},
            ("created", "last_modified"),
            id="notebook",
        ),
    ],
)
def test_schema_sends_stored_times_with_the_server_offset(schema, fields, time_fields):
    """Every time a schema sends keeps the stored server local wall clock and
    adds the server offset of that date, so browsers in other zones convert it.
    """
    model = schema.model_validate({**fields, **dict.fromkeys(time_fields, STORED)})

    sent = model.model_dump(mode="json")

    for name in time_fields:
        sent_time = datetime.fromisoformat(sent[name])
        assert sent_time.utcoffset() is not None, (name, sent[name])
        assert sent_time.replace(tzinfo=None) == STORED
        assert sent_time.timestamp() == STORED.timestamp()


def test_time_that_already_has_a_zone_is_sent_unchanged():
    """A time that already carries its zone is not moved into the server's."""
    tokyo_time = datetime(2025, 7, 15, 9, 30, tzinfo=timezone(timedelta(hours=9)))

    sent = TypeAdapter(ServerDatetime).dump_python(tokyo_time, mode="json")

    assert sent == "2025-07-15T09:30:00+09:00"
