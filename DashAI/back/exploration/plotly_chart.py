"""What the explorers that draw a single Plotly figure share."""

from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple

from DashAI.back.core.artifacts import Artifact, PlotlyArtifact
from DashAI.back.dependencies.database.models import Explorer, Notebook
from DashAI.back.types.value_types import Float, Integer

if TYPE_CHECKING:
    from pathlib import Path

    import numpy as np
    import pandas as pd

    from DashAI.back.dataloaders.classes.dashai_dataset import DashAIDataset

MISSING_LABEL = "(missing)"
MOST_GROUPS = 50
FEWEST_CELLS = 5
MOST_CELLS = 40
LINE_LETTERS = 22
SCENE_MARGIN = {"l": 10, "r": 10, "t": 60, "b": 10}
WHOLE_SCENE = {
    "aspectmode": "cube",
    "camera": {
        "eye": {"x": 1.65, "y": 1.65, "z": 1.1},
        "center": {"x": 0, "y": 0, "z": -0.12},
    },
}


class PlotlyChartMixin:
    """Save and load the figure of an explorer that draws one Plotly chart.

    Mix it in before the category base, so an explorer only writes
    ``launch_exploration``.
    """

    def save_notebook(
        self,
        __notebook_info__: Notebook,
        explorer_info: Explorer,
        save_path: "Path",
        result: Any,
    ) -> str:
        """Save the figure to a JSON file on disk.

        Parameters
        ----------
        __notebook_info__ : Notebook
            The notebook database record (unused).
        explorer_info : Explorer
            The explorer record used for filename generation.
        save_path : Path
            Directory where the file will be saved.
        result : Any
            The Plotly figure returned by ``launch_exploration``.

        Returns
        -------
        str
            The path of the saved JSON file as a POSIX string.
        """
        from pathlib import Path

        path = Path(save_path) / f"{explorer_info.id}.json"
        result.write_json(path.as_posix())
        return path.as_posix()

    def get_results(
        self, exploration_path: str, options: Dict[str, Any]
    ) -> List[Artifact]:
        """Load and return the saved figure for the frontend.

        Parameters
        ----------
        exploration_path : str
            Path to the JSON file saved by ``save_notebook``.
        options : Dict[str, Any]
            Rendering options from the frontend (unused).

        Returns
        -------
        List[Artifact]
            A single element list with the plotly artifact of the figure.
        """
        with open(exploration_path, "r", encoding="utf-8") as f:
            return [PlotlyArtifact(payload=f.read())]


def selected_columns(explorer_info: Explorer) -> List[str]:
    """Return the names of the selected columns, in their order.

    Parameters
    ----------
    explorer_info : Explorer
        The explorer record.

    Returns
    -------
    List[str]
        The column names.
    """
    return [column["columnName"] for column in explorer_info.columns]


def chart_title(explorer_info: Explorer, default: str) -> str:
    """Return the name the user gave to the exploration, or the default title.

    Parameters
    ----------
    explorer_info : Explorer
        The explorer record.
    default : str
        Title of an exploration without a name.

    Returns
    -------
    str
        The title of the chart.
    """
    return explorer_info.name or default


def in_lines(name: str) -> str:
    """Break a long name in lines, so it fits around a round or 3D chart.

    Parameters
    ----------
    name : str
        Name of a column.

    Returns
    -------
    str
        The name, broken after spaces and underscores when it is long.
    """
    import re

    lines = [""]
    for word in re.findall(r"[^\s_]+[\s_]*|[\s_]+", name):
        if lines[-1] and len(lines[-1] + word.rstrip()) > LINE_LETTERS:
            lines.append("")
        lines[-1] += word
    return "<br>".join(line.rstrip() for line in lines)


def default_color_scale(values: "np.ndarray") -> List[List[Any]]:
    """Return the scale Plotly gives to these values when the chart has none.

    Written in the figure, the plot editor can show and change it. It comes
    from the default template of this moment, and depends on the sign of the
    values as in Plotly.

    Parameters
    ----------
    values : np.ndarray
        The numbers that the scale colors. Missing values are left out.

    Returns
    -------
    List[List[Any]]
        The position and the color of each stop.
    """
    import numpy as np
    import plotly.io as pio

    lowest, highest = np.nanmin(values), np.nanmax(values)
    scales = pio.templates[pio.templates.default or "plotly"].layout.colorscale
    if lowest == highest:
        lowest, highest = lowest - 0.5, highest + 0.5
    if lowest * highest < 0:
        scale = scales.diverging
    elif lowest >= 0:
        scale = scales.sequential
    else:
        scale = scales.sequentialminus
    return [list(stop) for stop in scale]


def is_numeric(dataset: "DashAIDataset", column: str) -> bool:
    """Tell whether a column holds quantities instead of categories.

    Parameters
    ----------
    dataset : DashAIDataset
        The prepared dataset.
    column : str
        Name of the column.

    Returns
    -------
    bool
        True for a Float or an Integer column.
    """
    return isinstance(dataset.types.get(column), (Float, Integer))


def as_numbers(values: "pd.Series") -> "pd.Series":
    """Read a column as floats, with a missing value where there is no number.

    Parameters
    ----------
    values : pd.Series
        The column.

    Returns
    -------
    pd.Series
        The numbers. An infinite value counts as missing.
    """
    import numpy as np
    import pandas as pd

    numbers = pd.to_numeric(values, errors="coerce").astype(float)
    return numbers.where(np.isfinite(numbers))


