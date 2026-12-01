"""Add is_override flag to custom_component

Revision ID: d0e5a6c7b8d1
Revises: c9a1f2e3d4b5
Create Date: 2026-04-17 11:00:00.000000

Databases migrated on project/component-editor before it merged develop
in December 2026 already hold this column (see c9a1f2e3d4b5), so the
upgrade skips it when present.

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "d0e5a6c7b8d1"
down_revision: Union[str, None] = "c9a1f2e3d4b5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    columns = sa.inspect(op.get_bind()).get_columns("custom_component")
    if any(column["name"] == "is_override" for column in columns):
        return
    with op.batch_alter_table("custom_component") as batch_op:
        batch_op.add_column(
            sa.Column(
                "is_override",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("custom_component") as batch_op:
        batch_op.drop_column("is_override")
