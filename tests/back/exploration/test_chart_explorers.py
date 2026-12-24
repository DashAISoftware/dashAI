import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
import pytest
from PIL import Image

import DashAI.back
from DashAI.back.core.artifacts import PlotlyArtifact
from DashAI.back.dataloaders.classes.dashai_dataset import (
    to_dashai_dataset,
    transform_dataset_with_schema,
)
from DashAI.back.exploration.explorers.contour_plot import ContourPlotExplorer
from DashAI.back.exploration.explorers.funnel_chart import FunnelChartExplorer
from DashAI.back.exploration.explorers.pie_chart import PieChartExplorer
from DashAI.back.exploration.explorers.radar_chart import RadarChartExplorer
from DashAI.back.exploration.explorers.sankey_diagram import SankeyDiagramExplorer
from DashAI.back.exploration.explorers.scatter_3d_plot import Scatter3DPlotExplorer
from DashAI.back.exploration.explorers.sunburst import SunburstExplorer
from DashAI.back.exploration.explorers.surface_plot import SurfacePlotExplorer
from DashAI.back.exploration.explorers.ternary_plot import TernaryPlotExplorer
from DashAI.back.exploration.explorers.treemap import TreemapExplorer
from DashAI.back.exploration.explorers.violin_plot import ViolinPlotExplorer
from DashAI.back.exploration.plotly_chart import in_lines
from DashAI.back.initial_components import get_initial_components

IMAGES = Path(DashAI.back.__file__).parent / "static" / "images"
SCHEMA = {
    "a": {"type": "Float", "dtype": "float64"},
    "b": {"type": "Integer", "dtype": "int64"},
    "c": {"type": "Float", "dtype": "float64"},
    "signed": {"type": "Float", "dtype": "float64"},
    "zero": {"type": "Integer", "dtype": "int64"},
    "area": {"type": "Categorical", "dtype": "string"},
    "shop": {"type": "Categorical", "dtype": "string"},
    "code": {"type": "Categorical", "dtype": "int64"},
}
COLUMNS_OF = {
    ViolinPlotExplorer: ["a"],
    PieChartExplorer: ["area"],
    FunnelChartExplorer: ["area"],
    Scatter3DPlotExplorer: ["a", "b", "c"],
    SurfacePlotExplorer: ["a", "b", "c"],
    ContourPlotExplorer: ["a", "b"],
    TernaryPlotExplorer: ["a", "b", "c"],
    TreemapExplorer: ["area", "shop"],
    SunburstExplorer: ["area", "shop"],
    SankeyDiagramExplorer: ["area", "shop"],
    RadarChartExplorer: ["a", "b", "c"],
}
EXPLORERS = list(COLUMNS_OF)
NUMERIC = [
    ViolinPlotExplorer,
    Scatter3DPlotExplorer,
    SurfacePlotExplorer,
    ContourPlotExplorer,
    TernaryPlotExplorer,
    RadarChartExplorer,
]
SIZED = [
    PieChartExplorer,
    FunnelChartExplorer,
    TreemapExplorer,
    SunburstExplorer,
    SankeyDiagramExplorer,
]


class _Explorer:
    def __init__(self, columns, name=""):
        self.id = 7
        self.name = name
        self.columns = [{"columnName": column} for column in columns]


def _dataset(**columns):
    columns = columns or {
        "a": [1.0, 2.0, 3.0, 4.0, None],
        "b": [1, 2, 2, 5, 3],
        "c": [2.0, 4.0, 6.0, 8.0, 1.0],
        "signed": [-1.0, 1.0, 2.0, 3.0, 4.0],
        "zero": [0, 0, 0, 0, 0],
        "area": ["north", "north", "south", "north", None],
        "shop": ["x", "y", "x", "x", "y"],
        "code": [1, 1, 2, 2, 3],
    }
    schema = {name: SCHEMA[name] for name in columns}
    frame = pd.DataFrame(columns)
    return transform_dataset_with_schema(to_dashai_dataset(frame), schema)


def _draw(explorer_class, columns=None, dataset=None, name="", **params):
    params = {**_defaults(explorer_class), **params}
    explorer_class.validate_parameters(params)
    explorer = explorer_class(**params)
    selected = columns or COLUMNS_OF[explorer_class]
    prepared = explorer.prepare_dataset(
        dataset or _dataset(), [{"columnName": column} for column in selected]
    )
    return explorer.launch_exploration(prepared, _Explorer(selected, name))


