import json
import re
from typing import Any, Dict, Final, List, Optional

from DashAI.back.types.categorical import Categorical
from DashAI.back.types.dashai_data_type import DashAIDataType
from DashAI.back.types.date_utils import DEFAULT_DATE_FORMAT
from DashAI.back.types.value_types import (
    Binary,
    DashAIValue,
    Date,
    Decimal,
    Duration,
    Float,
    Integer,
    Text,
    Time,
    Timestamp,
)

# Dtypes that cannot be treated as numeric. Shared default for components
# (explorers, converters) that accept the Categorical semantic type but only
# when it is numerically encoded (an empty dtype means the dtype is unknown).
NON_NUMERIC_DTYPES: Final[List[str]] = ["string", "bool", ""]


def _get_dtype_arrow_map() -> Dict[str, Any]:
    """Create dtype to pyarrow DataType mapping lazily."""
    import pyarrow as pa  # local import

    return {
        "int8": pa.int8(),
        "int16": pa.int16(),
        "int32": pa.int32(),
        "int64": pa.int64(),
        "uint8": pa.uint8(),
        "uint16": pa.uint16(),
        "uint32": pa.uint32(),
        "uint64": pa.uint64(),
        "float16": pa.float16(),
        "float32": pa.float32(),
        "float64": pa.float64(),
        "string": pa.string(),
        "large_string": pa.large_string(),
        "bool": pa.bool_(),
        "time32(s)": pa.time32("s"),
        "time32(ms)": pa.time32("ms"),
        "time64(us)": pa.time64("us"),
        "time64(ns)": pa.time64("ns"),
        "timestamp(s)": pa.timestamp("s"),
        "timestamp(ms)": pa.timestamp("ms"),
        "timestamp(us)": pa.timestamp("us"),
        "timestamp(ns)": pa.timestamp("ns"),
        "duration(s)": pa.duration("s"),
        "duration(ms)": pa.duration("ms"),
        "duration(us)": pa.duration("us"),
        "duration(ns)": pa.duration("ns"),
        "date32": pa.date32(),
        "date64": pa.date64(),
        "decimal128(8, 0)": pa.decimal128(8, 0),
        "decimal128(16, 0)": pa.decimal128(16, 0),
        "decimal256(38, 0)": pa.decimal256(38, 0),
        "decimal256(38, 10)": pa.decimal256(38, 10),
        "binary": pa.binary(),
        "large_binary": pa.large_binary(),
    }


_UNIT_DTYPE: Final = re.compile(
    r"^(time32|time64|timestamp|duration)[\[(](s|ms|us|ns)(?:, ?tz=(.+?))?[\])]$"
)
_DECIMAL_DTYPE: Final = re.compile(r"^(decimal128|decimal256)\((\d+), ?(-?\d+)\)$")
_ARROW_NAMES: Final[Dict[str, str]] = {
    "date32[day]": "date32",
    "date64[ms]": "date64",
    "halffloat": "float16",
    "float": "float32",
    "double": "float64",
}


PTYPE_TO_DASHAI = {
    "integer": {"type": "Integer", "dtype": "int64"},
    "float": {"type": "Float", "dtype": "float64"},
    "string": {"type": "Text", "dtype": "string", "encoding": "utf-8"},
    # For simplicity, we use categorical for booleans.
    "boolean": {"type": "Categorical", "dtype": "string"},
    "categorical": {"type": "Categorical", "dtype": "string"},
    # The dtype is a placeholder. The real strptime format is detected from the
    # column in DashAIPtype.infer_types, because the ptype label names the
    # component ordering but not the separator.
    "date-iso-8601": {"type": "Date", "dtype": "%Y-%m-%d"},
    "date-eu": {"type": "Date", "dtype": "%Y-%m-%d"},
    # No format can be inferred for the rest, and guessing one would corrupt
    # data silently, so they stay Text.
    "date-non-std": {"type": "Text", "dtype": "string", "encoding": "utf-8"},
    "date-non-std-subtype": {"type": "Text", "dtype": "string", "encoding": "utf-8"},
    "time": {"type": "Text", "dtype": "string", "encoding": "utf-8"},
    "float_comma": {"type": "Float", "dtype": "float64"},
}

value_types = [
    "Integer",
    "Float",
    "Text",
    "Boolean",
    # "Time",
    # "Timestamp",
    # "Duration",
    # "Date",
    "Decimal",
    "Binary",
]


