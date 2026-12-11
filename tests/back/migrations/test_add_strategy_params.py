"""Upgrade and downgrade test for the strategy options of sessions and runs."""

import sqlalchemy as sa
from alembic import command
from alembic.script import ScriptDirectory

from tests.back.migrations.test_add_column_roles_to_model_session import (
    _alembic_config,
)

REVISION = "c7d2e4f6a8b1"


def _columns(engine, table: str) -> dict:
    return {c["name"]: c for c in sa.inspect(engine).get_columns(table)}


def test_the_columns_come_nullable_and_go(tmp_path):
    """Nullable, because every row written before them has no options."""
    db_path = tmp_path / "test.db"
    cfg = _alembic_config(db_path)
    down_revision = (
        ScriptDirectory.from_config(cfg).get_revision(REVISION).down_revision
    )
    command.upgrade(cfg, REVISION)
    engine = sa.create_engine(f"sqlite:///{db_path}")

    for table in ("model_session", "run"):
        assert _columns(engine, table)["strategy_params"]["nullable"] is True

    command.downgrade(cfg, down_revision)
    for table in ("model_session", "run"):
        assert "strategy_params" not in _columns(engine, table)
    engine.dispose()
