"""Scatter plot, density heatmap and box plot read their axes from parameters.

They used to read them from the selected columns, by position. Each axis is a
column field now, the explorers take no scope, and the migration that moves
saved explorations (``7365f6118f6d``) puts each column in the role its
position had. These tests pin that the roles draw as the positions did.
"""

from types import SimpleNamespace

import plotly.express as px
import pyarrow as pa
import pytest

from DashAI.back.core.chart_theme import SURFACE_SCALE
from DashAI.back.core.schema_fields import column_fields, find_column_problems
from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset
from DashAI.back.exploration.explorers.box_plot import BoxPlotExplorer
from DashAI.back.exploration.explorers.density_heatmap import (
    DensityHeatmapExplorer,
)
from DashAI.back.exploration.explorers.scatter_plot import ScatterPlotExplorer
from DashAI.back.types.value_types import Float, Integer

INFO = SimpleNamespace(columns=[], name=None, id=1)


def _dataset():
    table = pa.table(
        {
            "a": pa.array([1.0, 2.0, 2.0, 3.0, 5.0, 8.0]),
            "b": pa.array([4.0, 1.0, 3.0, 3.0, 2.0, 7.0]),
            "g": pa.array([1, 1, 2, 2, 3, 3]),
        }
    )
    return DashAIDataset(
        table,
        types={
            "a": Float(arrow_type=pa.float64()),
            "b": Float(arrow_type=pa.float64()),
            "g": Integer(arrow_type=pa.int64()),
        },
    )


def _frame():
    return _dataset().to_pandas()


@pytest.mark.parametrize(
    "explorer", [ScatterPlotExplorer, DensityHeatmapExplorer, BoxPlotExplorer]
)
def test_the_axis_explorers_take_no_scope(explorer):
    assert explorer.get_metadata()["input_cardinality"] == {"exact": 0}


@pytest.mark.parametrize(
    ("explorer", "required", "optional"),
    [
        (ScatterPlotExplorer, {"x_column", "y_column"}, set()),
        (DensityHeatmapExplorer, {"x_column", "y_column"}, set()),
        (BoxPlotExplorer, {"value_column"}, {"group_column"}),
    ],
)
def test_the_axes_are_column_fields(explorer, required, optional):
    fields = column_fields(explorer.SCHEMA)
    axes = required | optional

    assert {name for name in axes if fields[name].required} == required
    assert all(fields[name].scope == "any" for name in axes)


def test_the_scatter_plot_draws_x_and_y():
    figure = ScatterPlotExplorer(x_column="a", y_column="b").launch_exploration(
        _dataset(), INFO
    )
    expected = px.scatter(_frame(), x="a", y="b", title="Scatter Plot of a vs b")

    assert figure.to_dict() == expected.to_dict()


def test_the_scatter_plot_refuses_a_text_axis():
    columns_spec = {
        "a": {"type": "Float", "dtype": "float64"},
        "species": {"type": "Categorical", "dtype": "string"},
        "coded": {"type": "Categorical", "dtype": "int64"},
    }

    problems = find_column_problems(
        ScatterPlotExplorer.SCHEMA,
        {"x_column": "species", "y_column": "coded"},
        columns_spec,
    )

    assert [(problem.field, problem.kind) for problem in problems] == [
        ("x_column", "dtype")
    ]


def test_the_density_heatmap_draws_x_and_y():
    explorer = DensityHeatmapExplorer(x_column="a", y_column="b", nbinsx=3, nbinsy=None)
    figure = explorer.launch_exploration(_dataset(), INFO)
    expected = px.density_heatmap(
        _frame(),
        x="a",
        y="b",
        nbinsx=3,
        nbinsy=None,
        color_continuous_scale=SURFACE_SCALE,
        title="Density Heatmap of a and b",
    )

    assert figure.to_dict() == expected.to_dict()


@pytest.mark.parametrize("horizontal", [False, True])
def test_the_box_plot_of_one_column_draws_it_as_the_values(horizontal):
    """As with one selected column."""
    explorer = BoxPlotExplorer(
        value_column="a", horizontal=horizontal, points="outliers"
    )
    figure = explorer.launch_exploration(_dataset(), INFO)
    expected = px.box(
        _frame(),
        x="a" if horizontal else None,
        y=None if horizontal else "a",
        title="Boxplot of a",
        points="outliers",
    )

    assert figure.to_dict() == expected.to_dict()


@pytest.mark.parametrize("horizontal", [False, True])
def test_the_box_plot_groups_as_the_first_of_two_columns_did(horizontal):
    """With two selected columns the first was the group, the second the
    values: on x and y, swapped when horizontal."""
    explorer = BoxPlotExplorer(
        value_column="a", group_column="g", horizontal=horizontal, points="all"
    )
    figure = explorer.launch_exploration(_dataset(), INFO)
    expected = px.box(
        _frame(),
        x="a" if horizontal else "g",
        y="g" if horizontal else "a",
        title="Boxplot of g vs a",
        points="all",
    )

    assert figure.to_dict() == expected.to_dict()
