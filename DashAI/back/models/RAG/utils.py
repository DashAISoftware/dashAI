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
