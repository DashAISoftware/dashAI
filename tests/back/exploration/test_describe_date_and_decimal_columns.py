import datetime
from decimal import Decimal

import pyarrow as pa
import pytest

from DashAI.back.dataloaders.classes.dashai_dataset import (
    DashAIDataset,
    transform_dataset_with_schema,
)
from DashAI.back.dependencies.database.models import Explorer, Notebook
from DashAI.back.exploration.explorers.describe_explorer import DescribeExplorer


def _describe(tmp_path, column):
    """Run the explorer, save it and return the summary of one column."""
    dataset = transform_dataset_with_schema(
        DashAIDataset(pa.table({"value": column}), types={}), {}
    )
    explorer = DescribeExplorer(percentiles="50", include="all", exclude=None)
    record = Explorer(id=1, name="", columns=[{"columnName": "value"}])
    result = explorer.launch_exploration(dataset, record)
    path = explorer.save_notebook(Notebook(id=1), record, tmp_path, result)
    table = explorer.get_results(path, {})[0].payload
    return dict(zip(table.columns, table.rows[0], strict=True))


@pytest.mark.parametrize(
    ("column", "smallest", "largest"),
    [
        (
            pa.array(
                [datetime.datetime(2024, 1, 1), None, datetime.datetime(2024, 1, 3)],
                pa.timestamp("ns"),
            ),
            "2024-01-01",
            "2024-01-03",
        ),
        (
            pa.array(
                [
                    datetime.datetime(2024, 1, 1, 9, 30),
                    None,
                    datetime.datetime(2024, 1, 3),
                ],
                pa.timestamp("us"),
            ),
            "2024-01-01 09:30:00",
            "2024-01-03 00:00:00",
        ),
        (
            pa.array(
                [datetime.timedelta(hours=1), None, datetime.timedelta(hours=30)],
                pa.duration("ms"),
            ),
            "01:00:00",
            "30:00:00",
        ),
        (
            pa.array([Decimal("1.50"), None, Decimal("2.50")], pa.decimal128(12, 2)),
            1.5,
            2.5,
        ),
    ],
    ids=["plain dates", "timestamp", "duration", "decimal"],
)
def test_the_range_of_a_column_is_readable(tmp_path, column, smallest, largest):
    summary = _describe(tmp_path, column)

    assert summary["min"] == smallest
    assert summary["max"] == largest
    assert summary["count"] == 2
