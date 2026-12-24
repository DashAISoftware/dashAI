import json

import pandas as pd
import pytest

from DashAI.back.dataloaders.classes.dashai_dataset import (
    to_dashai_dataset,
    transform_dataset_with_schema,
)
from DashAI.back.exploration.explorers.histogram_plot import (
    HistogramPlotExplorer,
    HistogramPlotSchema,
)
from DashAI.back.exploration.explorers.scatter_plot import ScatterPlotExplorer
from DashAI.back.exploration.explorers.time_series_plot import TimeSeriesPlotExplorer

SCHEMA = {
    "a": {"type": "Float", "dtype": "float64"},
    "b": {"type": "Integer", "dtype": "int64"},
    "size": {"type": "Integer", "dtype": "int64"},
    "area": {"type": "Categorical", "dtype": "string"},
    "shop": {"type": "Categorical", "dtype": "string"},
    "month": {"type": "Integer", "dtype": "int64"},
    "day": {"type": "Date", "dtype": "%d-%m-%Y"},
}
ROWS = {
    "a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
    "b": [6, 5, 4, 3, 2, 1],
    "size": [1, 2, 3, 4, 5, 6],
    "area": ["south", "north", "south", None, "north", "south"],
    "shop": ["x", "x", "y", "y", "x", "x"],
    "month": [10, 9, 10, 9, 2, 2],
    "day": ["01-02-2026", "15-01-2026"] * 3,
}
HISTOGRAM = {
    "nbins": None,
    "histfunc": "count",
    "histnorm": "",
    "weight_column": None,
    "color_column": None,
    "pattern_column": None,
}


class _Explorer:
    def __init__(self, columns):
        self.id = 1
        self.name = ""
        self.columns = [{"columnName": column} for column in columns]


def _dataset(**columns):
    frame = pd.DataFrame(columns or ROWS)
    return transform_dataset_with_schema(
        to_dashai_dataset(frame), {name: SCHEMA[name] for name in frame.columns}
    )


def _draw(explorer_class, columns, dataset=None, **params):
    explorer = explorer_class(**params)
    info = _Explorer(columns)
    prepared = explorer.prepare_dataset(dataset or _dataset(), info.columns)
    return explorer.launch_exploration(prepared, info)


def _histogram(column, dataset=None, **params):
    return _draw(HistogramPlotExplorer, [column], dataset, **{**HISTOGRAM, **params})


def _scatter(dataset=None, **parameters):
    return _draw(ScatterPlotExplorer, ["a", "b"], dataset, **parameters)


def _panel_titles(figure):
    notes = [note for note in figure.layout.annotations if "=" in note.text]
    return [note.text for note in sorted(notes, key=lambda note: (-note.y, note.x))]


@pytest.mark.parametrize(
    ("explorer_class", "columns", "saved", "untouched"),
    [
        (
            HistogramPlotExplorer,
            ["area"],
            {**HISTOGRAM, "weight_column": "a", "color_column": "shop"},
            {"horizontal": False, "bar_order": "data"},
        ),
        (
            ScatterPlotExplorer,
            ["a", "b"],
            {"color_column": "area", "symbol_column": None, "size_column": "size"},
            {"panel_column": None, "animation_column": None},
        ),
        (
            TimeSeriesPlotExplorer,
            ["day", "a", "b"],
            {"markers": True},
            {"group_column": None},
        ),
    ],
)
def test_a_chart_saved_before_the_options_is_the_same(
    explorer_class, columns, saved, untouched
):
    before = _draw(explorer_class, columns, **saved)
    after = _draw(explorer_class, columns, **saved, **untouched)
    assert before.to_json() == after.to_json()
    layout = json.loads(after.to_json())["layout"]
    assert not {"updatemenus", "sliders", "meta", "annotations"} & set(layout)


@pytest.mark.parametrize(
    ("explorer_class", "names"),
    [
        (HistogramPlotExplorer, ["horizontal", "bar_order"]),
        (ScatterPlotExplorer, ["panel_column", "animation_column"]),
        (TimeSeriesPlotExplorer, ["group_column"]),
    ],
)
def test_the_options_have_texts_in_every_language(explorer_class, names):
    properties = explorer_class.get_schema()["properties"]
    for name in names:
        for language in ("en", "es", "pt", "de", "zh"):
            assert properties[name]["title"].get(language)
            assert properties[name]["description"].get(language)


def test_the_histogram_accepts_parameters_without_the_new_options():
    params = HistogramPlotSchema.model_validate(HISTOGRAM)
    assert params.horizontal is False
    assert params.bar_order == "data"


def test_horizontal_bars_swap_the_axes_and_keep_their_labels():
    figure = _histogram("area", horizontal=True, weight_column="a", histfunc="sum")
    assert figure.data[0].orientation == "h"
    assert figure.layout.yaxis.title.text == "area"
    assert figure.layout.xaxis.title.text == "sum of a"
    assert "sum of a=%{x}" in figure.data[0].hovertemplate
    assert "area=%{y}" in figure.data[0].hovertemplate


def test_horizontal_bars_without_a_weight_still_say_they_count():
    figure = _histogram("area", horizontal=True, histfunc="avg")
    assert figure.layout.xaxis.title.text == "count"
    assert "count=%{x}" in figure.data[0].hovertemplate


