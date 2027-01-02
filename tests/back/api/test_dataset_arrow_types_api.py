"""Datasets with date, time, duration, exact decimal or binary columns open."""

import csv
import datetime
import io
import json
from decimal import Decimal

import pandas as pd
import pyarrow as pa
import pytest

from DashAI.back.core.enums.status import DatasetStatus
from DashAI.back.dataloaders.classes.dashai_dataset import (
    DashAIDataset,
    save_dataset,
    transform_dataset_with_schema,
)
from DashAI.back.dependencies.database.models import Dataset

NAIVE = [
    datetime.datetime(2024, 3, 10, 2, 30, 15),
    None,
    datetime.datetime(2023, 12, 31, 23, 59, 59),
]
AWARE = [v and v.replace(tzinfo=datetime.timezone.utc) for v in NAIVE]
NAIVE_TEXT = ["2024-03-10 02:30:15", None, "2023-12-31 23:59:59"]
CHILE_TEXT = ["2024-03-09 23:30:15-03:00", None, "2023-12-31 20:59:59-03:00"]
LENGTHS = [
    datetime.timedelta(days=1, hours=2),
    None,
    datetime.timedelta(seconds=-5),
]
LENGTHS_TEXT = ["26:00:00", None, "-00:00:05"]
CLOCK = [datetime.time(9, 30, 5), None, datetime.time(0, 0, 1)]
CLOCK_TEXT = ["09:30:05", None, "00:00:01"]
DAYS = [datetime.date(2024, 3, 10), None, datetime.date(2023, 12, 31)]
DAYS_TEXT = ["2024-03-10", None, "2023-12-31"]
BIG = [Decimal("12345678901234567890.1234567890"), None, Decimal("-3.5")]
BIG_TEXT = ["12345678901234567890.1234567890", None, "-3.5000000000"]

UNITS = ("s", "ms", "us", "ns")
CASES = [
    (pa.date32(), DAYS, "Date", DAYS_TEXT),
    (pa.date64(), DAYS, "Date", DAYS_TEXT),
    *[(pa.time32(u), CLOCK, "Time", CLOCK_TEXT) for u in ("s", "ms")],
    *[(pa.time64(u), CLOCK, "Time", CLOCK_TEXT) for u in ("us", "ns")],
    *[(pa.timestamp(u), NAIVE, "Timestamp", NAIVE_TEXT) for u in UNITS],
    *[
        (pa.timestamp(u, "America/Santiago"), AWARE, "Timestamp", CHILE_TEXT)
        for u in UNITS
    ],
    *[(pa.duration(u), LENGTHS, "Duration", LENGTHS_TEXT) for u in UNITS],
    (pa.decimal128(30, 10), BIG, "Decimal", BIG_TEXT),
    (pa.decimal256(60, 10), BIG, "Decimal", BIG_TEXT),
]
SAVED_BEFORE = {
    "Timestamp": {"format": "YYYY-MM-DD HH:mm:ss"},
    "Time": {"format": "HH:mm:ss"},
    "Date": {"format": "YYYY-MM-DD"},
}


def _register(client, tmp_path, name):
    with client.app.container["session_factory"]() as db:
        dataset = Dataset(
            name=name, file_path=str(tmp_path), status=DatasetStatus.FINISHED
        )
        db.add(dataset)
        db.commit()
        return dataset.id


def _table(arrow_type, values):
    return pa.table({"row": pa.array([1, 2, 3]), "value": pa.array(values, arrow_type)})


@pytest.fixture(name="save")
def save_fixture(client, tmp_path):
    """Save a table the way an upload does and return the dataset id."""

    def save(arrow_type, values):
        dataset = transform_dataset_with_schema(
            DashAIDataset(_table(arrow_type, values), types={}), {}
        )
        dataset.compute_metadata()
        save_dataset(dataset, tmp_path / "dataset")
        return _register(client, tmp_path, str(tmp_path))

    return save


