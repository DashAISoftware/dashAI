from alembic import command
from alembic.config import Config


def test_alembic_without_a_url_uses_the_app_data_folder(tmp_path, monkeypatch):
    app_folder = tmp_path / "app"
    app_folder.mkdir()
    default_folder = tmp_path / "default"
    default_folder.mkdir()
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DASHAI_LOCAL_PATH", str(app_folder))
    monkeypatch.setenv("LOCAL_PATH", str(default_folder))

    command.current(Config("alembic.ini"))

    assert (app_folder / "db.sqlite").exists()
    assert not (default_folder / "db.sqlite").exists()