def _defaults(explorer_class):
    fields = explorer_class.get_schema()["properties"]
    return {name: field["placeholder"] for name, field in fields.items()}


def _refused(explorer_class, **options):
    with pytest.raises(ValueError, match=r"\S+ \S+") as error:
        _draw(explorer_class, **options)
    return str(error.value)


@pytest.mark.parametrize("explorer_class", EXPLORERS)
def test_is_registered_with_texts_in_every_language(explorer_class):
    assert explorer_class in get_initial_components()
    for text in (explorer_class.DISPLAY_NAME, explorer_class.DESCRIPTION):
        for language in ("en", "es", "pt", "de", "zh"):
            assert getattr(text, language)


@pytest.mark.parametrize("explorer_class", EXPLORERS)
def test_its_image_is_like_the_others(explorer_class):
    with Image.open(IMAGES / explorer_class.IMAGE_PREVIEW) as image:
        assert (image.format, image.size) == ("PNG", (1200, 800))


@pytest.mark.parametrize("explorer_class", EXPLORERS)
def test_the_figure_is_saved_and_read_again(explorer_class, tmp_path):
    figure = _draw(explorer_class, name="My chart")
    assert figure.layout.title.text == "My chart"

    explorer = explorer_class(**_defaults(explorer_class))
    path = explorer.save_notebook(None, _Explorer([]), tmp_path, figure)
    [artifact] = explorer.get_results(path, {})

    assert Path(path) == tmp_path / "7.json"
    assert isinstance(artifact, PlotlyArtifact)
    assert json.loads(artifact.payload)["data"][0]["type"] == figure.data[0].type


@pytest.mark.parametrize("explorer_class", NUMERIC)
def test_columns_without_numbers_are_refused(explorer_class):
    empty = _dataset(a=[None, None], b=[1, 2], c=[1.0, 2.0])
    message = _refused(explorer_class, dataset=empty)
    assert "a" in message
    assert "draw" in message


@pytest.mark.parametrize("explorer_class", SIZED)
def test_sizes_count_the_rows_or_add_up_a_column(explorer_class):
    counted = json.loads(_draw(explorer_class).to_json())["data"][0]
    added = json.loads(_draw(explorer_class, value_column="c").to_json())["data"][0]

    def sizes(trace):
        trace = trace.get("link", trace)
        return sorted(trace.get("values", trace.get("value", trace.get("x"))))

    assert max(sizes(counted)) in (2, 3)
    assert max(sizes(added)) in (10, 14)


@pytest.mark.parametrize("explorer_class", SIZED)
def test_a_size_cannot_be_negative_or_nothing(explorer_class):
    assert "negative" in _refused(explorer_class, value_column="signed")
    assert "adds up to 0" in _refused(explorer_class, value_column="zero")


@pytest.mark.parametrize("explorer_class", SIZED)
def test_a_missing_category_is_shown(explorer_class):
    assert "(missing)" in _draw(explorer_class).to_json()


@pytest.mark.parametrize(
    "explorer_class",
    [
        *SIZED,
        ViolinPlotExplorer,
        RadarChartExplorer,
        Scatter3DPlotExplorer,
        TernaryPlotExplorer,
    ],
)
def test_one_row_is_drawn(explorer_class):
    one = _dataset(a=[1.5], b=[2], c=[3.0], area=["north"], shop=["x"])
    assert len(_draw(explorer_class, dataset=one).data) == 1


def test_violin_draws_one_shape_per_group():
    figure = _draw(ViolinPlotExplorer, group_column="shop", horizontal=True)
    assert [trace.name for trace in figure.data] == ["x", "y"]
    assert figure.data[0].orientation == "h"
    assert list(figure.data[0].x) == [1.0, 3.0, 4.0]


def test_violin_can_hide_the_points_and_the_box():
    figure = _draw(ViolinPlotExplorer, points="none", box=False)
    assert figure.data[0].points is False
    assert not figure.data[0].box.visible


def test_too_many_groups_are_refused():
    many = _dataset(a=[1.0] * 60, area=[f"n{place}" for place in range(60)])
    message = _refused(ViolinPlotExplorer, dataset=many, group_column="area")
    assert "60 different values" in message


def test_pie_joins_the_smallest_categories():
    names = ["a"] * 5 + ["b"] * 4 + ["c", "d", "e"]
    figure = _draw(PieChartExplorer, dataset=_dataset(area=names), max_slices=3)
    assert list(figure.data[0].labels) == ["a", "b", "Other (3 categories)"]
    assert list(figure.data[0].values) == [5, 4, 3]