@pytest.fixture(name="saved_before")
def saved_before_fixture(client, tmp_path):
    """Write a table with the metadata datasets had before they could open."""

    def save(arrow_type, values, type_name):
        info = {"type": type_name, "dtype": str(arrow_type)}
        types = {
            "row": {"type": "Integer", "dtype": "int64"},
            "value": {**info, **SAVED_BEFORE.get(type_name, {})},
        }
        table = _table(arrow_type, values).replace_schema_metadata(
            {"dashai_types": json.dumps(types)}
        )
        folder = tmp_path / "dataset"
        folder.mkdir()
        with pa.ipc.new_file(folder / "data.arrow", table.schema) as writer:
            writer.write_table(table)
        (folder / "splits.json").write_text(
            json.dumps({"total_rows": 3, "column_names": ["row", "value"]})
        )
        return _register(client, tmp_path, str(tmp_path))

    return save


def _rows(client, dataset_id, **params):
    query = {"source": "dataset", "id": dataset_id}
    query.update({key: json.dumps(value) for key, value in params.items()})
    response = client.get("/api/v1/dataset/filter/", params=query)
    assert response.status_code == 200, response.text
    return response.json()["rows"]


def _filter(client, dataset_id, operator, value=None):
    item = {"field": "value", "operator": operator, "value": value}
    rows = _rows(client, dataset_id, filterModel={"items": [item]})
    return [row["row"] for row in rows]


def _assert_opens(client, dataset_id, type_name, expected):
    types = client.get(f"/api/v1/dataset/{dataset_id}/types")
    assert types.status_code == 200, types.text
    assert types.json()["value"]["type"] == type_name
    assert types.json()["row"]["type"] == "Integer"

    page = client.get(
        "/api/v1/dataset/file/", params={"source": "dataset", "id": dataset_id}
    )
    assert page.status_code == 200, page.text
    assert [row["value"] for row in page.json()["rows"]] == expected
    assert [row["value"] for row in _rows(client, dataset_id)] == expected

    sample = client.get(f"/api/v1/dataset/{dataset_id}/sample")
    assert sample.status_code == 200, sample.text
    assert sample.json()["value"] == expected


@pytest.mark.parametrize(
    ("arrow_type", "values", "type_name", "expected"),
    CASES,
    ids=[str(case[0]) for case in CASES],
)
class TestEveryType:
    def test_opens_with_the_stored_values(
        self, client, save, arrow_type, values, type_name, expected
    ):
        _assert_opens(client, save(arrow_type, values), type_name, expected)

    def test_a_dataset_saved_before_opens(
        self, client, saved_before, arrow_type, values, type_name, expected
    ):
        dataset_id = saved_before(arrow_type, values, type_name)
        _assert_opens(client, dataset_id, type_name, expected)

    def test_filters_sorts_and_exports(
        self, client, save, arrow_type, values, type_name, expected
    ):
        dataset_id = save(arrow_type, values)

        assert _filter(client, dataset_id, "equals", expected[0]) == [1]
        assert _filter(client, dataset_id, "contains", expected[2]) == [3]
        assert _filter(client, dataset_id, "isAnyOf", [expected[2]]) == [3]
        assert _filter(client, dataset_id, "greaterThan", expected[2]) == [1]
        assert _filter(client, dataset_id, "isEmpty") == [2]
        assert _filter(client, dataset_id, "equals", "nothing like it") == []

        ordered = _rows(client, dataset_id, sortModel=[{"id": "value", "desc": False}])
        assert [row["row"] for row in ordered] == [3, 1, 2]

        exported = client.get(f"/api/v1/dataset/{dataset_id}/export/csv")
        assert exported.status_code == 200, exported.text
        lines = list(csv.DictReader(io.StringIO(exported.text)))
        assert [line["value"] or None for line in lines] == expected


def test_a_column_without_any_value_opens(client, save):
    dataset_id = save(pa.timestamp("us"), [None, None, None])

    _assert_opens(client, dataset_id, "Timestamp", [None, None, None])


def test_plain_dates_get_no_time(client, save):
    midnight = datetime.datetime(2024, 1, 5)
    dataset_id = save(pa.timestamp("ns"), [midnight, None, midnight])

    _assert_opens(client, dataset_id, "Timestamp", ["2024-01-05", None, "2024-01-05"])


