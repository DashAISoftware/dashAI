from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from DashAI.back.dataloaders.classes.dashai_dataset import to_dashai_dataset
from DashAI.back.exploration.explorers.ecdf_plot import ECDFPlotExplorer

FRAME = pd.DataFrame(
    {
        "mass": [3000.0, 4000.0, 4000.0, 5000.0, np.nan],
        "depth": [10.0, 20.0, np.nan, np.nan, 15.0],
        "group": ["a", "a", "b", "b", "b"],
    }
)


def _curves(columns, frame=FRAME, **params):
    explorer = ECDFPlotExplorer(**{"ecdf_norm": "probability", **params})
    info = SimpleNamespace(
        columns=[{"columnName": name} for name in columns], name=None, id=1
    )
    figure = explorer.launch_exploration(to_dashai_dataset(frame), info)
    return figure, {
        trace.name: dict(zip(trace.x, trace.y, strict=True)) for trace in figure.data
    }


@pytest.mark.parametrize(
    ("norm", "whole"), [("probability", 1.0), ("percent", 100.0), ("none", 4)]
)
def test_a_missing_value_is_not_counted(norm, whole):
    _, curves = _curves(["mass"], ecdf_norm=norm)

    assert curves == {
        "": {3000.0: whole / 4, 4000.0: whole * 3 / 4, 5000.0: pytest.approx(whole)}
    }


def test_each_group_ends_at_the_whole():
    _, curves = _curves(["mass"], color_column="group")

    assert curves == {"a": {3000.0: 0.5, 4000.0: 1.0}, "b": {4000.0: 0.5, 5000.0: 1.0}}


def test_each_column_leaves_out_only_its_own_missing_values():
    figure, curves = _curves(["mass", "depth"])

    assert curves["mass"][5000.0] == 1.0
    assert curves["depth"] == pytest.approx({10.0: 1 / 3, 15.0: 2 / 3, 20.0: 1.0})
    assert figure.layout.xaxis.title.text == "value"
    assert figure.layout.legend.title.text == "variable"


def test_each_panel_ends_at_the_whole():
    figure, _ = _curves(["mass", "depth"], facet_col="group")

    assert len(figure.data) == 4
    assert {trace.y[-1] for trace in figure.data} == {1.0}


def test_a_group_column_named_like_the_axes_still_works():
    frame = FRAME.rename(columns={"group": "value"})
    _, curves = _curves(["mass", "depth"], frame, color_column="value")

    assert {max(curve.values()) for curve in curves.values()} == {1.0}


@pytest.mark.parametrize("columns", [["mass"], ["mass", "depth"]])
def test_columns_without_any_value_draw_an_empty_plot(columns):
    frame = FRAME.assign(mass=np.nan, depth=np.nan)
    _, curves = _curves(columns, frame)

    assert not any(curves.values())


@pytest.mark.parametrize("columns", [["mass"], ["mass", "depth"]])
@pytest.mark.parametrize("group", [None, "group", "mass"])
def test_without_missing_values_the_plot_is_the_one_of_plotly(columns, group):
    import plotly.express as px

    frame = FRAME.assign(
        mass=[1.0, 2.0, 2.0, 3.0, 5.0], depth=[3.0, 1.0, 4.0, 1.0, 5.0]
    )
    figure, _ = _curves(columns, frame, color_column=group, facet_row="group")
    expected = px.ecdf(
        frame,
        x=columns if len(columns) > 1 else columns[0],
        color=group,
        facet_row="group",
        ecdfnorm="probability",
        title=figure.layout.title.text,
    )

    assert figure.to_json() == expected.to_json()
