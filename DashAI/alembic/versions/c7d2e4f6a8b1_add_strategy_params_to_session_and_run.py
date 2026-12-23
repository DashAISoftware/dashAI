"""add strategy_params to model sessions and runs

A session stores the options of its evaluation strategy, chosen once for all
its runs: for the strategy that fits on every row, the column scaler. A run
stores the options it was trained with.

Both stay NULL for rows written before this revision. A new session always
stores the options, ``{}`` when its strategy declares none, and a run stores
them every time it is trained, except a run of a session stored before this
revision whose strategy fits on every row: it keeps the scaling that happens
inside the run and is never saved, and stays NULL. So a NULL on a run of a
session whose strategy fits on every row means it was trained that way.

Revision ID: c7d2e4f6a8b1
Revises: ea38d4ac8efc
Create Date: 2026-12-11 12:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c7d2e4f6a8b1"
down_revision: Union[str, Sequence[str], None] = "ea38d4ac8efc"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("model_session") as batch_op:
        batch_op.add_column(sa.Column("strategy_params", sa.JSON(), nullable=True))
    with op.batch_alter_table("run") as batch_op:
        batch_op.add_column(sa.Column("strategy_params", sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("run") as batch_op:
        batch_op.drop_column("strategy_params")
    with op.batch_alter_table("model_session") as batch_op:
        batch_op.drop_column("strategy_params")
