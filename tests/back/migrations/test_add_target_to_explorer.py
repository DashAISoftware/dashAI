"""Upgrade and downgrade test for the target column of explorers."""

import sqlalchemy as sa
from alembic import command
from alembic.script import ScriptDirectory

from tests.back.migrations.test_add_column_roles_to_model_session import (
    _alembic_config,
)

REVISION = "d8e3f5a7b9c2"


def _columns(engine) -> dict:
    return {c["name"]: c for c in sa.inspect(engine).get_columns("explorer")}


def test_the_column_comes_nullable_and_goes(tmp_path):
    """Nullable, because no explorer written before it has a target."""
    db_path = tmp_path / "test.db"
    cfg = _alembic_config(db_path)
    down_revision = (
        ScriptDirectory.from_config(cfg).get_revision(REVISION).down_revision
    )
    command.upgrade(cfg, REVISION)
    engine = sa.create_engine(f"sqlite:///{db_path}")

    assert _columns(engine)["target"]["nullable"] is True

    command.downgrade(cfg, down_revision)
    assert "target" not in _columns(engine)
    engine.dispose()
