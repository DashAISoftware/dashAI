"""Every dtype name Arrow writes is read back as the same type."""

import datetime
import json

import pyarrow as pa
import pyarrow.compute as pc
import pytest

from DashAI.back.types.text_form import text_values
from DashAI.back.types.utils import (
    arrow_to_dashai_types,
    get_types_from_arrow_metadata,
    to_arrow_types,
)

UNITS = ("s", "ms", "us", "ns")
ARROW_TYPES = [
    pa.date32(),
    pa.date64(),
    pa.time32("s"),
    pa.time32("ms"),
    pa.time64("us"),
    pa.time64("ns"),
    *[pa.timestamp(unit) for unit in UNITS],
    *[pa.timestamp(unit, "UTC") for unit in UNITS],
    pa.timestamp("us", "+05:30"),
    pa.timestamp("ns", "America/Santiago"),
    *[pa.duration(unit) for unit in UNITS],
    pa.decimal128(12, 2),
    pa.decimal128(38, 0),
    pa.decimal256(60, 10),
    pa.binary(),
    pa.large_binary(),
]


@pytest.mark.parametrize("arrow_type", ARROW_TYPES, ids=str)
def test_the_name_arrow_writes_is_read_back(arrow_type):
    assert to_arrow_types(str(arrow_type)) == arrow_type


@pytest.mark.parametrize("arrow_type", ARROW_TYPES, ids=str)
def test_every_type_maps_to_a_column_type_with_its_dtype(arrow_type):
    column_type = arrow_to_dashai_types(arrow_type)

    assert to_arrow_types(column_type.to_string()["dtype"]) == arrow_type
    assert str(column_type) == column_type.display_name()


@pytest.mark.parametrize(
    "name", ["timestamp[xx]", "decimal128(99, 2)", "nothing", "", None]
)
def test_a_name_that_is_no_type_gives_none(name):
    assert to_arrow_types(name) is None


@pytest.mark.parametrize("name", ["Date", "Time", "Timestamp"])
def test_a_moment_stored_as_text_keeps_its_format(name):
    info = {"value": {"type": name, "dtype": "string", "format": "%d %H"}}
    schema = pa.schema(
        [("value", pa.string())], metadata={"dashai_types": json.dumps(info)}
    )

    restored = get_types_from_arrow_metadata(schema)["value"]

    assert type(restored).__name__ == name
    assert restored.format == "%d %H"


def test_a_fraction_of_a_second_is_kept_to_the_last_digit():
    column = pa.array([1, 1_000_000_000], pa.timestamp("ns"))

    assert text_values(column).to_pylist() == [
        "1970-01-01 00:00:00.000000001",
        "1970-01-01 00:00:01.000000000",
    ]


def test_times_around_a_clock_change_keep_their_own_offset():
    moments = [
        datetime.datetime(2024, 4, 7, 2, 30, tzinfo=datetime.timezone.utc),
        datetime.datetime(2024, 4, 7, 5, 30, tzinfo=datetime.timezone.utc),
    ]
    column = pa.array(moments, pa.timestamp("s", "America/Santiago"))

    assert text_values(column).to_pylist() == [
        "2024-04-06 23:30:00-03:00",
        "2024-04-07 01:30:00-04:00",
    ]


def test_a_very_small_decimal_is_written_without_an_exponent():
    column = pc.cast(pa.array(["0.00000000010"]), pa.decimal128(20, 11))

    assert text_values(column).to_pylist() == ["0.00000000010"]
