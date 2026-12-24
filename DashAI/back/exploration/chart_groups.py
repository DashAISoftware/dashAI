"""Helpers to split a chart by the values of a column."""

from typing import TYPE_CHECKING, Any, List, Tuple

from DashAI.back.types.value_types import Date

if TYPE_CHECKING:
    import pandas as pd

MISSING_NAME = "(missing)"


def group_names(values: "pd.Series", column_type: Any) -> Tuple["pd.Series", List[str]]:
    """Name the group of every row, and put the groups in order.

    Parameters
    ----------
    values : pandas.Series
        The column that splits the chart.
    column_type : Any
        DashAI type of the column, which gives the format of a date.

    Returns
    -------
    Tuple[pandas.Series, List[str]]
        The name of the group of each row, and the names without repeats.
        Numbers and dates go from the lowest to the highest, and other values
        keep the order of the data. Empty values form a group that goes last.
    """
    import pandas as pd

    from DashAI.back.types.date_utils import DEFAULT_DATE_FORMAT, parse_date_column

    empty = values.isna() | values.astype("string").str.strip().eq("").fillna(True)
    filled = values[~empty]
    if pd.api.types.is_float_dtype(filled) and (filled % 1 == 0).all():
        filled = filled.astype("int64")
    texts = filled.astype(str)
    names = pd.Series(MISSING_NAME, index=values.index, dtype=object)
    names[~empty] = texts

    if isinstance(column_type, Date):
        date_format = getattr(column_type, "format", None) or DEFAULT_DATE_FORMAT
        rank = parse_date_column(filled, date_format)
        rank.index = filled.index
    else:
        rank = pd.to_numeric(texts, errors="coerce")
    if not rank.isna().any():
        texts = texts[rank.sort_values(kind="stable").index]
    order = list(dict.fromkeys(texts))
    if empty.any():
        order.append(MISSING_NAME)
    return names, order


def check_group_count(column: str, count: int, most: int, shape: str) -> None:
    """Refuse a column with more values than a chart can show.

    Parameters
    ----------
    column : str
        Name of the column that splits the chart.
    count : int
        How many groups or shapes the chart would draw.
    most : int
        The most it can draw.
    shape : str
        What it draws for each one, in plural, such as ``"panels"``.

    Raises
    ------
    ValueError
        If the count is over the limit.
    """
    if count > most:
        raise ValueError(
            f"The column '{column}' would make {count} {shape}, and this chart can "
            f"show at most {most}. Choose a column with fewer values."
        )
