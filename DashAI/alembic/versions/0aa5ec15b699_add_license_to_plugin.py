"""add license to plugin

Revision ID: 0aa5ec15b699
Revises: b1e5c3a7d9f2
Create Date: 2026-12-01 10:56:15.333492

The plugin catalog keeps the license each plugin declares on PyPI. Plugins
already in the catalog get "Unknown" here; the next catalog refresh
(POST /plugin/index) reads every plugin's PyPI metadata again and stores the
real license. The license is not fetched here because a migration runs at
startup, offline too, and any error in it makes the startup recreate an empty
database. This migration performs no network or filesystem I/O.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0aa5ec15b699"
down_revision: Union[str, None] = "b1e5c3a7d9f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("plugin", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "license",
                sa.String(),
                nullable=False,
                server_default="Unknown",
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("plugin", schema=None) as batch_op:
        batch_op.drop_column("license")
