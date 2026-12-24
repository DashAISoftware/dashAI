"""Exact text for column values that JSON and CSV cannot hold as they are.

Dates, times, durations and exact decimals have no JSON counterpart, and the
defaults that stand in for one change the value: a float drops decimal digits
and an encoder may add the offset of the server to a time that has none. This
module writes them as text from the Arrow values, in one place, so a table, a
filter and an export all show the same thing.
"""

import re
from decimal import Decimal, InvalidOperation
from typing import TYPE_CHECKING, Any, Final, List, Optional

if TYPE_CHECKING:
    import pandas as pd
    import pyarrow as pa

_UNITS: Final[List[str]] = ["s", "ms", "us", "ns"]
_UNIT_DIGITS: Final[dict] = {"s": 0, "ms": 3, "us": 6, "ns": 9}
_BINARY_PREVIEW_BYTES: Final[int] = 16
_CLOCK = re.compile(r"^(-?)(\d+):([0-5]\d)(?::([0-5]\d)(?:\.(\d{1,9}))?)?$")


def has_text_form(arrow_type: "pa.DataType") -> bool:
    """Check whether values of an Arrow type are shown as text by this module.

    Parameters
    ----------
    arrow_type : pyarrow.DataType
        The type of a column.

    Returns
    -------
    bool
        True for dates, times, timestamps, durations and decimals.
    """
    import pyarrow as pa  # local import

    return pa.types.is_temporal(arrow_type) or pa.types.is_decimal(arrow_type)


def is_binary(arrow_type: "pa.DataType") -> bool:
    """Check whether an Arrow type holds raw bytes.

    Parameters
    ----------
    arrow_type : pyarrow.DataType
        The type of a column.

    Returns
    -------
    bool
        True for binary, large binary and fixed size binary.
    """
    import pyarrow as pa  # local import

    return (
        pa.types.is_binary(arrow_type)
        or pa.types.is_large_binary(arrow_type)
        or pa.types.is_fixed_size_binary(arrow_type)
    )


def _type_with_unit(arrow_type: "pa.DataType", unit: str) -> "pa.DataType":
    """Return a time or timestamp type like ``arrow_type`` with another unit."""
    import pyarrow as pa  # local import

    if pa.types.is_timestamp(arrow_type):
        return pa.timestamp(unit, arrow_type.tz)
    return pa.time32(unit) if unit in ("s", "ms") else pa.time64(unit)


def _coarsest_unit(column: Any) -> str:
    """Find the coarsest unit that holds every value of a column exactly."""
    import pyarrow as pa  # local import

    own_unit = column.type.unit
    for unit in _UNITS[: _UNITS.index(own_unit)]:
        try:
            column.cast(_type_with_unit(column.type, unit))
        except pa.ArrowInvalid:
            continue
        return unit
    return own_unit


def _holds_plain_dates(column: Any) -> bool:
    """Check that no value of a timestamp column without zone has a time."""
    import pyarrow as pa  # local import
    import pyarrow.compute as pc  # local import

    if column.type.tz is not None or column.null_count == len(column):
        return False
    midnight = column.cast(pa.date32()).cast(column.type)
    return bool(pc.all(pc.equal(column, midnight)).as_py())


def _offset_text(seconds: int) -> str:
    """Write a UTC offset, such as ``-03:00``."""
    sign = "-" if seconds < 0 else "+"
    hours, rest = divmod(abs(seconds), 3600)
    minutes, left = divmod(rest, 60)
    text = f"{sign}{hours:02d}:{minutes:02d}"
    return f"{text}:{left:02d}" if left else text


def _zoned_text(column: Any, unit: str) -> Any:
    """Write timestamps with a zone as their local time and UTC offset."""
    import pyarrow as pa  # local import
    import pyarrow.compute as pc  # local import

    exact = column.cast(pa.timestamp(unit, column.type.tz))
    aware = exact.to_pandas()
    local = aware.dt.tz_localize(None)
    offsets = local - aware.dt.tz_convert("UTC").dt.tz_localize(None)
    seconds = offsets.dt.total_seconds()
    names = {value: _offset_text(int(value)) for value in seconds.dropna().unique()}
    return pc.binary_join_element_wise(
        pa.array(local, type=pa.timestamp(unit)).cast(pa.string()),
        pa.array(seconds.map(names), type=pa.string(), from_pandas=True),
        "",
    )


