import hashlib
import json
from typing import Any, Final

#: Length of the hex token that names a fitted artifact folder.
IDENTITY_TOKEN_LENGTH: Final[int] = 16


def hash_function(content: str | bytes) -> str:
    """Generate a SHA-256 hash for the given content.

    Args:
        content: The content to hash (str or bytes).

    Returns:
        A hex-encoded SHA-256 hash string.

    Raises:
        UnicodeEncodeError: If a str content cannot be encoded as UTF-8.
    """
    if isinstance(content, str):
        content = content.encode("utf-8")
    return hashlib.sha256(content).hexdigest()


def require_bool(value: Any, name: str) -> bool:
    """Return *value* when it is a real ``bool``; never coerce it.

    Pydantic would accept ``"false"``, ``0`` or ``None`` and silently turn a
    switch off, so the schema validators use this instead.

    Args:
        value: The raw value to check.
        name: Parameter name used in the error message.

    Returns:
        The unchanged value.

    Raises:
        ValueError: If *value* is not a ``bool``.
    """
    if not isinstance(value, bool):
        raise ValueError(
            f"'{name}' must be a boolean, got {type(value).__name__} {value!r}."
        )
    return value


def require_int(
    value: Any,
    name: str,
    *,
    minimum: int,
    maximum: int | None = None,
    error: type[Exception] = ValueError,
) -> int:
    """Return *value* when it is a real ``int`` within bounds; never coerce it.

    ``True`` would otherwise count as ``1``, ``3.0`` would be truncated and
    ``"3"`` parsed. The bounds are inclusive and ``maximum`` is optional.

    Args:
        value: The raw value to check.
        name: Parameter name used in the error message.
        minimum: Smallest accepted integer.
        maximum: Largest accepted integer, or ``None`` for no upper bound.
        error: Exception class raised on a failed check. Defaults to
            ``ValueError``, so pydantic validators surface it as a validation
            error.

    Returns:
        The unchanged value.

    Raises:
        Exception: *error* when *value* is not a non-boolean ``int`` or lies
            outside the bounds.
    """
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or value < minimum
        or (maximum is not None and value > maximum)
    ):
        bounds = (
            f">= {minimum}" if maximum is None else f"between {minimum} and {maximum}"
        )
        raise error(
            f"'{name}' must be an integer {bounds}, got "
            f"{type(value).__name__} {value!r}."
        )
    return value


def identity_token(payload: dict[str, Any]) -> str:
    """Return the short, deterministic identity token of an artifact payload.

    The payload is serialized with sorted keys, so the same content always
    yields the same token regardless of the insertion order of its keys.

    Args:
        payload: The JSON-serializable fields that identify the artifact.

    Returns:
        The first :data:`IDENTITY_TOKEN_LENGTH` hex characters of the payload's
        SHA-256.
    """
    return hash_function(json.dumps(payload, sort_keys=True))[:IDENTITY_TOKEN_LENGTH]
