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

The entry is named after an id stored in the data folder, not after the
folder's path, so moving or renaming the folder keeps its key.

A launch that finds no keyring (one that is locked, or a session without
one) falls back to a key file, and credentials entered then are encrypted
with that key. When the keyring is back, that file key is kept as a previous
key: credentials it encrypted still read, and are encrypted again with the
keyring's key as they are read.
"""

import hashlib
import logging
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, List, Optional, Union

from cryptography.fernet import Fernet

from DashAI.back.credentials.encryptor import load_or_create_key, write_key_file

logger = logging.getLogger(__name__)

KEYRING_SERVICE = "DashAI credentials"

# Passed as ``keyring`` to use the operating system's keyring when it has one.
SYSTEM_KEYRING = "system"


KEYRING_ID_FILENAME = ".credentials_keyring_id"


@dataclass
class CredentialKeys:
    """The key that encrypts credentials, and keys that may still decrypt some.

    Attributes
    ----------
    key : bytes
        The Fernet key new credentials are encrypted with.
    previous : list of bytes
        Keys that encrypted credentials still stored: the key file of a launch
        that found no keyring. They are only used to decrypt.
    """

    key: bytes
    previous: List[bytes] = field(default_factory=list)


def _path_entry(local_path: Union[str, Path]) -> str:
    resolved = str(Path(local_path).expanduser().resolve())
    return "key-" + hashlib.sha256(resolved.encode()).hexdigest()[:16]


def keyring_entry(local_path: Union[str, Path]) -> str:
    """The keyring entry name of a data folder.

    Each data folder (``--local-path``) encrypts its credentials with its own
    key. The entry is named after a random id kept in the folder, created the
    first time, so the folder can be moved or renamed and keep its key. A
    folder where the id cannot be read or written is named after its path.
    """
    id_path = Path(local_path).expanduser() / KEYRING_ID_FILENAME
    try:
        folder_id = id_path.read_text().strip()
        if not folder_id:
            raise FileNotFoundError(id_path)
    except FileNotFoundError:
        folder_id = uuid.uuid4().hex
        try:
            id_path.parent.mkdir(parents=True, exist_ok=True)
            id_path.write_text(folder_id)
        except OSError as error:
            logger.warning("Could not write %s: %s", id_path, error)
            return _path_entry(local_path)
    except OSError as error:
        logger.warning("Could not read %s: %s", id_path, error)
        return _path_entry(local_path)
    return "key-" + folder_id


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
    """The key new credentials are encrypted with.

    See :func:`resolve_credential_keys`, of which this is the ``key``.
    """
    return resolve_credential_keys(
        key_path, local_path, env_value=env_value, keyring=keyring
    ).key


def resolve_credential_keys(
    key_path: Path,
    local_path: Union[str, Path],
    env_value: Optional[str] = None,
    keyring: Any = SYSTEM_KEYRING,
) -> CredentialKeys:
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
    CredentialKeys
        The Fernet key, and the previous keys that may still decrypt stored
        credentials.
    """
    if env_value:
        return CredentialKeys(env_value.encode())

    backend = system_keyring() if keyring == SYSTEM_KEYRING else keyring
    if backend is None:
        return CredentialKeys(load_or_create_key(key_path))

    entry = keyring_entry(local_path)
    try:
        stored = backend.get_password(KEYRING_SERVICE, entry)
    except Exception as error:
        logger.warning("Could not read the keyring, using the key file: %s", error)
        return CredentialKeys(load_or_create_key(key_path))

    if stored:
        key = stored.encode()
        if not key_path.exists():
            return CredentialKeys(key)
        file_key = key_path.read_bytes().strip()
        if file_key == key:
            _remove_key_file(key_path)
            return CredentialKeys(key)
        # The key of a launch that found no keyring. Credentials entered then
        # are encrypted with it, so it stays as a previous key: they still
        # read, and are encrypted again with the keyring's key as they are.
        # A later launch without a keyring uses it again.
        logger.info(
            "%s holds another key than the keyring; it is kept to read the "
            "credentials stored while the keyring was not available.",
            key_path,
        )
        return CredentialKeys(key, previous=[file_key])

    if key_path.exists():
        # Move the key an older DashAI wrote into the keyring. The file goes
        # only once the keyring gives the same key back, so a failure never
        # loses the credentials it encrypts.
        key = key_path.read_bytes().strip()
        if _store_in_keyring(backend, entry, key):
            _remove_key_file(key_path)
        return CredentialKeys(key)

    key = Fernet.generate_key()
    if not _store_in_keyring(backend, entry, key):
        write_key_file(key_path, key)
    return CredentialKeys(key)