def arrow_to_dashai_types(arrow_type, format: str = None) -> DashAIValue:
    """Convert an Arrow type to a DashAI value."""
    import pyarrow as pa  # local import

    if format is not None:
        if arrow_type == "Date":
            return Date(arrow_type=pa.string(), format=format)
        elif arrow_type == "Time":
            return Time(arrow_type=pa.string(), format=format)
        elif arrow_type == "Timestamp":
            return Timestamp(arrow_type=pa.string(), format=format)
    else:
        if pa.types.is_integer(arrow_type):
            return Integer(arrow_type)
        elif pa.types.is_floating(arrow_type):
            return Float(arrow_type)
        elif pa.types.is_string(arrow_type) or pa.types.is_large_string(arrow_type):
            return Text(arrow_type)
        elif pa.types.is_boolean(arrow_type):
            return Categorical(values=["True", "False"])
        elif pa.types.is_dictionary(arrow_type):
            # Dictionary types (often produced by categorical columns in pandas)
            # don't carry the actual category values at the schema level, so
            # we return a Categorical placeholder with an empty categories list.
            return Categorical(values=[])
        elif pa.types.is_timestamp(arrow_type):
            return Timestamp(arrow_type)
        elif pa.types.is_date(arrow_type):
            return Date(arrow_type)
        elif pa.types.is_time(arrow_type):
            return Time(arrow_type)
        elif pa.types.is_duration(arrow_type):
            return Duration(arrow_type)
        elif pa.types.is_decimal(arrow_type):
            return Decimal(arrow_type)
        elif pa.types.is_binary(arrow_type) or pa.types.is_large_binary(arrow_type):
            return Binary(arrow_type)

    # Fallback: if we couldn't map the type explicitly, treat it as text/string
    # to avoid returning None and causing AttributeError in callers.
    return Text(pa.string())


def arrow_to_dashai_schema(arrow_tbl):
    """Iterates arrow table and asigns corresponding DashAI value type."""
    schema = {}
    for field in arrow_tbl.schema:
        column_name = field.name
        column_type = field.type
        schema[column_name] = arrow_to_dashai_types(column_type).to_string()
    return schema


def to_arrow_types(dashai_type) -> Any:
    """Convert a DashAI dtype to an Arrow type lazily.

    Reads both the names of the dtype map, such as ``"time32(s)"``, and the
    ones Arrow itself writes, such as ``"time32[s]"``,
    ``"timestamp[us, tz=UTC]"`` or ``"decimal128(12, 2)"``.

    Parameters
    ----------
    dashai_type : str or None
        The dtype name.

    Returns
    -------
    pyarrow.DataType or None
        The Arrow type, or None when the name is not the one of a type.
    """
    import pyarrow as pa  # local import

    if not isinstance(dashai_type, str):
        return None
    name = _ARROW_NAMES.get(dashai_type, dashai_type)
    known = _get_dtype_arrow_map().get(name)
    if known is not None:
        return known

    try:
        match = _UNIT_DTYPE.match(name)
        if match is not None:
            kind, unit, zone = match.groups()
            if zone is None:
                return getattr(pa, kind)(unit)
            return pa.timestamp(unit, zone) if kind == "timestamp" else None
        match = _DECIMAL_DTYPE.match(name)
        if match is not None:
            kind, precision, scale = match.groups()
            return getattr(pa, kind)(int(precision), int(scale))
    except ValueError:
        return None
    return None


def is_native_temporal(arrow_type: Any) -> bool:
    """Check whether an Arrow type is a date, a time or a timestamp.

    Parameters
    ----------
    arrow_type : pyarrow.DataType or None
        The type to check.

    Returns
    -------
    bool
        True when values of the type are dates or times, not text.
    """
    import pyarrow as pa  # local import

    return arrow_type is not None and (
        pa.types.is_date(arrow_type)
        or pa.types.is_time(arrow_type)
        or pa.types.is_timestamp(arrow_type)
    )


def save_types_in_arrow_metadata(pa_table: Any, datatypes: Dict[str, Dict]) -> Any:
    """
    Save DashAI types in Arrow metadata.
    This doesn't modify the Arrow schema, but adds metadata to the table.

    Parameters:
    ----------
    pa_table : pa.Table
        The Arrow table to which the metadata will be added.
    types : dict[str, DashAIValue]
        A dictionary mapping column names to DashAIValue types.
    Returns:
    -------
    pa.Table
        The Arrow table with updated metadata containing DashAI types.

    """

    # We serialize the data
    metadata_serialized = json.dumps(datatypes).encode("utf-8")

    # We obtain the current metadata
    metadata = pa_table.schema.metadata or {}

    # We add the serialized metadata to the Arrow table
    new_metadata = dict(metadata)
    new_metadata[b"dashai_types"] = metadata_serialized
    return pa_table.replace_schema_metadata(new_metadata)


