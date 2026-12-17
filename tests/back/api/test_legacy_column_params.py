"""COMPATIBILITY (remove with ``exploration/legacy_column_params.py``).

Explorations saved while their explorer took a column as a free text
parameter are upgraded when they run again: the value moves to its column
field, an old index becomes the column's name, and the results are the ones a
column field gives. These are the only tests that use an old key or an index:
the regression net uses the new keys, and its scopes and parameters are reused
here.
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
    COLOR_BY,
    COLOR_EXPLORERS,
    COLUMNS,
    IRIS_NUMERIC,
    OTHER_PARAMS,
    _artifact,
    _create,
    _figure,
    _run,
    _status,
    fixture_notebook,  # noqa: F401 - the ``notebook`` fixture
)


def _row(client, explorer_id) -> Explorer:
    with client.app.container["session_factory"]() as db:
        row = db.get(Explorer, explorer_id)
        db.expunge(row)
        return row


#: Each old key of the plotting explorers, with its new key.
LEGACY_CASES = [
    (exploration_type, old, new)
    for exploration_type, renames in sorted(LEGACY_COLUMN_PARAMS.items())
    if exploration_type != "ClassOverlapExplorer"
    for old, new in renames.items()
]


def _case_id(case) -> str:
    return "/".join(case)


def _net_case(exploration_type, new):
    """The scope, the other parameters and the column the net draws with."""
    if (exploration_type, new) in OTHER_PARAMS:
        return OTHER_PARAMS[(exploration_type, new)]
    param, scope, others = COLOR_EXPLORERS[exploration_type]
    assert param == new
    return scope, others, COLOR_BY[exploration_type]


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
        "dataset. Create the exploration again with a column the dataset has."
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


def test_each_old_key_has_a_case_in_the_net():
    for exploration_type, _, new in LEGACY_CASES:
        _net_case(exploration_type, new)


@pytest.mark.parametrize("form", ["name", "index"])
@pytest.mark.parametrize("case", LEGACY_CASES, ids=_case_id)
def test_an_old_key_runs_as_its_column_field(client, notebook, case, form):
    exploration_type, old, new = case
    scope, others, column = _net_case(exploration_type, new)
    value = column if form == "name" else COLUMNS.index(column)
    explorer_id = _create(
        client, notebook, exploration_type, scope, {**others, old: value}
    )

    ExplorerJob(explorer_id=explorer_id).run()

    row = _row(client, explorer_id)
    assert row.status == ExplorerStatus.FINISHED
    assert row.parameters == {**others, new: column}
    with_new_key = _run(
        client, notebook, exploration_type, scope, {**others, new: column}
    )
    assert _figure(client, explorer_id) == _figure(client, with_new_key)


@pytest.mark.parametrize("new_value", ["Species", None])
def test_the_new_key_wins_over_the_old_one(client, notebook, new_value):
    scope, others, _ = _net_case("ScatterPlotExplorer", "color_column")
    explorer_id = _create(
        client,
        notebook,
        "ScatterPlotExplorer",
        scope,
        {**others, "color_column": new_value, "color_group": "PetalWidthCm"},
    )

    ExplorerJob(explorer_id=explorer_id).run()

    row = _row(client, explorer_id)
    assert row.status == ExplorerStatus.FINISHED
    assert row.parameters == {**others, "color_column": new_value}
    with_new_key = _run(
        client,
        notebook,
        "ScatterPlotExplorer",
        scope,
        {**others, "color_column": new_value},
    )
    assert _figure(client, explorer_id) == _figure(client, with_new_key)


def test_an_empty_class_column_fails_with_its_own_message(client, notebook):
    explorer_id = _saved_overlap(client, notebook, "")

    with pytest.raises(JobError) as raised:
        ExplorerJob(explorer_id=explorer_id).run()

    # Not the message of an exploration created before its explorer asked for
    # the column: this one had a class column, left empty.
    assert str(raised.value) == (
        "Parameter 'target_column' of exploration ClassOverlapExplorer names no "
        "column, and the explorer requires one. Create the exploration again to "
        "choose it."
    )
    assert _status(client, explorer_id) == ExplorerStatus.ERROR
