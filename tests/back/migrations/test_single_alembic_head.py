"""The migrations form one line, so ``alembic upgrade head`` at startup works."""

from alembic.config import Config
from alembic.script import ScriptDirectory


def test_alembic_has_a_single_head():
    # Two branches whose migrations revise the same revision leave two heads
    # once both are merged, and the app fails to start with "Multiple head
    # revisions are present". The branch merged last sets its down_revision
    # to the other one's revision.
    heads = ScriptDirectory.from_config(Config("alembic.ini")).get_heads()

    assert len(heads) == 1, (
        f"Alembic has {len(heads)} heads: {sorted(heads)}. Point the newest "
        "migration's down_revision at the other head."
    )
