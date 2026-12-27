"""Frozen-build smoke test for keeping the credentials key in the keyring.

keyring finds the system keyring through entry points in its metadata and
imports the backend modules by name, which PyInstaller only bundles thanks to
the hook it ships for keyring. Frozen with the project's hooks folder, as
``dashai.spec`` is, this checks what a packaged dashAI does on each system:

- On macOS and Windows the system keyring must be found. A frozen build
  without the backends would silently keep the key in a file.
- An old key file must move into the keyring and come back unchanged, and
  the test entry is then removed.
- On Windows the fallback key file must be restricted to the current user.
- On Linux runners there is no Secret Service, so the key file is used.

Exit codes: 0 prints KEYRING-SMOKE-OK, 1 prints KEYRING-SMOKE-BROKEN.
"""

import contextlib
import subprocess
import sys
import tempfile
from pathlib import Path

from cryptography.fernet import Fernet

from DashAI.back.credentials.encryptor import write_key_file
from DashAI.back.credentials.key_storage import (
    KEYRING_SERVICE,
    keyring_entry,
    resolve_credentials_key,
    system_keyring,
)


def fail(message):
    print(f"KEYRING-SMOKE-BROKEN: {message}")
    sys.exit(1)


def check_keyring(backend, folder):
    folder.mkdir()
    key_path = folder / ".credentials_key"
    old_key = Fernet.generate_key()
    key_path.write_bytes(old_key)
    entry = keyring_entry(folder)
    try:
        key = resolve_credentials_key(key_path, folder, keyring=backend)
        if key != old_key:
            fail("the migrated key differs from the key file")
        if key_path.exists():
            fail("the key file was not moved into the keyring")
        if backend.get_password(KEYRING_SERVICE, entry) != old_key.decode():
            fail("the keyring does not return the migrated key")
    finally:
        with contextlib.suppress(Exception):
            backend.delete_password(KEYRING_SERVICE, entry)


def check_fallback_file(folder):
    folder.mkdir()
    key_path = folder / ".credentials_key"
    key = resolve_credentials_key(key_path, folder, keyring=None)
    if key_path.read_bytes() != key:
        fail("the fallback key file was not written")


def check_windows_acl(folder):
    key_path = folder / "acl_key"
    write_key_file(key_path, Fernet.generate_key())
    acl = subprocess.run(
        ["icacls", str(key_path)], capture_output=True, text=True, check=True
    ).stdout
    print(acl)
    if "(I)" in acl:
        fail("the key file still inherits permissions from its folder")
    for group in ("Everyone", "BUILTIN\\Users", "Authenticated Users"):
        if group in acl:
            fail(f"{group} can still read the key file")


def main():
    backend = system_keyring()
    name = f"{type(backend).__module__}.{type(backend).__name__}" if backend else None
    print(f"keyring backend: {name}")
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        if sys.platform in ("darwin", "win32"):
            if backend is None:
                fail("no system keyring found in the frozen build")
            check_keyring(backend, folder / "keyring")
        check_fallback_file(folder / "file")
        if sys.platform == "win32":
            check_windows_acl(folder)
    print("KEYRING-SMOKE-OK")


if __name__ == "__main__":
    main()
