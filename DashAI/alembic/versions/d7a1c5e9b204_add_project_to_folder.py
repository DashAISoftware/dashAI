"""add project to folder

Folders now belong to the project they are created in, as datasets do.
Existing folders keep no project and become universal: every project lists
them, so the datasets they hold stay visible, and only administrators change
them. Folder names become unique inside a project.

Revision ID: d7a1c5e9b204
Revises: c4d8e2f6a913
Create Date: 2026-12-04 18:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d7a1c5e9b204"
down_revision: Union[str, None] = "c4d8e2f6a913"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("folder") as batch_op:
        batch_op.add_column(sa.Column("project_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_folder_project_id_project",
            "project",
            ["project_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.drop_constraint("uq_folder_name", type_="unique")
        batch_op.create_unique_constraint(
            "uq_folder_project_id_name", ["project_id", "name"]
        )

    # SQLite treats every NULL as distinct, so the constraint above does not
    # stop two universal folders from sharing a name; this index does
    op.create_index(
        "uq_folder_no_project_name",
        "folder",
        ["name"],
        unique=True,
        sqlite_where=sa.text("project_id IS NULL"),
    )


def downgrade() -> None:
    # Fails if two projects have a folder with the same name, since the old
    # constraint made names unique across the instance
    op.drop_index("uq_folder_no_project_name", table_name="folder")

    with op.batch_alter_table("folder") as batch_op:
        batch_op.drop_constraint("uq_folder_project_id_name", type_="unique")
        batch_op.create_unique_constraint("uq_folder_name", ["name"])
        batch_op.drop_constraint("fk_folder_project_id_project", type_="foreignkey")
        batch_op.drop_column("project_id")
