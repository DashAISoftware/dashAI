"""The colors of the charts made by the backend.

Every value is a color of the frontend, in its light mode: the series follow
``DashAI/front/src/utils/chartColors.js``, which the charts of the Models module
use, and the rest comes from ``DashAI/front/src/styles/theme.js`` and
``chartPalette.ts``. In dark mode ``DashAI/front/src/utils/plotlyTheme.js``
swaps the values of the template for the ones of that mode, so a change here
needs the same change there.
"""

from typing import TYPE_CHECKING, Any, Dict, Iterable, List

if TYPE_CHECKING:
    from plotly.graph_objects.layout import Template

TEMPLATE_NAME = "dashai"

SURFACE = "#FFFFFF"
TEXT = "#191817"
GRID = "rgba(0,28,52,0.10)"
SOLID_GRID = "#E6E8EB"
TABLE_HEADER = "rgba(44,122,255,0.1)"
FONT_FAMILY = "Geist, sans-serif"

MAIN_COLORS = [
    "#2C7AFF",
    "#ff9800",
    "#66bb6a",
    "#ab47bc",
    "#ef5350",
    "#26a69a",
    "#8d6e63",
    "#1A5FA3",
    "#42a5f5",
    "#78909c",
]
"""The ten colors of the Models charts, in their order."""

ACTUAL, FORECAST = MAIN_COLORS[:2]

NEUTRAL = "#9e9e9e"
"""Reference lines, limits and the points that belong to no category."""

POSITIVE = "#2C7AFF"
NEGATIVE = "#E65100"

SEQUENTIAL_SCALE = [[0, "#A7C7FF"], [0.5, "#2C7AFF"], [1, "#001C34"]]
"""Scale of points and lines, whose lowest value must stand out from the paper."""

SURFACE_SCALE = [[0, SURFACE], [1, POSITIVE]]
"""Scale of a surface that fills the chart, such as a heatmap without negatives."""

DIVERGING_SCALE = [[0, NEGATIVE], [0.5, SURFACE], [1, POSITIVE]]
"""Scale of a surface whose values go to both sides of zero."""

_REPLACED = {
    "#E5ECF6": SURFACE,
    "white": GRID,
    "#2a3f5f": TEXT,
    "#C8D4E3": TABLE_HEADER,
    "#EBF0F8": SURFACE,
}


def _mixed(color: str, other: int, share: float) -> str:
    channels = (int(color[at : at + 2], 16) for at in (1, 3, 5))
    return "#" + "".join(
        f"{round(value + (other - value) * share):02x}" for value in channels
    )


SERIES_COLORS = [
    *MAIN_COLORS,
    *(_mixed(color, 0, 0.4) for color in MAIN_COLORS[1:7]),
    *(_mixed(color, 255, 0.5) for color in MAIN_COLORS[1:7]),
]
"""The main colors, then darker and lighter tones of the ones that are not blue."""


def series_color(position: int) -> str:
    """Return the color of a series by its position in the chart.

    Parameters
    ----------
    position : int
        Position of the series, from zero.

    Returns
    -------
    str
        A color of the palette, which starts again after the last one.
    """
    return SERIES_COLORS[position % len(SERIES_COLORS)]


def translucent(color: str, opacity: float) -> str:
    """Return a color of the palette with some transparency.

    Parameters
    ----------
    color : str
        The color, as ``#rrggbb``.
    opacity : float
        From 0, invisible, to 1, solid.

    Returns
    -------
    str
        The color as ``rgba``.
    """
    red, green, blue = (int(color[at : at + 2], 16) for at in (1, 3, 5))
    return f"rgba({red}, {green}, {blue}, {opacity:.2f})"


def signed_colors(values: Iterable[float]) -> List[str]:
    """Color each value by its sign.

    Parameters
    ----------
    values : Iterable[float]
        The values of the bars.

    Returns
    -------
    List[str]
        One color per value, with zero counted as positive.
    """
    return [POSITIVE if value >= 0 else NEGATIVE for value in values]


def surface_scale(values: Any) -> Dict[str, Any]:
    """Choose the color scale of a heatmap drawn with Plotly Express.

    Parameters
    ----------
    values : Any
        The numbers of the cells, as an array or a data frame.

    Returns
    -------
    Dict[str, Any]
        The color arguments of the chart: the diverging scale with zero in the
        middle when the values go to both sides of zero, and otherwise the
        scale that starts at the color of the paper.
    """
    import numpy as np

    numbers = np.asarray(values, dtype=float)
    if (numbers < 0).any() and (numbers > 0).any():
        return {
            "color_continuous_scale": DIVERGING_SCALE,
            "color_continuous_midpoint": 0,
        }
    return {"color_continuous_scale": SURFACE_SCALE}


def _recolored(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: _recolored(item) for key, item in value.items() if key != "colorscale"
        }
    if isinstance(value, (list, tuple)):
        return [_recolored(item) for item in value]
    return _REPLACED.get(value, value) if isinstance(value, str) else value


def chart_template() -> "Template":
    """Build the Plotly template with the colors of dashAI.

    Returns
    -------
    plotly.graph_objects.layout.Template
        The default template of Plotly with every color replaced.
    """
    import plotly.graph_objects as go
    import plotly.io as pio

    template = _recolored(pio.templates["plotly"].to_plotly_json())
    layout = template["layout"]
    layout.update(
        colorway=SERIES_COLORS,
        colorscale={
            "sequential": SEQUENTIAL_SCALE,
            "sequentialminus": [
                [1 - at, color] for at, color in SEQUENTIAL_SCALE[::-1]
            ],
            "diverging": DIVERGING_SCALE,
        },
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        font={"color": TEXT, "family": FONT_FAMILY},
    )
    layout["geo"].update(
        bgcolor=SURFACE, lakecolor=SURFACE, landcolor=SOLID_GRID, subunitcolor=SURFACE
    )
    for axis in layout["scene"].values():
        axis.update(gridcolor=SOLID_GRID, linecolor=SOLID_GRID)
        axis.update(zerolinecolor=SOLID_GRID)
    for part in ("header", "cells"):
        template["data"]["table"][0][part]["line"] = {"color": GRID}
    return go.layout.Template(template)


def use_chart_theme() -> None:
    """Make the colors of dashAI the default of the figures of this process.

    Called when the app and its job worker start, and not when the package is
    imported, so a program that only imports dashAI keeps its own figures.
    """
    import plotly.io as pio

    if TEMPLATE_NAME not in pio.templates:
        pio.templates[TEMPLATE_NAME] = chart_template()
    pio.templates.default = TEMPLATE_NAME