def _duration_text(value: Optional[int], digits: int) -> Optional[str]:
    """Write a duration counted in ``10 ** -digits`` seconds as hours."""
    if value is None:
        return None
    whole, fraction = divmod(abs(value), 10**digits)
    minutes, seconds = divmod(whole, 60)
    hours, minutes = divmod(minutes, 60)
    text = f"{'-' if value < 0 else ''}{hours:02d}:{minutes:02d}:{seconds:02d}"
    decimals = f"{fraction:0{digits}d}".rstrip("0") if digits else ""
    return f"{text}.{decimals}" if decimals else text


def moment_text(value: Any, plain_dates: bool = False) -> Any:
    """Write a single date, time or duration as text.

    Parameters
    ----------
    value : Any
        Any value.
    plain_dates : bool, optional
        Leave the time out at midnight, for a column that only holds dates.
        Defaults to False.

    Returns
    -------
    Any
        The text of a date, time, timestamp or duration, None for a missing
        one, and any other value unchanged.
    """
    import datetime  # local import

    import pandas as pd  # local import

    if value is pd.NaT:
        return None
    if isinstance(value, datetime.timedelta):
        return _duration_text(pd.Timedelta(value).as_unit("ns").value, 9)
    if isinstance(value, datetime.datetime):
        text = value.isoformat(sep=" ")
        return text.removesuffix(" 00:00:00") if plain_dates else text
    if isinstance(value, (datetime.date, datetime.time)):
        return value.isoformat()
    return value


def text_values(column: Any, reference: Any = None) -> Any:
    """Write every value of a column as exact text.

    Nothing is rounded, moved to another zone or given a time it does not
    have. Fractions of a second are left out when no value of the column has
    them, and so is the time when every value is a plain date.

    Parameters
    ----------
    column : pyarrow.Array or pyarrow.ChunkedArray
        A column whose type passes ``has_text_form``.
    reference : pyarrow.Array or pyarrow.ChunkedArray, optional
        The whole column when ``column`` is only some of its rows, so every
        part is written with the same precision. Defaults to ``column``.

    Returns
    -------
    pyarrow.Array or pyarrow.ChunkedArray
        The text of each value. Missing values stay null.
    """
    import pyarrow as pa  # local import
    import pyarrow.compute as pc  # local import

    arrow_type = column.type
    reference = column if reference is None else reference

    if pa.types.is_decimal(arrow_type):
        text = column.cast(pa.string())
        if pc.any(pc.match_substring(text, "E")).as_py():
            return pa.array(
                [None if v is None else format(v, "f") for v in column.to_pylist()],
                type=pa.string(),
            )
        return text

    if pa.types.is_date(arrow_type):
        return column.cast(pa.date32()).cast(pa.string())

    if pa.types.is_duration(arrow_type):
        digits = _UNIT_DIGITS[arrow_type.unit]
        return pa.array(
            [
                _duration_text(value, digits)
                for value in column.cast(pa.int64()).to_pylist()
            ],
            type=pa.string(),
        )

    if pa.types.is_timestamp(arrow_type) and _holds_plain_dates(reference):
        return column.cast(pa.date32()).cast(pa.string())

    unit = _coarsest_unit(reference)
    if pa.types.is_timestamp(arrow_type) and arrow_type.tz is not None:
        return _zoned_text(column, unit)
    return column.cast(_type_with_unit(arrow_type, unit)).cast(pa.string())


def with_text_values(table: "pa.Table", reference: "pa.Table" = None) -> "pa.Table":
    """Replace the columns JSON cannot hold with their exact text.

    Parameters
    ----------
    table : pyarrow.Table
        The rows to write.
    reference : pyarrow.Table, optional
        The table ``table`` was taken from. Defaults to ``table``.

    Returns
    -------
    pyarrow.Table
        The same rows and column order, with text in place of dates, times,
        durations and decimals. Other columns are left alone.
    """
    reference = table if reference is None else reference
    for index, field in enumerate(table.schema):
        if has_text_form(field.type):
            text = text_values(table.column(index), reference.column(field.name))
            table = table.set_column(index, field.name, text)
    return table


def frame_with_text_values(
    frame: "pd.DataFrame", table: "pa.Table" = None
) -> "pd.DataFrame":
    """Replace the columns of a frame that JSON cannot hold with their text.

    Parameters
    ----------
    frame : pandas.DataFrame
        The rows to write.
    table : pyarrow.Table, optional
        The same rows as an Arrow table, when the caller already has one.

    Returns
    -------
    pandas.DataFrame
        A frame with text in place of dates, times, durations and decimals.
        ``frame`` itself is not changed.
    """
    import pyarrow as pa  # local import

    if table is None:
        table = pa.Table.from_pandas(frame, preserve_index=False)
    texts = {
        field.name: text_values(table.column(field.name)).to_pylist()
        for field in table.schema
        if field.name in frame.columns and has_text_form(field.type)
    }
    return frame.assign(**texts) if texts else frame


