"""Datetime field type for times the API sends to the browser."""

from datetime import datetime
from typing import Annotated

from pydantic import PlainSerializer


def with_server_offset(value: datetime) -> datetime:
    """Give a stored time the offset of the server's time zone.

    The database stores times as naive server local time. Sending them with
    their offset lets a browser in another time zone show the right local
    time. The offset is the one the server had on that date, so daylight
    saving time is respected. A time that already has a zone is returned
    unchanged.

    Parameters
    ----------
    value : datetime
        A naive server local time, or a time that already has a zone.

    Returns
    -------
    datetime
        The same instant with its time zone.
    """
    if value.tzinfo is None:
        return value.astimezone()
    return value


ServerDatetime = Annotated[
    datetime, PlainSerializer(with_server_offset, return_type=datetime)
]
