import importlib
import json
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
import pyarrow as pa
import pytest

from DashAI.back.core import chart_theme
from DashAI.back.core.chart_theme import (
    DIVERGING_SCALE,
    MAIN_COLORS,
    SEQUENTIAL_SCALE,
    SERIES_COLORS,
    SURFACE_SCALE,
    signed_colors,
    surface_scale,
    use_chart_theme,
)
from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset
from DashAI.back.types.categorical import Categorical
from DashAI.back.types.value_types import Date, Float, Integer, Text

ROOT = Path(chart_theme.__file__).parents[3]
COLOR = re.compile(r"#[0-9a-fA-F]{6}\b|rgba?\([^)]*\)")
NAMED = re.compile(r'"(?:black|white|red|blue|green|gray|grey|orange)"')
NUMBERS = ["a", "b", "c"]
MATRIX = {
    "method": "pearson",
    "min_periods": 1,
    "delta_degree_of_freedom": 1,
    "numeric_only": True,
    "plot": True,
}
HISTOGRAM = {"histfunc": "count", "histnorm": "", "color_column": "kind"}
ECDF = {"ecdf_norm": "probability", "color_column": "kind"}
EXPLORERS = [
    (
        "scatter_plot.ScatterPlotExplorer",
        [],
        {"x_column": "a", "y_column": "b", "color_column": "kind"},
    ),
    (
        "scatter_plot.ScatterPlotExplorer",
        [],
        {"x_column": "a", "y_column": "b", "color_column": "c"},
    ),
    ("box_plot.BoxPlotExplorer", [], {"value_column": "a"}),
    ("multibox_plot.MultiColumnBoxPlotExplorer", NUMBERS, {}),
    ("corr_matrix.CorrelationMatrixExplorer", NUMBERS, MATRIX),
    ("cov_matrix.CovarianceMatrixExplorer", NUMBERS, MATRIX),
    (
        "density_heatmap.DensityHeatmapExplorer",
        [],
        {"x_column": "a", "y_column": "b"},
    ),
    ("ecdf_plot.ECDFPlotExplorer", ["a"], ECDF),
    ("histogram_plot.HistogramPlotExplorer", ["a"], HISTOGRAM),
    ("scatter_matrix.ScatterMatrixExplorer", NUMBERS, {"color_column": "kind"}),
    ("parallel_categories.ParallelCategoriesExplorer", ["kind", "group"], {}),
    ("parallel_cordinates.ParallelCordinatesExplorer", NUMBERS, {"color_column": "a"}),
    ("clustering_scatter.ClusteringScatterExplorer", NUMBERS, {}),
    ("clustering_heatmap.ClusteringHeatmapExplorer", NUMBERS, {}),
    ("cluster_distribution.ClusterDistributionExplorer", NUMBERS, {}),
    ("silhouette_plot.SilhouettePlotExplorer", NUMBERS, {}),
    ("dendrogram.DendrogramExplorer", NUMBERS, {}),
    ("time_series_plot.TimeSeriesPlotExplorer", ["day", "a"], {}),
    ("autocorrelation_plot.AutocorrelationExplorer", ["day", "a"], {"n_lags": 5}),
    (
        "seasonal_decomposition.SeasonalDecompositionExplorer",
        ["day", "a"],
        {"period": 7},
    ),
    ("text_statistics.TextStatisticsExplorer", ["text"], {}),
    ("top_terms.TopTermsExplorer", ["text"], {}),
]


@pytest.fixture(autouse=True)
def _chart_theme():
    before = pio.templates.default
    use_chart_theme()
    yield
    pio.templates.default = before


@pytest.fixture(scope="module", name="dataset")
def _dataset():
    rows = 60
    values = np.random.default_rng(0).normal(size=(rows, 3))
    clusters = np.arange(rows) % 3
    values += clusters[:, None] * 4
    values[:, 2] *= -1
    frame = pd.DataFrame(values, columns=NUMBERS)
    frame["kind"] = [f"kind {i % 4}" for i in range(rows)]
    frame["group"] = [f"group {i % 2}" for i in range(rows)]
    frame["cluster"] = clusters - 1
    frame["day"] = pd.date_range("2024-01-01", periods=rows).strftime("%Y-%m-%d")
    frame["text"] = [f"some words about number {i}" for i in range(rows)]
    types = {name: Float(arrow_type=pa.float64()) for name in NUMBERS}
    types.update(
        kind=Categorical(values=sorted(frame["kind"].unique())),
        group=Categorical(values=sorted(frame["group"].unique())),
        cluster=Integer(arrow_type=pa.int64()),
        day=Date(arrow_type=pa.string(), format="%Y-%m-%d"),
        text=Text(arrow_type=pa.string()),
    )
    return DashAIDataset(pa.Table.from_pandas(frame, preserve_index=False), types=types)


