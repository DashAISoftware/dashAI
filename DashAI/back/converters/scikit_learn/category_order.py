"""The order of the categories that a user writes for the Ordinal Encoder."""

import re
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple

if TYPE_CHECKING:
    import pandas as pd

AUTO = "auto"

_OUTSIDE_QUOTES = r'(?=(?:[^"]*"[^"]*")*[^"]*$)'


def _split(text: str, mark: str, maxsplit: int = 0) -> List[str]:
    """Split a text by a mark, except inside double quotes."""
    return re.split(mark + _OUTSIDE_QUOTES, text, maxsplit=maxsplit)


def _unquoted(text: str) -> str:
    """Return a name or a category without the spaces and quotes around it."""
    text = text.strip()
    if len(text) > 1 and text[0] == text[-1] == '"':
        return text[1:-1].replace('""', '"')
    return text


def _entries(text: str) -> List[Tuple[Optional[str], List[str]]]:
    """Split the text into the orders it holds.

    Parameters
    ----------
    text : str
        What the user wrote, such as ``size: small, large; grade: low, high``.

    Returns
    -------
    List[Tuple[Optional[str], List[str]]]
        The column each order is for, or None when the text names none, and
        its categories from the lowest to the highest.
    """
    entries = []
    for entry in _split(text, ";"):
        if not entry.strip():
            continue
        *name, values = _split(entry, ":", maxsplit=1)
        entries.append(
            (
                _unquoted(name[0]) if name else None,
                [_unquoted(value) for value in _split(values, ",") if value.strip()],
            )
        )
    return entries


def _as_category(text: str, known: List[Any]) -> Any:
    """Return the value of the column that a written category stands for."""
    for value in known:
        if str(value) == text:
            return value
    try:
        number = float(text)
    except ValueError:
        return text
    return next((value for value in known if value == number), text)


def _quoted(values: List[Any]) -> str:
    """Write categories the way a user can paste them into the form."""
    return ", ".join(
        '"' + text.replace('"', '""') + '"'
        if not text or text != text.strip() or re.search('[",:;]', text)
        else text
        for text in map(str, values)
    )


def _checked_order(column: str, values: List[str], known: List[Any]) -> List[Any]:
    """Return the order of one column, after comparing it with its categories.

    Parameters
    ----------
    column : str
        The name of the column.
    values : List[str]
        The categories the user wrote, from the lowest to the highest.
    known : List[Any]
        The categories the column has.

    Returns
    -------
    List[Any]
        The categories in the order of the user. It may hold some that the
        column does not have.

    Raises
    ------
    ValueError
        If a category is written twice, or one of the column is not written.
    """
    order = [_as_category(value, known) for value in values]
    repeated = sorted({str(value) for value in order if order.count(value) > 1})
    if repeated:
        raise ValueError(
            f"The order of the categories of the column '{column}' repeats: "
            f"{_quoted(repeated)}. Write each category once."
        )
    absent = [value for value in known if value not in order]
    if absent:
        raise ValueError(
            f"The order of the categories of the column '{column}' leaves out: "
            f"{_quoted(absent)}. You wrote: {_quoted(order)}. Write all the "
            "categories of the column, with the same spelling, or write "
            f"{AUTO} for the alphabetical order."
        )
    return order


def custom_orders(text: str, frame: "pd.DataFrame") -> Dict[str, List[Any]]:
    """Read the order of the categories that a user wrote.

    One order without a column name applies to every column. Several orders are
    separated by semicolons, and each one starts with the name of its column
    and a colon. Double quotes protect a name or a category that contains a
    comma, a colon or a semicolon.

    Parameters
    ----------
    text : str
        What the user wrote: ``auto``, ``small, medium, large`` or
        ``size: small, medium, large; grade: low, high``.
    frame : pandas.DataFrame
        The columns to encode.

    Returns
    -------
    Dict[str, List[Any]]
        The categories of each column with an order, from the lowest to the
        highest. A column that is not here takes the alphabetical order.

    Raises
    ------
    ValueError
        If the text names a column that is not being encoded, gives a column
        two orders, mixes orders with and without a column name, or does not
        list the categories of a column as they are.
    """
    if text.strip().lower() in ("", AUTO):
        return {}

    entries = _entries(text)
    names = [name for name, _ in entries]
    if None in names and len(entries) > 1:
        raise ValueError(
            "To order the categories of several columns, start each order with "
            "the name of its column and a colon, and separate the orders with "
            "semicolons. For example: size: small, large; grade: low, high"
        )
    unknown = [name for name in names if name is not None and name not in frame]
    if unknown:
        raise ValueError(
            f"The order of the categories names '{unknown[0]}', which is not one "
            f"of the selected columns: {', '.join(map(str, frame.columns))}. Write "
            "a category that contains a colon in double quotes."
        )
    repeated = [name for name in names if names.count(name) > 1]
    if repeated:
        raise ValueError(
            f"The column '{repeated[0]}' has more than one order of categories."
        )

    if None in names:
        orders = dict.fromkeys(frame.columns, entries[0][1])
    else:
        orders = dict(entries)
    return {
        name: _checked_order(name, values, sorted_categories(frame[name]))
        for name, values in orders.items()
    }


def sorted_categories(column: "pd.Series") -> List[Any]:
    """Return the values of a column in alphabetical order, without repeats."""
    return sorted(column.dropna().unique().tolist())
