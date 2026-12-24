from types import SimpleNamespace

import pandas as pd
import plotly.express as px
import pyarrow as pa
import pytest

from DashAI.back.core.schema_fields import column_problems
from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset
from DashAI.back.exploration.explorers.histogram_plot import (
    HistogramPlotExplorer,
    HistogramPlotSchema,
)
from DashAI.back.types.value_types import Float, Integer, Text

INFO = SimpleNamespace(columns=[{"columnName": "value"}], name=None, id=1)
NORMALIZATIONS = ["", "percent", "probability", "density", "probability density"]


def _dataset():
    table = pa.table({"value": pa.array([1.0, 2.0, 2.0, 3.0, 5.0])})
    return DashAIDataset(table, types={"value": Float(arrow_type=pa.float64())})


def _figure(histfunc, histnorm):
    explorer = HistogramPlotExplorer(histfunc=histfunc, histnorm=histnorm)
    return explorer.launch_exploration(_dataset(), INFO)


def _y_title(histfunc, histnorm):
    return _figure(histfunc, histnorm).layout.yaxis.title.text


def _hovertemplates(histfunc, histnorm):
    return [trace.hovertemplate for trace in _figure(histfunc, histnorm).data]


@pytest.mark.parametrize("histnorm", NORMALIZATIONS)
@pytest.mark.parametrize("histfunc", ["sum", "avg"])
def test_histogram_without_weight_column_has_no_none_label(histfunc, histnorm):
    title = _y_title(histfunc, histnorm)
    assert "weighted by" not in title
    assert "None" not in title
    assert title == _y_title("count", histnorm)


@pytest.mark.parametrize("histnorm", NORMALIZATIONS)
@pytest.mark.parametrize("histfunc", ["sum", "avg"])
def test_histogram_without_weight_column_has_no_none_hover(histfunc, histnorm):
    hovertemplates = _hovertemplates(histfunc, histnorm)
    for hovertemplate in hovertemplates:
        assert "weighted by" not in hovertemplate
        assert "None" not in hovertemplate
    assert hovertemplates == _hovertemplates("count", histnorm)


@pytest.mark.parametrize("histnorm", NORMALIZATIONS[1:])
def test_count_histogram_label_is_unchanged(histnorm):
    assert _y_title("count", histnorm) == histnorm
    assert _hovertemplates("count", histnorm) == [
        f"value=%{{x}}<br>{histnorm}=%{{y}}<extra></extra>"
    ]


@pytest.mark.parametrize("histfunc", ["count", "sum", "avg", "min", "max"])
def test_count_normalization_labels_read_count(histfunc):
    assert _y_title(histfunc, "") == "count"
    assert _hovertemplates(histfunc, "") == ["value=%{x}<br>count=%{y}<extra></extra>"]


WEIGHTED_INFO_COLUMNS = [{"columnName": "value"}]
BASE_PARAMS = {
    "nbins": None,
    "histfunc": "count",
    "histnorm": "",
    "weight_column": None,
    "color_column": None,
    "pattern_column": None,
}
BIN_EDGES = [0, 2, 4, 6]


def _mixed_dataset():
    table = pa.table(
        {
            "value": pa.array([0.5, 1.0, 1.5, 2.5, 3.0, 4.5, 5.0, 5.5]),
            "price": pa.array([10.0, 20.0, 30.0, 5.0, 15.0, 1.0, 2.0, 3.0]),
            "units": pa.array([1, 2, 3, 4, 5, 6, 7, 8]),
            "name": pa.array(list("abcdefgh")),
        }
    )
    return DashAIDataset(
        table,
        types={
            "value": Float(arrow_type=pa.float64()),
            "price": Float(arrow_type=pa.float64()),
            "units": Integer(arrow_type=pa.int64()),
            "name": Text(arrow_type=pa.string()),
        },
    )


def _run(params):
    explorer = HistogramPlotExplorer(**params)
    info = SimpleNamespace(
        columns=[dict(column) for column in WEIGHTED_INFO_COLUMNS], name=None, id=1
    )
    prepared = explorer.prepare_dataset(_mixed_dataset(), info.columns)
    return explorer.launch_exploration(prepared, info)


def _weighted(histfunc, histnorm="", weight="price"):
    return _run(
        {
            **BASE_PARAMS,
            "histfunc": histfunc,
            "histnorm": histnorm,
            "weight_column": weight,
        }
    )


def _bars(figure, aggregate):
    trace = figure.data[0]
    frame = pd.DataFrame({"x": list(trace.x), "y": list(trace.y)})
    bins = pd.cut(frame["x"], BIN_EDGES, right=False)
    return frame.groupby(bins, observed=False)["y"].agg(aggregate).tolist()


def test_weighted_sum_bars_are_the_per_bin_sum_of_the_weight_column():
    figure = _weighted("sum")
    assert figure.data[0].histfunc == "sum"
    assert _bars(figure, "sum") == [60.0, 20.0, 6.0]
    assert figure.layout.yaxis.title.text == "sum of price"


def test_weighted_avg_bars_are_the_per_bin_average_of_the_weight_column():
    figure = _weighted("avg")
    assert figure.data[0].histfunc == "avg"
    assert _bars(figure, "mean") == [20.0, 10.0, 2.0]
    assert figure.layout.yaxis.title.text == "average of price"