def test_pie_can_have_a_hole():
    assert _draw(PieChartExplorer).data[0].hole == 0
    assert _draw(PieChartExplorer, donut=True).data[0].hole > 0


def test_funnel_sorts_its_stages_or_keeps_their_order():
    stages = _dataset(area=["buy", "visit", "visit", "visit", "cart", "cart"])
    by_size = _draw(FunnelChartExplorer, dataset=stages)
    as_found = _draw(FunnelChartExplorer, dataset=stages, stage_order="appearance")
    assert list(by_size.data[0].y) == ["visit", "cart", "buy"]
    assert list(as_found.data[0].y) == ["buy", "visit", "cart"]


@pytest.mark.parametrize("explorer_class", [TreemapExplorer, SunburstExplorer])
def test_nested_parts_add_up_to_the_part_that_holds_them(explorer_class):
    trace = _draw(explorer_class, value_column="c").data[0]
    total = dict(zip(trace.ids, trace.values, strict=True))
    inside = {}
    for parent, value in zip(trace.parents, trace.values, strict=True):
        inside[parent] = inside.get(parent, 0) + value
    assert len(set(trace.ids)) == len(trace.ids)
    assert inside.pop("") == 21
    assert all(total[parent] == value for parent, value in inside.items())


def test_equal_names_at_different_levels_stay_apart():
    same = _dataset(area=["x", "y"], shop=["x", "x"])
    trace = _draw(TreemapExplorer, dataset=same).data[0]
    assert sorted(trace.labels) == ["x", "x", "x", "y"]
    assert len(set(trace.ids)) == 4


def test_too_many_nested_parts_are_refused():
    names = [f"n{place}" for place in range(2001)]
    message = _refused(TreemapExplorer, columns=["area"], dataset=_dataset(area=names))
    assert "2000 combinations" in message


def test_sankey_keeps_columns_apart_unless_names_are_joined():
    moves = _dataset(area=["buy", "sell"], shop=["sell", "return"])
    apart = _draw(SankeyDiagramExplorer, dataset=moves)
    joined = _draw(SankeyDiagramExplorer, dataset=moves, join_equal_names=True)
    assert list(apart.data[0].node.label) == ["buy", "sell", "sell", "return"]
    assert [note.text for note in apart.layout.annotations] == ["area", "shop"]
    assert list(joined.data[0].node.label) == ["buy", "sell", "return"]
    assert not joined.layout.annotations


def test_radar_puts_every_column_on_the_same_scale():
    figure = _draw(RadarChartExplorer, group_column="shop")
    scaled, real = figure.data[0].r, figure.data[0].customdata
    assert [trace.name for trace in figure.data] == ["x", "y"]
    assert scaled[:3] == pytest.approx([(8 / 3 - 1) / 3, (8 / 3 - 1) / 4, 13 / 21])
    assert real[2] == pytest.approx(16 / 3)
    assert figure.data[0].theta[0] == figure.data[0].theta[-1]


def test_radar_can_keep_the_real_values():
    figure = _draw(RadarChartExplorer, same_scale=False, statistic="median")
    assert list(figure.data[0].r) == [2.5, 2, 4, 2.5]


def test_radar_centers_a_column_with_a_single_value():
    figure = _draw(RadarChartExplorer, columns=["a", "b", "zero"])
    assert figure.data[0].r[2] == 0.5
    assert figure.data[0].customdata[2] == 0


def test_points_need_a_value_in_every_column():
    for explorer_class in (Scatter3DPlotExplorer, TernaryPlotExplorer):
        trace = json.loads(_draw(explorer_class).to_json())["data"][0]
        assert trace["type"] in ("scatter3d", "scatterternary")
    assert len(_draw(TernaryPlotExplorer).data[0].a) == 4


@pytest.mark.parametrize("explorer_class", [Scatter3DPlotExplorer, TernaryPlotExplorer])
def test_points_take_a_color_per_category_or_a_scale(explorer_class):
    by_code = _draw(explorer_class, color_column="code")
    by_number = _draw(explorer_class, color_column="b")
    assert [trace.name for trace in by_code.data] == ["1", "2"]
    assert len(by_number.data) == 1
    assert by_number.data[0].marker.coloraxis == "coloraxis"


