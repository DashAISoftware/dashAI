from pathlib import Path

from cryptography.fernet import Fernet

from DashAI.back.credentials.encryptor import (
    CredentialEncryptor,
    load_or_create_key,
)


def test_encrypt_decrypt_roundtrip():
    key = load_or_create_key(Path("/nonexistent/path"), env_value=None, persist=False)
    enc = CredentialEncryptor(key)
    token = enc.encrypt("hf_secret_token")
    assert token != "hf_secret_token"
    assert enc.decrypt(token) == "hf_secret_token"


def test_load_or_create_key_uses_env_value(tmp_path):
    from cryptography.fernet import Fernet

    env_key = Fernet.generate_key().decode()
    key = load_or_create_key(tmp_path / "key", env_value=env_key)
    assert key == env_key.encode()


def test_load_or_create_key_persists_and_reuses(tmp_path):
    key_path = tmp_path / ".credentials_key"
    first = load_or_create_key(key_path, env_value=None)
    assert key_path.exists()
    second = load_or_create_key(key_path, env_value=None)
    assert first == second


def test_the_key_file_is_restricted_to_the_user_on_windows(tmp_path, monkeypatch):
    import sys

    from DashAI.back.credentials import encryptor

    calls = []
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(encryptor.getpass, "getuser", lambda: "alice")
    monkeypatch.setattr(
        encryptor.subprocess, "run", lambda args, **kwargs: calls.append(args)
    )

    load_or_create_key(tmp_path / ".credentials_key")

    assert calls == [
        [
            "icacls",
            str(tmp_path / ".credentials_key"),
            "/inheritance:r",
            "/grant:r",
            "alice:F",
        ]
    ]


def test_a_failed_windows_restriction_is_only_logged(tmp_path, monkeypatch):
    import subprocess
    import sys

    from DashAI.back.credentials import encryptor

    def fail(args, **kwargs):
        raise subprocess.CalledProcessError(1, args)

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(encryptor.subprocess, "run", fail)

    key = load_or_create_key(tmp_path / ".credentials_key")

    assert (tmp_path / ".credentials_key").read_bytes() == key


def test_a_previous_key_decrypts_and_is_replaced_by_the_current_one():
    previous = Fernet.generate_key()
    token = CredentialEncryptor(previous).encrypt("secret")
    encryptor = CredentialEncryptor(Fernet.generate_key(), previous_keys=[previous])

    assert encryptor.decrypt(token) == "secret"
    assert not encryptor.is_current(token)

    renewed = encryptor.reencrypt(token)

    assert encryptor.is_current(renewed)
    assert encryptor.decrypt(renewed) == "secret"
