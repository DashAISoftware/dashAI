"""add target to explorers

An explorer that declares a target column (``BaseExplorer.TARGET_COLUMN``)
receives it apart from its scope, as a supervised converter does: the column
the user set, as ``{idx, columnName, valueType, dataType}``.

NULL for rows written before this revision, and for explorers that take no
target. An explorer that requires one and has NULL was created before it
asked for it, and has to be created again to run.

Revision ID: d8e3f5a7b9c2
Revises: ea38d4ac8efc
Create Date: 2026-12-11 18:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d8e3f5a7b9c2"
down_revision: Union[str, Sequence[str], None] = "ea38d4ac8efc"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("explorer") as batch_op:
        batch_op.add_column(sa.Column("target", sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("explorer") as batch_op:
        batch_op.drop_column("target")
