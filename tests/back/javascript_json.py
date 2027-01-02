"""What a JSON payload looks like after a browser parsed it and sent it back."""

import json
from typing import Any


def through_javascript(payload: Any) -> Any:
    """Return ``JSON.parse(JSON.stringify(...))`` of a payload, as Python reads it.

    JavaScript has one number type, so it writes the decimal ``1.0`` as ``1``
    and Python reads it back as an integer.
    """
    return _whole_numbers_as_integers(json.loads(json.dumps(payload)))


def _whole_numbers_as_integers(value: Any) -> Any:
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, dict):
        return {key: _whole_numbers_as_integers(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_whole_numbers_as_integers(item) for item in value]
    return value
