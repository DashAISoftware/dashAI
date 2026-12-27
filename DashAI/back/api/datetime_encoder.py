"""Send naive server times with the server's UTC offset.

The database stores naive server local times. Sent as they are, a browser in
another zone reads them as its own local time, so every naive datetime that
leaves the API through FastAPI's ``jsonable_encoder`` gets the offset the
server's zone had on that date. Aware datetimes and strings are left alone.
"""

from datetime import datetime, timezone
from typing import Any

from fastapi.encoders import ENCODERS_BY_TYPE


def with_server_offset(value: datetime) -> datetime:
    """Label a naive server local time with the server's offset for that date.

    Parameters
    ----------
    value : datetime
        A naive server local time, or an aware time.

    Returns
    -------
    datetime
        The same instant as an aware datetime. An aware value, or a naive one
        the platform cannot place in the local zone, is returned unchanged.
    """
    if value.tzinfo is not None:
        return value
    try:
        return value.astimezone()
    except (OverflowError, OSError, ValueError):
        return value


def encode_datetime(value: datetime) -> str:
    """Return a datetime as ISO 8601 with the server's offset when naive.

    Parameters
    ----------
    value : datetime
        The datetime to encode.

    Returns
    -------
    str
        The ISO 8601 text of ``with_server_offset(value)``.
    """
    return with_server_offset(value).isoformat()


def as_utc(value: Any) -> Any:
    """Label a naive datetime stored in UTC as UTC.

    The ``loaded_model`` table stores naive UTC instead of naive local time;
    marking its values keeps ``encode_datetime`` from giving them the server's
    offset.

    Parameters
    ----------
    value : Any
        Any value.

    Returns
    -------
    Any
        A naive datetime as an aware UTC datetime, any other value unchanged.
    """
    if isinstance(value, datetime) and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def install_datetime_encoder() -> None:
    """Make ``jsonable_encoder`` encode datetimes with ``encode_datetime``.

    Only the exact ``datetime`` type is replaced, so subclasses such as pandas
    ``Timestamp`` keep FastAPI's default encoder.
    """
    ENCODERS_BY_TYPE[datetime] = encode_datetime
