"""COMPATIBILITY (remove with ``exploration/legacy_column_params.py``).

Explorations saved while their explorer took a column as a free text
parameter are upgraded when they run again: the value moves to its column
field, an old index becomes the column's name, and the results are the ones a
column field gives.
"""

import pytest

from DashAI.back.core.enums.status import ExplorerStatus
from DashAI.back.core.schema_fields import column_fields
from DashAI.back.dependencies.database.models import Explorer
from DashAI.back.exploration.legacy_column_params import LEGACY_COLUMN_PARAMS
from DashAI.back.job.base_job import JobError
from DashAI.back.job.explorer_job import ExplorerJob
from tests.back.api.test_explorer_column_params_net import (
    CLASS_OVERLAP_PARAMS,
    COLUMNS,
    IRIS_NUMERIC,
    _artifact,
    _create,
    _status,
    fixture_notebook,  # noqa: F401 - the ``notebook`` fixture
)


def _row(client, explorer_id) -> Explorer:
    with client.app.container["session_factory"]() as db:
        row = db.get(Explorer, explorer_id)
        db.expunge(row)
        return row


def _saved_overlap(client, notebook, value) -> int:
    return _create(
        client,
        notebook,
        "ClassOverlapExplorer",
        IRIS_NUMERIC,
        {**CLASS_OVERLAP_PARAMS, "target_column": value},
    )


def test_each_new_key_is_a_column_field_of_its_explorer(client):
    registry = client.app.container["component_registry"]
    for exploration_type, renames in LEGACY_COLUMN_PARAMS.items():
        fields = column_fields(registry[exploration_type]["class"].SCHEMA)
        for new in renames.values():
            assert new in fields, (exploration_type, new)


@pytest.mark.parametrize("value", [COLUMNS.index("Species"), "Species"])
def test_a_saved_exploration_runs_with_the_column_by_name(client, notebook, value):
    explorer_id = _saved_overlap(client, notebook, value)

    ExplorerJob(explorer_id=explorer_id).run()

    row = _row(client, explorer_id)
    assert row.status == ExplorerStatus.FINISHED
    assert row.parameters == {**CLASS_OVERLAP_PARAMS, "target_column": "Species"}
    by_name = _saved_overlap(client, notebook, "Species")
    ExplorerJob(explorer_id=by_name).run()
    assert _artifact(client, explorer_id) == _artifact(client, by_name)


def test_an_index_past_the_last_column_fails(client, notebook):
    explorer_id = _saved_overlap(client, notebook, len(COLUMNS))

    with pytest.raises(JobError) as raised:
        ExplorerJob(explorer_id=explorer_id).run()

    assert str(raised.value) == (
        f"Parameter 'target_column' of exploration ClassOverlapExplorer points "
        f"at column {len(COLUMNS)}, and the notebook's dataset has "
        f"{len(COLUMNS)} columns. Create the exploration again to choose the "
        "column."
    )
    assert _status(client, explorer_id) == ExplorerStatus.ERROR


def test_a_column_no_longer_in_the_dataset_fails(client, notebook):
    explorer_id = _saved_overlap(client, notebook, "Genus")

    with pytest.raises(JobError) as raised:
        ExplorerJob(explorer_id=explorer_id).run()

    assert str(raised.value) == (
        "The column 'Genus' of parameter 'target_column' is not a column of the "
        "notebook. Create the exploration again with a column the notebook's "
        "dataset has."
    )


def test_an_exploration_without_the_old_key_is_left_alone(client, notebook):
    explorer_id = _create(
        client, notebook, "ClassOverlapExplorer", IRIS_NUMERIC, CLASS_OVERLAP_PARAMS
    )

    with pytest.raises(JobError) as raised:
        ExplorerJob(explorer_id=explorer_id).run()

    assert str(raised.value).startswith(
        "This exploration has no 'Class column' column, which explorer "
        "ClassOverlapExplorer requires"
    )
    assert _row(client, explorer_id).parameters == CLASS_OVERLAP_PARAMS
