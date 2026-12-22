"""The credentials key lives in the system keyring, not next to the data.

A fake in-memory keyring stands in for the operating system's, so these
tests never touch the developer's real keyring.
"""

from cryptography.fernet import Fernet

from DashAI.back.credentials.key_storage import (
    KEYRING_ID_FILENAME,
    KEYRING_SERVICE,
    keyring_entry,
    resolve_credential_keys,
    resolve_credentials_key,
    system_keyring,
)


class FakeKeyring:
    def __init__(self, fail_writes=False):
        self.entries = {}
        self.fail_writes = fail_writes

    def get_password(self, service, entry):
        return self.entries.get((service, entry))

    def set_password(self, service, entry, value):
        if self.fail_writes:
            raise RuntimeError("keyring is locked")
        self.entries[(service, entry)] = value


class BrokenKeyring:
    def get_password(self, service, entry):
        raise RuntimeError("keyring unavailable")

    def set_password(self, service, entry, value):
        raise RuntimeError("keyring unavailable")


def _stored(keyring, local_path):
    return keyring.entries.get((KEYRING_SERVICE, keyring_entry(local_path)))


def test_a_new_key_goes_to_the_keyring_not_to_a_file(tmp_path):
    keyring = FakeKeyring()
    key_path = tmp_path / ".credentials_key"

    key = resolve_credentials_key(key_path, tmp_path, keyring=keyring)

    assert _stored(keyring, tmp_path) == key.decode()
    assert not key_path.exists()


def test_the_key_is_reused_from_the_keyring(tmp_path):
    keyring = FakeKeyring()
    key_path = tmp_path / ".credentials_key"

    first = resolve_credentials_key(key_path, tmp_path, keyring=keyring)
    second = resolve_credentials_key(key_path, tmp_path, keyring=keyring)

    assert first == second


def test_an_old_key_file_moves_into_the_keyring(tmp_path):
    keyring = FakeKeyring()
    key_path = tmp_path / ".credentials_key"
    old_key = Fernet.generate_key()
    key_path.write_bytes(old_key)

    key = resolve_credentials_key(key_path, tmp_path, keyring=keyring)

    assert key == old_key
    assert _stored(keyring, tmp_path) == old_key.decode()
    assert not key_path.exists()


def test_the_key_file_stays_when_the_keyring_cannot_store_it(tmp_path):
    keyring = FakeKeyring(fail_writes=True)
    key_path = tmp_path / ".credentials_key"
    old_key = Fernet.generate_key()
    key_path.write_bytes(old_key)

    key = resolve_credentials_key(key_path, tmp_path, keyring=keyring)

    assert key == old_key
    assert key_path.read_bytes() == old_key


def test_a_key_file_that_differs_from_the_keyring_is_kept(tmp_path):
    keyring = FakeKeyring()
    key_path = tmp_path / ".credentials_key"
    in_keyring = resolve_credentials_key(key_path, tmp_path, keyring=keyring)
    other = Fernet.generate_key()
    key_path.write_bytes(other)

    keys = resolve_credential_keys(key_path, tmp_path, keyring=keyring)

    assert keys.key == in_keyring
    assert keys.previous == [other]
    assert key_path.read_bytes() == other


def test_a_launch_without_the_keyring_keeps_its_file_key_for_later(tmp_path):
    """The keyring was locked or missing for one launch, then came back."""
    keyring = FakeKeyring()
    key_path = tmp_path / ".credentials_key"
    in_keyring = resolve_credentials_key(key_path, tmp_path, keyring=keyring)

    without = resolve_credentials_key(key_path, tmp_path, keyring=None)
    back = resolve_credential_keys(key_path, tmp_path, keyring=keyring)
    without_again = resolve_credentials_key(key_path, tmp_path, keyring=None)

    assert without != in_keyring
    assert back.key == in_keyring
    assert back.previous == [without]
    assert without_again == without


def test_the_key_follows_its_data_folder_when_it_moves(tmp_path):
    keyring = FakeKeyring()
    before = tmp_path / "before"
    key = resolve_credentials_key(before / ".credentials_key", before, keyring=keyring)
    after = tmp_path / "after"
    before.rename(after)

    moved = resolve_credentials_key(after / ".credentials_key", after, keyring=keyring)

    assert moved == key
    assert not (after / ".credentials_key").exists()


def test_the_keyring_entry_is_named_by_an_id_kept_in_the_folder(tmp_path):
    entry = keyring_entry(tmp_path)

    assert entry == "key-" + (tmp_path / KEYRING_ID_FILENAME).read_text()
    assert keyring_entry(tmp_path) == entry


def test_each_data_folder_has_its_own_key(tmp_path):
    keyring = FakeKeyring()
    first = resolve_credentials_key(
        tmp_path / "a" / ".credentials_key", tmp_path / "a", keyring=keyring
    )
    second = resolve_credentials_key(
        tmp_path / "b" / ".credentials_key", tmp_path / "b", keyring=keyring
    )

    assert first != second


def test_without_a_keyring_the_key_file_is_used(tmp_path):
    key_path = tmp_path / ".credentials_key"

    first = resolve_credentials_key(key_path, tmp_path, keyring=None)
    second = resolve_credentials_key(key_path, tmp_path, keyring=None)

    assert key_path.read_bytes() == first
    assert first == second


def test_a_keyring_that_fails_falls_back_to_the_key_file(tmp_path):
    key_path = tmp_path / ".credentials_key"

    key = resolve_credentials_key(key_path, tmp_path, keyring=BrokenKeyring())

    assert key_path.read_bytes() == key


def test_a_new_key_falls_back_to_a_file_when_the_keyring_rejects_it(tmp_path):
    keyring = FakeKeyring(fail_writes=True)
    key_path = tmp_path / ".credentials_key"

    key = resolve_credentials_key(key_path, tmp_path, keyring=keyring)

    assert key_path.read_bytes() == key


def test_the_environment_secret_wins(tmp_path):
    keyring = FakeKeyring()
    secret = Fernet.generate_key().decode()

    key = resolve_credentials_key(
        tmp_path / ".credentials_key", tmp_path, env_value=secret, keyring=keyring
    )

    assert key == secret.encode()
    assert keyring.entries == {}


def test_the_fail_backend_counts_as_no_keyring(monkeypatch):
    monkeypatch.setenv("PYTHON_KEYRING_BACKEND", "keyring.backends.fail.Keyring")
    import keyring.core

    keyring.core._keyring_backend = None
    try:
        assert system_keyring() is None
    finally:
        keyring.core._keyring_backend = None
