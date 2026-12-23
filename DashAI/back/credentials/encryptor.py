"""Symmetric encryption for stored credential keys."""

import getpass
import logging
import os
import stat
import subprocess
import sys
from pathlib import Path
from typing import Sequence, Union

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

logger = logging.getLogger(__name__)


def load_or_create_key(
    key_path: Path,
    env_value: Union[str, None] = None,
    persist: bool = True,
) -> bytes:
    """Resolve the Fernet secret key.

    Resolution order: explicit ``env_value`` first, then an existing file at
    ``key_path``, otherwise a freshly generated key (persisted to ``key_path``
    when ``persist`` is True).

    Parameters
    ----------
    key_path : Path
        Location of the on-disk key file.
    env_value : Union[str, None]
        Key provided via environment variable, if any.
    persist : bool
        Whether to write a newly generated key to disk, by default True.

    Returns
    -------
    bytes
        The Fernet key as bytes.
    """
    if env_value:
        return env_value.encode()

    if key_path.exists():
        return key_path.read_bytes()

    key = Fernet.generate_key()
    if persist:
        write_key_file(key_path, key)
    return key


def write_key_file(key_path: Path, key: bytes) -> None:
    """Write the key file, readable by the current user only.

    Parameters
    ----------
    key_path : Path
        Where to write the key.
    key : bytes
        The Fernet key.
    """
    key_path.parent.mkdir(parents=True, exist_ok=True)
    key_path.write_bytes(key)
    if sys.platform == "win32":
        _restrict_to_current_user_windows(key_path)
        return
    try:
        os.chmod(key_path, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        logger.warning("Could not restrict permissions on %s", key_path)


def _restrict_to_current_user_windows(key_path: Path) -> None:
    """Give only the current user access to a file on Windows.

    ``chmod`` cannot do it there: the file would keep the permissions it
    inherits from its folder. ``icacls`` drops the inherited entries and
    grants full control to the current user alone.
    """
    try:
        subprocess.run(
            [
                "icacls",
                str(key_path),
                "/inheritance:r",
                "/grant:r",
                f"{getpass.getuser()}:F",
            ],
            check=True,
            capture_output=True,
        )
    except (OSError, subprocess.CalledProcessError) as error:
        logger.warning("Could not restrict permissions on %s: %s", key_path, error)


class CredentialEncryptor:
    """Encrypts and decrypts credential keys with Fernet."""

    def __init__(self, key: bytes, previous_keys: Sequence[bytes] = ()) -> None:
        """Initialize the encryptor.

        Parameters
        ----------
        key : bytes
            A valid Fernet key, used to encrypt and decrypt.
        previous_keys : sequence of bytes, optional
            Keys that encrypted tokens still stored, used only to decrypt them
            and to encrypt them again with ``key``.
        """
        self._fernet = Fernet(key)
        self._any_key = MultiFernet(
            [self._fernet, *(Fernet(previous) for previous in previous_keys)]
        )

    def encrypt(self, plaintext: str) -> str:
        """Encrypt a plaintext secret.

        Parameters
        ----------
        plaintext : str
            The secret to encrypt.

        Returns
        -------
        str
            The encrypted token.
        """
        return self._fernet.encrypt(plaintext.encode()).decode()

    def decrypt(self, token: str) -> str:
        """Decrypt a token produced by :meth:`encrypt`.

        Parameters
        ----------
        token : str
            The encrypted token.

        Returns
        -------
        str
            The decrypted plaintext.

        Raises
        ------
        cryptography.fernet.InvalidToken
            If the token is invalid or was encrypted with none of the keys.
        """
        return self._any_key.decrypt(token.encode()).decode()

    def is_current(self, token: str) -> bool:
        """Whether a token was encrypted with the current key."""
        try:
            self._fernet.decrypt(token.encode())
        except InvalidToken:
            return False
        return True

    def reencrypt(self, token: str) -> str:
        """Encrypt again with the current key a token a previous key made.

        Raises
        ------
        cryptography.fernet.InvalidToken
            If the token was encrypted with none of the keys.
        """
        return self._any_key.rotate(token.encode()).decode()