def as_categories(values: "pd.Series") -> "pd.Series":
    """Read a column as text, so a missing value is a category of its own.

    Parameters
    ----------
    values : pd.Series
        The column.

    Returns
    -------
    pd.Series
        The names of the categories.
    """
    return values.astype(object).where(values.notna(), MISSING_LABEL).astype(str)


def as_amounts(frame: "pd.DataFrame", value_column: Optional[str]) -> "pd.Series":
    """Return how much each row adds to the size of what is drawn.

    Parameters
    ----------
    frame : pd.DataFrame
        The rows of the dataset.
    value_column : Optional[str]
        Numeric column to add up, or None to count the rows.

    Returns
    -------
    pd.Series
        One amount per row. A missing amount adds nothing.

    Raises
    ------
    ValueError
        If an amount is negative, or if nothing is left to draw.
    """
    import pandas as pd

    if value_column is None:
        amounts = pd.Series(1, index=frame.index)
    else:
        amounts = as_numbers(frame[value_column]).fillna(0)
        if (amounts < 0).any():
            raise ValueError(
                f"The column '{value_column}' has negative values, and this chart "
                "cannot draw a negative size. Choose another column or leave it "
                "empty to count the rows."
            )
    if amounts.sum() == 0:
        raise ValueError(
            "There is nothing to draw: the dataset has no rows."
            if value_column is None
            else f"There is nothing to draw: the column '{value_column}' adds up to 0."
        )
    return amounts


def amount_name(value_column: Optional[str]) -> str:
    """Name what the size of the drawn parts means.

    Parameters
    ----------
    value_column : Optional[str]
        Numeric column that is added up, or None when the rows are counted.

    Returns
    -------
    str
        ``"count"`` or a name such as ``"sum of price"``.
    """
    return "count" if value_column is None else f"sum of {value_column}"


def check_group_count(count: int, column: str, most: int = MOST_GROUPS) -> None:
    """Refuse a column with more categories than the chart can tell apart.

    Parameters
    ----------
    count : int
        Number of categories of the column.
    column : str
        Name of the column.
    most : int, optional
        Number of categories the chart accepts.

    Raises
    ------
    ValueError
        If there are too many categories.
    """
    if count > most:
        raise ValueError(
            f"The column '{column}' has {count} different values, and this chart "
            f"can tell apart at most {most}. Choose a column with fewer values."
        )


def complete_points(
    dataset: "DashAIDataset", columns: List[str], color_column: Optional[str]
) -> Tuple["pd.DataFrame", Optional[str]]:
    """Return the rows with a number in every column, and their colors.

    Parameters
    ----------
    dataset : DashAIDataset
        The prepared dataset.
    columns : List[str]
        Numeric columns that place each point.
    color_column : Optional[str]
        Column that colors the points, or None.

    Returns
    -------
    Tuple[pd.DataFrame, Optional[str]]
        The rows, and the color column when the dataset has it.

    Raises
    ------
    ValueError
        If no row is complete, or if the color column has too many categories.
    """
    frame = dataset.to_pandas()
    color = color_column if color_column in frame.columns else None
    if color is not None and not is_numeric(dataset, color):
        frame[color] = as_categories(frame[color])
        check_group_count(frame[color].nunique(), color)
    for column in columns:
        frame[column] = as_numbers(frame[column])
    frame = frame.dropna(subset=columns)
    if frame.empty:
        raise ValueError(
            "There is nothing to draw: no row has a value in every one of these "
            f"columns: {', '.join(columns)}."
        )
    return frame, color


def _axis_cells(
    values: "pd.Series", cells: int
) -> Tuple["np.ndarray", "np.ndarray", int]:
    import numpy as np

    different = np.unique(values)
    if len(different) < 2:
        raise ValueError(
            f"The column '{values.name}' has a single value, and this chart needs at "
            "least two different values on each axis."
        )
    if len(different) <= cells:
        return np.searchsorted(different, values), different, len(different)
    edges = np.linspace(different[0], different[-1], cells + 1)
    place = np.clip(np.searchsorted(edges, values, side="right") - 1, 0, cells - 1)
    return place, (edges[:-1] + edges[1:]) / 2, cells


def grid_of(
    frame: "pd.DataFrame",
    x: str,
    y: str,
    value: Optional[str],
    cells: Optional[int],
) -> Tuple["np.ndarray", "np.ndarray", "np.ndarray"]:
    """Summarize the rows over a grid of two numeric columns.

    An axis with few different values gets one cell per value, and any other
    axis is divided into cells of the same width.

    Parameters
    ----------
    frame : pd.DataFrame
        Rows without missing values.
    x, y : str
        Columns of the axes.
    value : Optional[str]
        Column to average in each cell, or None to count the rows.
    cells : Optional[int]
        Cells per axis, or None to choose them from the number of rows.

    Returns
    -------
    Tuple[np.ndarray, np.ndarray, np.ndarray]
        Centers of the cells of each axis, and one summary per cell with a row
        per ``y``. The average of a cell without rows is NaN.

    Raises
    ------
    ValueError
        If an axis has a single value.
    """
    import numpy as np

    if cells is None:
        cells = int(np.clip(1.5 * np.cbrt(len(frame)), FEWEST_CELLS, MOST_CELLS))
    column, x_centers, width = _axis_cells(frame[x], cells)
    row, y_centers, height = _axis_cells(frame[y], cells)
    place = row * width + column
    counts = np.bincount(place, minlength=width * height).astype(float)
    if value is None:
        return x_centers, y_centers, counts.reshape(height, width)
    totals = np.bincount(place, weights=frame[value], minlength=width * height)
    average = np.divide(
        totals, counts, out=np.full_like(totals, np.nan), where=counts > 0
    )
    return x_centers, y_centers, average.reshape(height, width)