def _allowed():
    colors = {
        *SERIES_COLORS,
        *(color for _, color in SEQUENTIAL_SCALE + DIVERGING_SCALE),
        chart_theme.TEXT,
        chart_theme.GRID,
        chart_theme.SOLID_GRID,
        chart_theme.TABLE_HEADER,
        chart_theme.NEUTRAL,
    }
    return {color.replace(" ", "").lower() for color in colors}


def _foreign_colors(figure):
    text = figure.to_json()
    found = {color.replace(" ", "").lower() for color in COLOR.findall(text)}
    return sorted(found - _allowed()) + NAMED.findall(text)


@pytest.mark.parametrize(("path", "columns", "params"), EXPLORERS)
def test_every_color_of_an_explorer_is_from_dashai(dataset, path, columns, params):
    module, name = path.split(".")
    explorer_class = getattr(
        importlib.import_module(f"DashAI.back.exploration.explorers.{module}"), name
    )
    if name.startswith(("Cluster", "Silhouette")):
        params = {"cluster_column": "cluster", **params}
    info = SimpleNamespace(
        id=1, name=None, columns=[{"columnName": column} for column in columns]
    )
    figure = explorer_class(**params).launch_exploration(dataset, info)
    assert isinstance(figure, go.Figure)
    assert _foreign_colors(figure) == []


@pytest.mark.parametrize(
    "figure",
    [
        lambda: go.Figure(go.Bar(x=[1, 2], y=[1, 2])),
        lambda: go.Figure(go.Surface(z=[[1, 2], [3, 4]])),
        lambda: go.Figure(go.Table(cells={"values": [[1]]})),
        lambda: px.scatter(x=[1, 2], y=[1, 2], color=["a", "b"]),
        lambda: px.scatter(x=[1, 2], y=[1, 2], color=[1, 2]),
    ],
)
def test_a_chart_without_colors_of_its_own_takes_the_ones_of_dashai(figure):
    assert _foreign_colors(figure()) == []


def test_the_chosen_colors_win():
    figure = px.scatter(
        x=[1, 2], y=[1, 2], color=["a", "b"], color_discrete_sequence=["#123456"]
    )
    assert figure.data[0].marker.color == "#123456"
    assert px.imshow([[1, 2]], color_continuous_scale="Viridis").layout.coloraxis
    assert "#440154" in px.imshow([[1, 2]], color_continuous_scale="Viridis").to_json()


def test_there_are_more_colors_than_the_ten_of_the_palette():
    assert SERIES_COLORS[: len(MAIN_COLORS)] == MAIN_COLORS
    assert len(SERIES_COLORS) == len({color.lower() for color in SERIES_COLORS}) == 22


def test_a_heatmap_diverges_only_when_its_values_go_to_both_sides():
    assert surface_scale([[1, 0.5]]) == {"color_continuous_scale": SURFACE_SCALE}
    assert surface_scale([[np.nan, -1]]) == {"color_continuous_scale": SURFACE_SCALE}
    assert surface_scale(pd.DataFrame({"a": [1, -1]})) == {
        "color_continuous_scale": DIVERGING_SCALE,
        "color_continuous_midpoint": 0,
    }


def test_the_sign_of_a_value_gives_its_color():
    assert signed_colors([1.0, 0.0, -1.0]) == ["#2C7AFF", "#2C7AFF", "#E65100"]


def test_the_colors_are_the_ones_of_the_frontend():
    source = ROOT / "DashAI" / "front" / "src"
    theme = (source / "styles" / "theme.js").read_text(encoding="utf-8")
    defaults = (source / "utils" / "plotlyDefaults.ts").read_text(encoding="utf-8")
    tokens = {
        *MAIN_COLORS,
        *(color for _, color in SEQUENTIAL_SCALE + DIVERGING_SCALE),
        chart_theme.TEXT,
        chart_theme.NEUTRAL,
        chart_theme.GRID,
    }
    assert [color for color in tokens if color not in theme] == []
    swapped = {
        *(color for _, color in SEQUENTIAL_SCALE + DIVERGING_SCALE),
        chart_theme.SURFACE,
        chart_theme.TEXT,
        chart_theme.GRID,
    }
    assert [color for color in swapped if f'"{color}"' not in defaults] == []


def test_only_the_app_changes_the_default_of_plotly(tmp_path):
    script = """
import json, pathlib, sys
import plotly.io as pio
import DashAI
from DashAI.back.core import chart_theme
from DashAI.back.exploration.explorers import scatter_plot
seen = [pio.templates.default]
from DashAI.back.container import build_container
from DashAI.back.dependencies.config_builder import build_config_dict
build_container(build_config_dict(pathlib.Path(sys.argv[1]), "ERROR"))
seen.append(pio.templates.default)
print(json.dumps(seen))
"""
    result = subprocess.run(
        [sys.executable, "-W", "ignore", "-c", script, str(tmp_path)],
        capture_output=True,
        text=True,
        cwd=ROOT,
        check=True,
    )
    assert json.loads(result.stdout.splitlines()[-1]) == ["plotly", "dashai"]