def test_the_size_of_a_point_cannot_be_negative_or_nothing():
    assert "negative" in _refused(Scatter3DPlotExplorer, size_column="signed")
    assert "0 or missing" in _refused(Scatter3DPlotExplorer, size_column="zero")
    assert len(_draw(Scatter3DPlotExplorer, size_column="c").data[0].marker.size) == 4


def test_ternary_refuses_negative_parts_and_empty_wholes():
    columns = ["a", "b", "signed"]
    assert "signed" in _refused(TernaryPlotExplorer, columns=columns)
    nothing = _dataset(a=[0.0], b=[0], c=[0.0])
    assert "0 in every row" in _refused(TernaryPlotExplorer, dataset=nothing)


def test_surface_averages_the_rows_of_each_cell():
    rows = _dataset(a=[1.0, 1.0, 2.0], b=[1, 1, 2], c=[2.0, 4.0, 9.0])
    trace = _draw(SurfacePlotExplorer, dataset=rows).data[0]
    assert (list(trace.x), list(trace.y)) == ([1.0, 2.0], [1.0, 2.0])
    assert trace.z[0][0] == 3.0
    assert trace.z[1][1] == 9.0
    assert pd.isna(trace.z[0][1])
    assert _draw(SurfacePlotExplorer, dataset=rows, fill_gaps=True).data[0].connectgaps


def test_a_wide_axis_is_divided_into_cells():
    rows = _dataset(a=[float(place) for place in range(100)], b=list(range(100)))
    trace = _draw(ContourPlotExplorer, dataset=rows, cells=10).data[0]
    assert len(trace.x) == len(trace.y) == 10
    assert sum(sum(row) for row in trace.z) == 100
    assert trace.z[9][9] == 10


def test_contour_can_draw_the_average_of_a_column():
    figure = _draw(ContourPlotExplorer, value_column="c", filled=False)
    assert figure.data[0].contours.coloring == "lines"
    assert figure.layout.coloraxis.colorbar.title.text == "average of c"


def _surface_of(heights):
    rows = _dataset(a=[1.0, 2.0, 2.0], b=[1, 1, 2], c=heights)
    return _draw(SurfacePlotExplorer, dataset=rows)


def _contour_of(levels):
    rows = _dataset(a=[1.0, 2.0, 2.0], b=[1, 1, 2], c=levels)
    return _draw(ContourPlotExplorer, dataset=rows, value_column="c")


@pytest.mark.parametrize("figure_of", [_surface_of, _contour_of])
@pytest.mark.parametrize(
    ("values", "name"),
    [
        ([1.0, 2.0, 3.0], "sequential"),
        ([0.0, 2.0, 3.0], "sequential"),
        ([-1.0, 2.0, 3.0], "diverging"),
        ([0.0, 0.0, 0.0], "diverging"),
        ([-3.0, -2.0, -1.0], "sequentialminus"),
    ],
)
def test_the_figure_has_the_scale_that_plotly_would_choose(figure_of, values, name):
    figure = figure_of(values)
    expected = figure.layout.template.layout.colorscale[name]
    assert figure.layout.coloraxis.colorscale == expected


@pytest.fixture
def other_scale(monkeypatch):
    scale = ((0.0, "#ffffff"), (1.0, "#123456"))
    template = go.layout.Template(layout={"colorscale": {"sequential": scale}})
    pio.templates["test_colors"] = template
    monkeypatch.setattr(pio.templates, "default", "test_colors")
    yield scale
    del pio.templates["test_colors"]


@pytest.mark.parametrize("figure_of", [_surface_of, _contour_of])
def test_the_scale_follows_the_default_template(figure_of, other_scale):
    assert figure_of([1.0, 2.0, 3.0]).layout.coloraxis.colorscale == other_scale


def test_a_contour_that_counts_rows_has_a_scale():
    figure = _draw(ContourPlotExplorer)
    expected = figure.layout.template.layout.colorscale.sequential
    assert figure.layout.coloraxis.colorscale == expected


@pytest.mark.parametrize("explorer_class", [SurfacePlotExplorer, ContourPlotExplorer])
def test_a_grid_needs_two_values_on_each_axis(explorer_class):
    flat = _dataset(a=[1.0, 1.0], b=[1, 2], c=[1.0, 2.0])
    assert "'a' has a single value" in _refused(explorer_class, dataset=flat)


def test_a_long_name_is_broken_in_lines():
    assert in_lines("short_name") == "short_name"
    assert in_lines("one_name_that_is_long_enough_to_break") == (
        "one_name_that_is_long_<br>enough_to_break"
    )
    assert in_lines("x" * 40) == "x" * 40