def test_an_integer_weight_column_is_aggregated_too():
    figure = _weighted("sum", weight="units")
    assert _bars(figure, "sum") == [6, 9, 21]
    assert figure.layout.yaxis.title.text == "sum of units"


WEIGHTED_LABELS = [
    ("count", "", "count of price"),
    ("count", "percent", "percent of count of price"),
    ("count", "probability", "fraction of count of price"),
    ("count", "density", "density of count of price"),
    ("count", "probability density", "probability density of count of price"),
    ("sum", "", "sum of price"),
    ("sum", "percent", "percent of sum of price"),
    ("sum", "probability", "fraction of sum of price"),
    ("sum", "density", "density of sum of price"),
    ("sum", "probability density", "probability density of sum of price"),
    ("avg", "", "average of price"),
    ("avg", "percent", "percent of average of price"),
    ("avg", "probability", "fraction of average of price"),
    ("avg", "density", "density of average of price"),
    ("avg", "probability density", "probability density of average of price"),
    ("min", "", "minimum of price"),
    ("min", "percent", "percent of minimum of price"),
    ("min", "probability", "fraction of minimum of price"),
    ("min", "density", "density of minimum of price"),
    ("min", "probability density", "probability density of minimum of price"),
    ("max", "", "maximum of price"),
    ("max", "percent", "percent of maximum of price"),
    ("max", "probability", "fraction of maximum of price"),
    ("max", "density", "density of maximum of price"),
    ("max", "probability density", "probability density of maximum of price"),
]


@pytest.mark.parametrize(("histfunc", "histnorm", "label"), WEIGHTED_LABELS)
def test_weighted_axis_and_hover_read_naturally(histfunc, histnorm, label):
    figure = _weighted(histfunc, histnorm)
    assert figure.layout.yaxis.title.text == label
    assert f"<br>{label}=%{{y}}" in figure.data[0].hovertemplate
    for text in (label, figure.data[0].hovertemplate):
        assert "None" not in text
        assert "weighted by" not in text
        assert not any(mark in text for mark in ("-", "·", "–", "—"))


def test_weighted_labels_reach_every_grouped_trace():
    figure = _run(
        {
            **BASE_PARAMS,
            "histfunc": "sum",
            "weight_column": "price",
            "color_column": "name",
        }
    )
    assert len(figure.data) == 8
    for trace in figure.data:
        assert "<br>sum of price=%{y}" in trace.hovertemplate


@pytest.mark.parametrize("histnorm", NORMALIZATIONS)
def test_unweighted_count_histogram_is_unchanged(histnorm):
    figure = _run({**BASE_PARAMS, "histnorm": histnorm})
    frame = _mixed_dataset().select_columns(["value"]).to_pandas()
    expected = px.histogram(
        frame,
        x="value",
        nbins=None,
        histnorm=histnorm or None,
        histfunc="count",
        color=None,
        pattern_shape=None,
        title="Histogram of value",
    )
    assert figure.data[0].y is None
    assert figure.to_json() == expected.to_json()


def test_an_explorer_saved_without_a_weight_column_runs_the_same_chart(tmp_path):
    saved_params = dict(BASE_PARAMS)
    saved_params.pop("weight_column")
    saved_params["histfunc"] = "sum"

    old = HistogramPlotExplorer(**saved_params)
    info = SimpleNamespace(columns=[{"columnName": "value"}], name=None, id=7)
    prepared = old.prepare_dataset(_mixed_dataset(), info.columns)
    figure = old.launch_exploration(prepared, info)
    path = old.save_notebook(None, info, tmp_path, figure)
    [artifact] = old.get_results(path, {})

    current = _run({**BASE_PARAMS, "histfunc": "sum"})
    assert prepared.column_names == ["value"]
    assert figure.data[0].y is None
    assert figure.to_json() == current.to_json()
    assert artifact.payload == figure.to_json()


def _weight_problems(weight):
    columns_spec = {
        name: {"type": type(column_type).__name__}
        for name, column_type in _mixed_dataset().types.items()
    }
    return column_problems(
        HistogramPlotSchema,
        {**BASE_PARAMS, "histfunc": "sum", "weight_column": weight},
        columns_spec,
        scope_names=["value"],
    )


def test_a_numeric_weight_column_is_accepted():
    for weight in (None, "price", "units", "value"):
        assert _weight_problems(weight) == []


def test_a_non_numeric_weight_column_is_rejected():
    assert _weight_problems("name") == [
        "The column 'name' of parameter 'weight_column' is Text, and the "
        "parameter takes a column of type Float, Integer"
    ]


def test_a_weight_column_outside_the_dataset_is_rejected():
    assert _weight_problems("missing") == [
        "The column 'missing' of parameter 'weight_column' is not a column of "
        "the dataset"
    ]


def test_the_weight_column_field_is_optional_and_translated():
    field = HistogramPlotExplorer.get_schema()["properties"]["weight_column"]
    assert field["placeholder"] is None
    for language, title in {
        "en": "Weight column",
        "es": "Columna de peso",
        "pt": "Coluna de peso",
        "de": "Gewichtungsspalte",
        "zh": "权重列",
    }.items():
        assert field["title"].get(language) == title
        assert field["description"].get(language)
    for weight in (None, "price"):
        params = {**BASE_PARAMS, "weight_column": weight}
        assert HistogramPlotSchema.model_validate(params).weight_column == weight
    params = {**BASE_PARAMS, "weight_column": ""}
    assert HistogramPlotSchema.model_validate(params).weight_column is None
