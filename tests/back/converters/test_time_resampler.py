import pandas as pd
import pytest

from DashAI.back.converters.simple_converters.time_resampler import (
    TimeResamplerConverter,
)
from DashAI.back.dataloaders.classes.dashai_dataset import (
    to_dashai_dataset,
    transform_dataset_with_schema,
)
from DashAI.back.tasks.time_grid import validate_grid
from DashAI.back.types.value_types import Date

MINUTES_FORMAT = "%Y-%m-%d %H:%M:%S"


def _dataset(dates, values, date_format=MINUTES_FORMAT, value_type="Float"):
    dtype = "float64" if value_type == "Float" else "int64"
    return transform_dataset_with_schema(
        to_dashai_dataset(pd.DataFrame({"date": dates, "value": values})),
        {
            "date": {"type": "Date", "dtype": date_format},
            "value": {"type": value_type, "dtype": dtype},
        },
    )


def _apply(converter, dataset):
    return converter.fit(dataset).transform(dataset).to_pandas()


def test_five_minute_grid_merges_a_repeated_reading():
    dataset = _dataset(
        [
            "2026-01-01 00:00:00",
            "2026-01-01 00:05:00",
            "2026-01-01 00:05:00",
            "2026-01-01 00:10:00",
        ],
        [1.0, 2.0, 4.0, 5.0],
    )

    result = _apply(TimeResamplerConverter(frequency="minute", every=5), dataset)

    assert result["date"].tolist() == [
        "2026-01-01 00:00:00",
        "2026-01-01 00:05:00",
        "2026-01-01 00:10:00",
    ]
    assert result["value"].tolist() == [1.0, 3.0, 5.0]


def test_five_minute_grid_fills_a_missing_reading_and_passes_the_forecast_check():
    dataset = _dataset(
        ["2026-01-01 00:00:00", "2026-01-01 00:05:00", "2026-01-01 00:15:00"],
        [1.0, 2.0, 4.0],
    )

    result = _apply(
        TimeResamplerConverter(frequency="minute", every=5, fill="interpolate"),
        dataset,
    )

    assert result["value"].tolist() == [1.0, 2.0, 3.0, 4.0]
    grid = validate_grid(pd.to_datetime(result["date"]), result["value"])
    assert grid.freq == "5min"
    assert grid.n_steps == 4


def test_readings_off_the_grid_fall_into_the_period_they_belong_to():
    dataset = _dataset(
        ["2026-01-01 00:01:00", "2026-01-01 00:04:00", "2026-01-01 00:07:00"],
        [1.0, 3.0, 10.0],
    )

    result = _apply(TimeResamplerConverter(frequency="minute", every=5), dataset)

    assert result["date"].tolist() == ["2026-01-01 00:00:00", "2026-01-01 00:05:00"]
    assert result["value"].tolist() == [2.0, 10.0]


def test_a_date_only_column_on_an_hourly_grid_gains_the_time_of_day():
    dataset = _dataset(["2026-01-01", "2026-01-02"], [1.0, 2.0], "%Y-%m-%d")
    converter = TimeResamplerConverter(frequency="hour", fill="forward")

    result = _apply(converter, dataset)

    assert len(result) == 25
    assert not result["date"].duplicated().any()
    assert result["date"].iloc[1] == "2026-01-01 01:00:00"
    output_type = converter.get_output_type("date")
    assert isinstance(output_type, Date)
    assert output_type.format == MINUTES_FORMAT


def test_a_date_only_column_on_a_daily_grid_keeps_its_format():
    dataset = _dataset(
        ["2026-01-01", "2026-01-01", "2026-01-03"], [1.0, 3.0, 4.0], "%Y-%m-%d"
    )
    converter = TimeResamplerConverter(frequency="day")

    result = _apply(converter, dataset)

    assert result["date"].tolist() == ["2026-01-01", "2026-01-02", "2026-01-03"]
    assert converter.get_output_type("date").format == "%Y-%m-%d"


def test_every_spans_several_units_of_a_calendar_frequency():
    dataset = _dataset(
        ["2026-01-01", "2026-02-01", "2026-03-01", "2026-04-01"],
        [1, 2, 3, 4],
        "%Y-%m-%d",
        value_type="Integer",
    )

    result = _apply(
        TimeResamplerConverter(frequency="month", every=2, aggregation="sum"),
        dataset,
    )

    assert result["date"].tolist() == ["2026-01-01", "2026-03-01"]
    assert result["value"].tolist() == [3, 7]


def test_every_defaults_to_one_unit():
    assert TimeResamplerConverter()._rule() == "D"
    assert TimeResamplerConverter(frequency="minute", every=15)._rule() == "15min"


@pytest.mark.parametrize("every", [0, -5, 2.5, True])
def test_every_must_be_a_positive_integer(every):
    with pytest.raises(ValueError, match="'every'"):
        TimeResamplerConverter(every=every)