def _restore_type(info: Dict[str, Any], stored_type: Any) -> Optional[DashAIDataType]:
    """Rebuild the type of one column from what the metadata says of it.

    Parameters
    ----------
    info : dict
        The dict the type wrote with ``to_string``.
    stored_type : pyarrow.DataType or None
        The Arrow type of the column in the same table, used when the dtype
        in ``info`` cannot be read.

    Returns
    -------
    DashAIDataType or None
        The type, or None when neither source names one.
    """
    import pyarrow as pa  # local import

    _type = info.get("type")
    if _type == "Categorical":
        return Categorical(
            values=info.get("categories", []),
            encoding=info.get("encoding"),
            converted=info.get("converted", False),
            dtype=info.get("dtype", "string"),
            encoder=info.get("encoder", "one_hot"),
        )
    if _type == "Image":
        from DashAI.back.types.dashai_image import DashAIImage

        return DashAIImage(dtype=info.get("dtype", "struct"))

    arrow_type = to_arrow_types(info.get("dtype")) or stored_type
    if _type in ("Date", "Time", "Timestamp") and not is_native_temporal(arrow_type):
        # Stored as text plus a strptime format, so the dtype is "string" and
        # the layout lives in "format". Going by the dtype alone would rebuild
        # the column as Text and drop the format.
        _format = info.get("format")
        if _type == "Date":
            return Date(arrow_type=pa.string(), format=_format or DEFAULT_DATE_FORMAT)
        rebuilt = Time if _type == "Time" else Timestamp
        return rebuilt(arrow_type=pa.string(), format=_format)

    return None if arrow_type is None else arrow_to_dashai_types(arrow_type)


def get_types_from_arrow_metadata(
    pa_table: Any,
) -> Dict[str, DashAIDataType]:
    """
    Get DashAI types from Arrow metadata.

    Parameters:
    ----------
    pa_table : pa.Table
        The Arrow table from which the metadata will be extracted.

    Returns:
    -------
    dict[str, DashAIDataType]
        A dictionary mapping column names to DashAIDataType types.

    Raises:
    ------
    ValueError
        If the metadata does not contain DashAI types.
    """
    from pyarrow.lib import Schema

    schema = pa_table if isinstance(pa_table, Schema) else pa_table.schema
    metadata = schema.metadata or {}
    types_serialized = metadata.get(b"dashai_types", b"{}").decode("utf-8")

    dashai_types = {}
    for column, info in json.loads(types_serialized).items():
        index = schema.get_field_index(column)
        stored_type = schema.field(index).type if index >= 0 else None
        restored = _restore_type(info, stored_type)
        if restored is not None:
            dashai_types[column] = restored
    return dashai_types


# Both Date and Time conversion functions are in the case
# if DashAI decides to use pyarrow dates and times instead of strings.
# Both should be modified accordingly to function properly.


# This function should be improved to detect complex situations
# Like "1.234,56" or "1,234.56"
# So it doesn't overwrite already good floats
def comma_float_to_float(array: Any) -> Any:
    """Convert a PyArrow array of numeric strings to a PyArrow float64 array.

    Strings may use either "." or "," as decimal separator. Empty and
    whitespace only entries are treated as missing values, since delimited files
    commonly use them to represent an absent number.

    Parameters
    ----------
    array : pa.Array or pa.ChunkedArray
        The array to convert. Floating arrays are returned unchanged.

    Returns
    -------
    pa.Array or pa.ChunkedArray
        A float64 array with the converted values.

    Raises
    ------
    ValueError
        If the array holds values that cannot be read as floats.
    """
    import pandas as pd  # local import
    import pyarrow as pa  # local import

    if pa.types.is_floating(array.type):
        return array

    if not (pa.types.is_string(array.type) or pa.types.is_large_string(array.type)):
        try:
            return array.cast(pa.float64())
        except pa.ArrowInvalid as e:
            raise ValueError(
                f"Unable to convert values of type {array.type} to float: {e}"
            ) from e

    values = array.to_pandas().str.strip().str.replace(",", ".", regex=False)
    values = values.mask(values == "")
    converted = pd.to_numeric(values, errors="coerce")

    unconvertible = values.notna() & converted.isna()
    if unconvertible.any():
        sample = ", ".join(repr(value) for value in values[unconvertible].unique()[:3])
        raise ValueError(f"Unable to convert values to float: {sample}")

    return pa.array(converted.astype(float), type=pa.float64())
