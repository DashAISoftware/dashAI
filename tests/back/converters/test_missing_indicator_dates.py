import datetime

import pyarrow as pa
import pytest

from DashAI.back.converters.scikit_learn.missing_indicator import MissingIndicator
from DashAI.back.dataloaders.classes.dashai_dataset import (
    DashAIDataset,
    transform_dataset_with_schema,
)


@pytest.mark.parametrize(
    ("arrow_type", "value"),
    [
        (pa.timestamp("ns"), datetime.datetime(2024, 1, 1, 9, 30)),
        (
            pa.timestamp("us", "UTC"),
            datetime.datetime(2024, 1, 1, tzinfo=datetime.timezone.utc),
        ),
        (pa.duration("ms"), datetime.timedelta(hours=1)),
        (pa.date32(), datetime.date(2024, 1, 1)),
    ],
    ids=str,
)
def test_missing_moments_are_marked(arrow_type, value):
    dataset = transform_dataset_with_schema(
        DashAIDataset(
            pa.table({"value": pa.array([value, None], arrow_type)}), types={}
        ),
        {},
    )

    result = MissingIndicator().fit(dataset).transform(dataset)

    assert result.to_pandas()["missingindicator_value"].tolist() == [0, 1]