def binary_text(value: Optional[bytes], limit: Optional[int] = None) -> Optional[str]:
    """Write raw bytes as hexadecimal text.

    Parameters
    ----------
    value : bytes or None
        The bytes to write.
    limit : int, optional
        How many bytes to write before cutting the text with an ellipsis.
        Defaults to every byte.

    Returns
    -------
    str or None
        Text such as ``0x6162``, or None for a missing value.
    """
    if value is None:
        return None
    if limit is not None and len(value) > limit:
        return f"0x{value[:limit].hex()}…"
    return f"0x{value.hex()}"


def binary_preview(value: Optional[bytes]) -> Optional[str]:
    """Write the start of a binary value, short enough for a table cell.

    Parameters
    ----------
    value : bytes or None
        The bytes to write.

    Returns
    -------
    str or None
        The first bytes as hexadecimal text, or None for a missing value.
    """
    return binary_text(value, _BINARY_PREVIEW_BYTES)


def parse_text_value(text: Any, arrow_type: "pa.DataType") -> Optional["pa.Scalar"]:
    """Read a typed value, such as one written in a filter, for comparing.

    Parameters
    ----------
    text : Any
        The value as the user wrote it.
    arrow_type : pyarrow.DataType
        A type that passes ``has_text_form``.

    Returns
    -------
    pyarrow.Scalar or None
        The value, or None when the text is not a value of that kind. A time
        without an offset is read in the zone of the column.
    """
    import pandas as pd  # local import
    import pyarrow as pa  # local import

    text = str(text).strip()
    try:
        if pa.types.is_decimal(arrow_type):
            number = Decimal(text)
            return pa.scalar(number) if number.is_finite() else None
        if pa.types.is_duration(arrow_type) or pa.types.is_time(arrow_type):
            match = _CLOCK.match(text)
            if match is None:
                return None
            sign, hours, minutes, seconds, fraction = match.groups()
            whole = int(hours) * 3600 + int(minutes) * 60 + int(seconds or 0)
            nanoseconds = whole * 10**9 + int((fraction or "").ljust(9, "0"))
            if pa.types.is_duration(arrow_type):
                nanoseconds = -nanoseconds if sign else nanoseconds
                return pa.scalar(nanoseconds, pa.duration("ns"))
            if sign or whole >= 24 * 3600:
                return None
            return pa.scalar(nanoseconds, pa.int64()).cast(pa.time64("ns"))
        moment = pd.Timestamp(text)
        if moment is pd.NaT:
            return None
        zone = getattr(arrow_type, "tz", None)
        if zone is None:
            return pa.scalar(moment.tz_localize(None))
        if moment.tzinfo is None:
            moment = moment.tz_localize(zone)
        return pa.scalar(moment.tz_convert(zone))
    except (ValueError, TypeError, InvalidOperation, pa.ArrowException):
        return None


def compare_values(column: Any, operator: str, text: Any) -> Any:
    """Compare every value of a column with one written as text.

    Parameters
    ----------
    column : pyarrow.Array or pyarrow.ChunkedArray
        A column whose type passes ``has_text_form``.
    operator : str
        A comparison of ``pyarrow.compute``: ``equal``, ``less``,
        ``less_equal``, ``greater`` or ``greater_equal``.
    text : Any
        The value to compare with, as the user wrote it.

    Returns
    -------
    pyarrow.Array or pyarrow.ChunkedArray
        True where the comparison holds. All False when the text is not a
        value of the column's kind.
    """
    import operator as python_operators  # local import

    import pyarrow as pa  # local import
    import pyarrow.compute as pc  # local import

    value = parse_text_value(text, column.type)
    if value is None:
        return pa.array([False] * len(column), type=pa.bool_())
    try:
        return getattr(pc, operator)(column, value)
    except pa.ArrowInvalid:
        names = {
            "equal": "eq",
            "less": "lt",
            "less_equal": "le",
            "greater": "gt",
            "greater_equal": "ge",
        }
        compare = getattr(python_operators, names[operator])
        other = value.as_py()
        return pa.array(
            [None if v is None else compare(v, other) for v in column.to_pylist()],
            type=pa.bool_(),
        )
