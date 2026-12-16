"""Upgrade and downgrade test for the license of a plugin."""

from datetime import datetime

import sqlalchemy as sa
from alembic import command
from alembic.script import ScriptDirectory

from tests.back.migrations.test_add_column_roles_to_model_session import (
    _alembic_config,
)

REVISION = "0aa5ec15b699"
NOW = datetime(2026, 12, 1, 12, 0, 0)


def _plugin_columns(engine) -> dict:
    return {c["name"]: c for c in sa.inspect(engine).get_columns("plugin")}


def _insert_plugin(engine, plugin_id: int, name: str) -> None:
    with engine.begin() as conn:
        conn.execute(
            sa.text(
                "INSERT INTO plugin (id, name, author, verified, installed_version, "
                "lastest_version, status, summary, description, "
                "description_content_type, created, last_modified) VALUES "
                "(:id, :name, 'Jane Doe', 0, '0.1.0', '0.1.0', 'REGISTERED', "
                "'summary', '', 'text/markdown', :now, :now)"
            ),
            {"id": plugin_id, "name": name, "now": NOW},
        )


def _licenses(engine) -> dict:
    with engine.connect() as conn:
        rows = conn.execute(sa.text("SELECT name, license FROM plugin")).all()
    return dict(rows)


def _names(engine) -> set:
    with engine.connect() as conn:
        return set(conn.execute(sa.text("SELECT name FROM plugin")).scalars())


def test_the_license_column_comes_with_a_default_and_goes(tmp_path):
    db_path = tmp_path / "test.db"
    cfg = _alembic_config(db_path)
    down_revision = (
        ScriptDirectory.from_config(cfg).get_revision(REVISION).down_revision
    )
    command.upgrade(cfg, down_revision)
    engine = sa.create_engine(f"sqlite:///{db_path}")
    _insert_plugin(engine, 1, "dashai-listed-plugin")

    command.upgrade(cfg, REVISION)

    column = _plugin_columns(engine)["license"]
    assert column["nullable"] is False
    assert "Unknown" in str(column["default"])
    assert _licenses(engine) == {"dashai-listed-plugin": "Unknown"}

    _insert_plugin(engine, 2, "dashai-new-plugin")
    assert _licenses(engine)["dashai-new-plugin"] == "Unknown"

    command.downgrade(cfg, down_revision)

    assert "license" not in _plugin_columns(engine)
    assert _names(engine) == {"dashai-listed-plugin", "dashai-new-plugin"}
    engine.dispose()
