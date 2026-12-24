"""Panels and animation of a scatter plot."""

from typing import TYPE_CHECKING, Any, Dict, List, Tuple

from DashAI.back.exploration.chart_groups import check_group_count, group_names

if TYPE_CHECKING:
    import pandas as pd

    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset

PANEL = "__panel__"
FRAME = "__frame__"
MOST_PANELS = 12
MOST_FRAMES = 60
PANEL_HEIGHT = 240
NAME_LETTERS = 24
FRAME_MILLISECONDS = 700
RANGE_ROOM = 0.06
SCALE_ABOVE_PANELS = {
    "orientation": "h",
    "x": 0.5,
    "y": 1,
    "yanchor": "bottom",
    "ypad": 40,
    "thickness": 12,
    "title": {"side": "top"},
}


def panel_arguments(
    frame: "pd.DataFrame", dataset: "DashAIDataset", column: str
) -> Dict[str, Any]:
    """Build the arguments that split a plotly express chart into panels.

    Parameters
    ----------
    frame : pandas.DataFrame
        The rows of the chart. Gets one more column, with the panel of each row.
    dataset : DashAIDataset
        The dataset the rows come from.
    column : str
        Name of the column with one panel per value.

    Returns
    -------
    Dict[str, Any]
        Keyword arguments for the plotly express function.

    Raises
    ------
    ValueError
        If the column has too many values.
    """
    frame[PANEL], order = group_names(frame[column], dataset.types.get(column))
    check_group_count(column, len(order), MOST_PANELS, "panels")
    across = next(n for n in (1, 2, 3, 4) if n * min(n, 3) >= len(order))
    rows = -(-len(order) // across)
    return {
        "facet_col": PANEL,
        "facet_col_wrap": across,
        "facet_row_spacing": 0.3 / rows if rows > 1 else 0,
        "category_orders": {PANEL: order},
        "labels": {PANEL: column},
    }


def _in_lines(name: str) -> str:
    """Break a long name in two lines, and cut what is left.

    Parameters
    ----------
    name : str
        Text of a panel title or of the legend.

    Returns
    -------
    str
        The name, in lines for Plotly.
    """
    import textwrap

    return "<br>".join(
        textwrap.wrap(name, NAME_LETTERS, max_lines=2, placeholder="...")
    )


def _shared_title(figure: Any, axis: str) -> None:
    """Write the title of an axis once instead of once per panel.

    Parameters
    ----------
    figure : plotly.graph_objects.Figure
        Chart with panels.
    axis : str
        ``"x"`` or ``"y"``.
    """
    text = figure.layout[f"{axis}axis"].title.text
    if text is None:
        return
    figure.for_each_xaxis(
        lambda drawn: drawn.update(title_text=None)
    ) if axis == "x" else figure.for_each_yaxis(
        lambda drawn: drawn.update(title_text=None)
    )
    place = (
        {"x": 0.5, "y": 0, "yshift": -26, "yanchor": "top"}
        if axis == "x"
        else {"x": 0, "y": 0.5, "xshift": -42, "xanchor": "right", "textangle": -90}
    )
    figure.add_annotation(
        text=text, xref="paper", yref="paper", showarrow=False, font_size=14, **place
    )


def finish_panels(figure: Any) -> None:
    """Fit the titles of the panels and make room for every row.

    Parameters
    ----------
    figure : plotly.graph_objects.Figure
        Chart built with the arguments of ``panel_arguments``.
    """
    for title in figure.layout.annotations:
        title.text = _in_lines(title.text)
    _shared_title(figure, "x")
    _shared_title(figure, "y")
    rows = len({tuple(axis.domain) for axis in figure.select_yaxes()})
    figure.update_layout(meta={"panels": True})
    scale = any(trace.marker.coloraxis for trace in figure.data)
    if scale and any(trace.showlegend for trace in figure.data):
        figure.update_layout(
            coloraxis_colorbar=SCALE_ABOVE_PANELS,
            margin_t=150,
            title={"yref": "container", "y": 1, "yanchor": "top", "pad": {"t": 14}},
        )
    if rows > 1:
        figure.update_layout(height=rows * PANEL_HEIGHT + 160)


def _fix_range(figure: Any, axis: str) -> None:
    """Keep an axis still while the points move.

    Parameters
    ----------
    figure : plotly.graph_objects.Figure
        Chart that holds the points of every frame.
    axis : str
        ``"x"`` or ``"y"``.
    """
    import numpy as np
    import pandas as pd

    values = [
        pd.to_numeric(pd.Series(list(trace[axis])), errors="coerce").to_numpy(float)
        for trace in figure.data
        if trace[axis] is not None
    ]
    numbers = np.concatenate(values) if values else np.array([])
    numbers = numbers[np.isfinite(numbers)]
    if not len(numbers):
        return
    lowest, highest = float(numbers.min()), float(numbers.max())
    room = (highest - lowest) * RANGE_ROOM or 1.0
    update = figure.update_xaxes if axis == "x" else figure.update_yaxes
    update(range=[lowest - room, highest + room])


def animation_names(
    frame: "pd.DataFrame", dataset: "DashAIDataset", column: str
) -> Tuple[Dict[str, Any], List[str]]:
    """Find the frame of each row, and carry it into the chart.

    Parameters
    ----------
    frame : pandas.DataFrame
        The rows of the chart. Gets one more column, with the frame of each row.
    dataset : DashAIDataset
        The dataset the rows come from.
    column : str
        Name of the column with one frame per value.

    Returns
    -------
    Tuple[Dict[str, Any], List[str]]
        Keyword arguments for the plotly express function, and the names of
        the frames in order.

    Raises
    ------
    ValueError
        If the column has a single value or too many.
    """
    frame[FRAME], order = group_names(frame[column], dataset.types.get(column))
    if len(order) < 2:
        raise ValueError(
            f"The column '{column}' has a single value, so there is nothing to "
            "animate. Choose a column with at least two different values."
        )
    check_group_count(column, len(order), MOST_FRAMES, "steps of animation")
    return {"custom_data": [FRAME]}, order


def _points_of(trace: Any, name: str) -> Dict[str, Any]:
    """Pick the points of a trace that belong to one frame.

    Parameters
    ----------
    trace : plotly.graph_objects.Scatter
        Trace with the points of every frame, and the frame of each one as
        custom data.
    name : str
        Name of the frame.

    Returns
    -------
    Dict[str, Any]
        The values that change with the frame. Without points there is one
        empty point, so the trace keeps its place in the legend.
    """
    chosen = [i for i, data in enumerate(trace.customdata) if data[0] == name]

    def pick(values: Any) -> List[Any]:
        listed = values.tolist() if hasattr(values, "tolist") else list(values)
        return [listed[i] for i in chosen] or [None]

    points = {"x": pick(trace.x), "y": pick(trace.y)}
    marker = {
        key: pick(trace.marker[key]) if chosen else [0]
        for key in ("color", "size")
        if trace.marker[key] is not None
        and not isinstance(trace.marker[key], (str, int, float))
    }
    if marker:
        points["marker"] = marker
    return points


def animate(figure: Any, column: str, order: List[str]) -> None:
    """Turn a chart with the points of every frame into an animation.

    The chart shows the first frame until someone presses play or moves the
    slider, and every frame keeps the axes, the traces and the legend.

    Parameters
    ----------
    figure : plotly.graph_objects.Figure
        Chart built with the arguments of ``animation_names``.
    column : str
        Name of the column that moves the animation.
    order : List[str]
        The names of the frames, in order.
    """
    _fix_range(figure, "x")
    _fix_range(figure, "y")
    figure.frames = [
        {
            "name": name,
            "data": [
                {"type": trace.type, **_points_of(trace, name)} for trace in figure.data
            ],
        }
        for name in order
    ]
    for trace, first in zip(figure.data, figure.frames[0].data, strict=True):
        trace.update(first.to_plotly_json(), overwrite=False)
        trace.customdata = None
        trace.name = _in_lines(trace.name) if trace.name else trace.name

    def step(duration: int) -> Dict[str, Any]:
        return {
            "frame": {"duration": duration, "redraw": True},
            "mode": "immediate",
            "transition": {"duration": 0},
        }

    figure.update_layout(
        updatemenus=[
            {
                "type": "buttons",
                "direction": "left",
                "showactive": False,
                "x": 0,
                "xanchor": "left",
                "y": 0,
                "yanchor": "top",
                "pad": {"t": 62, "l": 0},
                "buttons": [
                    {
                        "label": "&#9654;",
                        "method": "animate",
                        "args": [
                            None,
                            {**step(FRAME_MILLISECONDS), "fromcurrent": True},
                        ],
                    },
                    {
                        "label": "&#9724;",
                        "method": "animate",
                        "args": [[None], step(0)],
                    },
                ],
            }
        ],
        sliders=[
            {
                "active": 0,
                "x": 0.28,
                "len": 0.72,
                "y": 0,
                "yanchor": "top",
                "pad": {"t": 46, "b": 8},
                "currentvalue": {"prefix": f"{column}: "},
                "steps": [
                    {
                        "label": name,
                        "method": "animate",
                        "args": [[name], step(0)],
                    }
                    for name in order
                ],
            }
        ],
    )