def test_every_page_is_written_with_the_same_precision(client, save):
    midnight = datetime.datetime(2024, 1, 5)
    dataset_id = save(pa.timestamp("ns"), [midnight, None, NAIVE[0]])

    page = client.get(
        "/api/v1/dataset/file/",
        params={"source": "dataset", "id": dataset_id, "page": 0, "page_size": 1},
    )

    assert page.json()["rows"][0]["value"] == "2024-01-05 00:00:00"


@pytest.mark.parametrize("arrow_type", [pa.decimal128(12, 2), pa.float64()], ids=str)
def test_the_overview_of_a_few_numbers_opens(client, save, arrow_type):
    dataset_id = save(arrow_type, [1, None, 4])

    response = client.get(f"/api/v1/dataset/{dataset_id}/info")

    assert response.status_code == 200, response.text
    statistics = response.json()["numeric_stats"]["value"]
    assert statistics["mean"] == 2.5
    assert statistics["kurtosis"] is None


@pytest.mark.parametrize("arrow_type", [pa.binary(), pa.large_binary()], ids=str)
def test_binary_is_shown_and_exported_as_hexadecimal(client, save, arrow_type):
    dataset_id = save(arrow_type, [b"abc", None, b"\xff\x00"])

    _assert_opens(client, dataset_id, "Binary", ["0x616263", None, "0xff00"])
    assert _filter(client, dataset_id, "equals", "0xff00") == [3]
    exported = client.get(f"/api/v1/dataset/{dataset_id}/export/csv")
    assert "0x616263" in exported.text


@pytest.mark.parametrize(
    ("type_name", "layout", "values"),
    [
        ("Timestamp", "%Y-%m-%d %H:%M:%S", ["2024-03-10 02:30:15", None]),
        ("Time", "%H:%M:%S", ["02:30:15", None]),
        ("Date", "%Y-%m-%d", ["2024-03-10", None]),
    ],
)
def test_a_moment_stored_as_text_keeps_its_type(
    client, tmp_path, type_name, layout, values
):
    types = {"value": {"type": type_name, "dtype": "string", "format": layout}}
    table = pa.table({"value": pa.array(values, pa.string())})
    dataset = DashAIDataset(
        table.replace_schema_metadata({"dashai_types": json.dumps(types)})
    )
    dataset.compute_metadata()
    save_dataset(dataset, tmp_path / "dataset")
    dataset_id = _register(client, tmp_path, str(tmp_path))

    response = client.get(f"/api/v1/dataset/{dataset_id}/types")

    assert response.json()["value"]["type"] == type_name
    assert [row["value"] for row in _rows(client, dataset_id)] == values


def test_an_excel_file_with_a_date_and_time_column_previews(client):
    content = io.BytesIO()
    frame = pd.DataFrame(
        {"sold_at": pd.to_datetime(["2024-03-10 02:30:15", None]), "units": [1, 2]}
    )
    frame.to_excel(content, index=False)

    response = client.post(
        "/api/v1/dataset/preview_with_types",
        files={"file": ("sales.xlsx", content.getvalue())},
        data={"params": json.dumps({"dataloader_name": "ExcelDataLoader"})},
    )

    assert response.status_code == 200, response.text
    assert [row["sold_at"] for row in response.json()["sample"]] == [
        "2024-03-10 02:30:15",
        None,
    ]


def test_a_model_session_names_the_type_it_does_not_accept(client, save):
    dataset_id = save(pa.timestamp("ns"), NAIVE)

    response = client.post(
        "/api/v1/model-session/validation",
        json={
            "task_name": "RegressionTask",
            "dataset_id": dataset_id,
            "column_roles": {
                "features": [{"kind": "raw", "name": "value"}],
                "target": [{"kind": "raw", "name": "row"}],
            },
        },
    )

    assert "Timestamp is not an allowed type for input columns." in response.text


def test_a_column_with_nan_and_infinity_opens(client, save):
    dataset_id = save(pa.float64(), [float("nan"), float("inf"), float("-inf")])

    _assert_opens(client, dataset_id, "Float", [None, "inf", "-inf"])