@pytest.mark.parametrize(
    ("horizontal", "bar_order", "expected"),
    [
        (False, "largest", "total descending"),
        (False, "smallest", "total ascending"),
        (True, "largest", "total ascending"),
        (True, "smallest", "total descending"),
    ],
)
def test_the_first_bar_is_on_the_left_or_on_top(horizontal, bar_order, expected):
    figure = _histogram("area", horizontal=horizontal, bar_order=bar_order)
    axis = figure.layout.yaxis if horizontal else figure.layout.xaxis
    assert axis.categoryorder == expected
    assert axis.type == "category"


def test_a_numeric_column_cannot_be_sorted_by_size():
    with pytest.raises(ValueError, match="'a' follow its values"):
        _histogram("a", bar_order="largest")


def test_every_value_has_a_panel_with_the_same_axes():
    figure = _scatter(panel_column="area")
    assert _panel_titles(figure) == ["area=south", "area=north", "area=(missing)"]
    assert [note.text for note in figure.layout.annotations][-2:] == ["a", "b"]
    assert [len(trace.x) for trace in figure.data] == [3, 2, 1]
    assert figure.layout.xaxis2.matches == "x"


def test_number_panels_go_from_lowest_to_highest():
    figure = _scatter(panel_column="month")
    assert _panel_titles(figure) == ["month=2", "month=9", "month=10"]


def test_too_many_panels_are_refused():
    rows = {
        "a": [1.0] * 13,
        "b": [1] * 13,
        "area": [f"p{i}" for i in range(13)],
    }
    with pytest.raises(ValueError, match="13 panels, and this chart can show at most"):
        _scatter(_dataset(**rows), panel_column="area")
    few = {name: values[:12] for name, values in rows.items()}
    figure = _scatter(_dataset(**few), panel_column="area")
    assert len(figure.data) == 12


def test_the_animation_starts_on_its_first_step_and_never_alone():
    figure = _scatter(animation_column="month")
    assert [frame.name for frame in figure.frames] == ["2", "9", "10"]
    assert list(figure.data[0].x) == [5.0, 6.0]
    assert list(figure.frames[2].data[0].x) == [1.0, 3.0]
    assert figure.layout.sliders[0].active == 0
    assert figure.data[0].customdata is None


def test_dates_are_animated_in_time_order():
    figure = _scatter(animation_column="day")
    assert [frame.name for frame in figure.frames] == ["15-01-2026", "01-02-2026"]


def test_every_step_keeps_the_axes_the_colors_and_the_legend():
    figure = _scatter(
        color_column="shop",
        size_column="size",
        animation_column="month",
    )
    low, high = figure.layout.xaxis.range
    assert low < 1
    assert high > 6
    assert all(len(frame.data) == len(figure.data) for frame in figure.frames)
    first = {trace.name: trace for trace in figure.data}
    assert list(first["x"].marker.size) == [5, 6]
    assert list(first["y"].x) == [None]
    assert first["y"].marker.color


def test_a_color_scale_moves_with_the_points():
    figure = _scatter(color_column="size", animation_column="month")
    assert list(figure.frames[0].data[0].marker.color) == [5, 6]
    assert figure.data[0].marker.coloraxis == "coloraxis"


def test_panels_and_animation_work_together():
    figure = _scatter(panel_column="shop", animation_column="month")
    assert len(figure.data) == 2
    assert len(figure.frames) == 3
    assert figure.layout.xaxis2.range == figure.layout.xaxis.range


def test_an_animation_needs_two_steps_and_not_too_many():
    one = {"a": [1.0, 2.0], "b": [1, 2], "month": [3, 3]}
    with pytest.raises(ValueError, match="nothing to animate"):
        _scatter(_dataset(**one), animation_column="month")
    many = {"a": [1.0] * 61, "b": [1] * 61, "month": list(range(61))}
    with pytest.raises(ValueError, match="61 steps of animation"):
        _scatter(_dataset(**many), animation_column="month")


def test_a_series_has_one_line_per_category():
    figure = _draw(TimeSeriesPlotExplorer, ["day", "a"], group_column="area")
    assert [trace.name for trace in figure.data] == ["south", "north", "(missing)"]
    south = figure.data[0]
    assert list(south.x) == sorted(south.x)
    assert figure.layout.legend.title.text == "area"


def test_several_series_have_a_line_per_category_each():
    figure = _draw(TimeSeriesPlotExplorer, ["day", "a", "b"], group_column="shop")
    assert {trace.name for trace in figure.data} == {"x, a", "x, b", "y, a", "y, b"}
    colors = {trace.name[0]: trace.line.color for trace in figure.data}
    assert colors["x"] != colors["y"]


def test_too_many_lines_are_refused():
    rows = {
        "day": ["01-01-2026"] * 11,
        "a": [1.0] * 11,
        "b": [1] * 11,
        "area": [f"p{i}" for i in range(11)],
    }
    dataset = _dataset(**rows)
    assert (
        len(
            _draw(
                TimeSeriesPlotExplorer, ["day", "a"], dataset, group_column="area"
            ).data
        )
        == 11
    )
    with pytest.raises(ValueError, match="22 lines, and this chart can show at most"):
        _draw(TimeSeriesPlotExplorer, ["day", "a", "b"], dataset, group_column="area")
