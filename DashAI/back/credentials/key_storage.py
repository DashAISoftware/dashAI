"""Where the key that encrypts stored credentials is kept.

The key used to live in ``<LOCAL_PATH>/.credentials_key``, next to the
database holding the encrypted tokens, so anyone who could read the data
folder (another user, a backup, a sync service) could decrypt them. It now
lives in the operating system's keyring (macOS Keychain, Windows Credential
Manager, Secret Service on Linux), one entry per data folder.

Resolution order:

1. ``DASHAI_CREDENTIALS_SECRET`` from the environment (servers, Docker).
2. The keyring entry of this data folder. A key file left by an older DashAI
   is moved into the keyring, and deleted only once the keyring returns the
   same key.
3. Where no keyring is available, the key file, as before.
"""

import hashlib
import logging
from pathlib import Path
from typing import Any, Optional, Union

from cryptography.fernet import Fernet

from DashAI.back.credentials.encryptor import load_or_create_key, write_key_file

logger = logging.getLogger(__name__)

KEYRING_SERVICE = "DashAI credentials"

# Passed as ``keyring`` to use the operating system's keyring when it has one.
SYSTEM_KEYRING = "system"


def keyring_entry(local_path: Union[str, Path]) -> str:
    """The keyring entry name of a data folder.

    Each data folder (``--local-path``) encrypts its credentials with its own
    key, so the entry is named after the folder's resolved path.
    """
    resolved = str(Path(local_path).expanduser().resolve())
    return "key-" + hashlib.sha256(resolved.encode()).hexdigest()[:16]


def system_keyring() -> Optional[Any]:
    """The operating system's keyring, or ``None`` when there is none.

    Docker images and Linux machines without a Secret Service have no usable
    backend; keyring then reports its ``fail`` or ``null`` backend.
    """
    try:
        import keyring
        from keyring.backends import fail, null

        backend = keyring.get_keyring()
    except Exception as error:
        logger.info("No keyring available for the credentials key: %s", error)
        return None
    if isinstance(backend, (fail.Keyring, null.Keyring)):
        return None
    return backend


def _store_in_keyring(backend: Any, entry: str, key: bytes) -> bool:
    """Write ``key`` to the keyring and read it back; True if it stuck."""
    try:
        backend.set_password(KEYRING_SERVICE, entry, key.decode())
        return backend.get_password(KEYRING_SERVICE, entry) == key.decode()
    except Exception as error:
        logger.warning("Could not store the credentials key in the keyring: %s", error)
        return False


def _remove_key_file(key_path: Path) -> None:
    try:
        key_path.unlink()
    except OSError as error:
        logger.warning("Could not remove the old key file %s: %s", key_path, error)


def resolve_credentials_key(
    key_path: Path,
    local_path: Union[str, Path],
    env_value: Optional[str] = None,
    keyring: Any = SYSTEM_KEYRING,
) -> bytes:
    """Find, move or create the key that encrypts stored credentials.

    Parameters
    ----------
    key_path : Path
        The key file an older DashAI wrote, also used where there is no
        keyring.
    local_path : str or Path
        The data folder, which names the keyring entry.
    env_value : str, optional
        ``DASHAI_CREDENTIALS_SECRET``, used as is when set.
    keyring : object, optional
        The keyring to use (anything with ``get_password`` and
        ``set_password``), ``SYSTEM_KEYRING`` for the operating system's, or
        ``None`` to use only the key file.

    Returns
    -------
    bytes
        The Fernet key.
    """
    if env_value:
        return env_value.encode()

    backend = system_keyring() if keyring == SYSTEM_KEYRING else keyring
    if backend is None:
        return load_or_create_key(key_path)

    entry = keyring_entry(local_path)
    try:
        stored = backend.get_password(KEYRING_SERVICE, entry)
    except Exception as error:
        logger.warning("Could not read the keyring, using the key file: %s", error)
        return load_or_create_key(key_path)

    if stored:
        key = stored.encode()
        if key_path.exists():
            if key_path.read_bytes().strip() == key:
                _remove_key_file(key_path)
            else:
                logger.warning(
                    "%s holds a different key than the keyring; it was kept. "
                    "Credentials encrypted with it cannot be read.",
                    key_path,
                )
        return key

    if key_path.exists():
        # Move the key an older DashAI wrote into the keyring. The file goes
        # only once the keyring gives the same key back, so a failure never
        # loses the credentials it encrypts.
        key = key_path.read_bytes().strip()
        if _store_in_keyring(backend, entry, key):
            _remove_key_file(key_path)
        return key

    key = Fernet.generate_key()
    if not _store_in_keyring(backend, entry, key):
        write_key_file(key_path, key)
    return key
