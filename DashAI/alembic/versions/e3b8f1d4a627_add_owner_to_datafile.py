"""add owner to datafile

A datafile now belongs to the user who downloaded it, since the download used
that user's credential and may hold private or gated data. Each user downloads
a dataset once, so the unique constraint includes the owner. Existing
datafiles keep no owner and only administrators see them.

Revision ID: e3b8f1d4a627
Revises: d7a1c5e9b204
Create Date: 2026-12-04 20:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e3b8f1d4a627"
down_revision: Union[str, None] = "d7a1c5e9b204"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("datafile") as batch_op:
        batch_op.add_column(sa.Column("created_by_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_datafile_created_by_id_user",
            "user",
            ["created_by_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.drop_constraint("uq_datafile_source_dataset", type_="unique")
        batch_op.create_unique_constraint(
            "uq_datafile_created_by_id_source_dataset",
            ["created_by_id", "source_name", "dataset_id"],
        )


def downgrade() -> None:
    # Fails if two users downloaded the same dataset, since the old constraint
    # allowed one download per dataset across the instance
    with op.batch_alter_table("datafile") as batch_op:
        batch_op.drop_constraint(
            "uq_datafile_created_by_id_source_dataset", type_="unique"
        )
        batch_op.create_unique_constraint(
            "uq_datafile_source_dataset", ["source_name", "dataset_id"]
        )
        batch_op.drop_constraint("fk_datafile_created_by_id_user", type_="foreignkey")
        batch_op.drop_column("created_by_id")
