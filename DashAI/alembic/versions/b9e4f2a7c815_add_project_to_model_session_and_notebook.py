"""add project to model_session and notebook

Model sessions and notebooks now belong to the project they are created in,
instead of taking it from their dataset: one on a universal dataset belonged
to no project. Existing ones take their dataset's project; those on universal
datasets keep none, and only administrators reach them. Session names become
unique inside a project, as dataset names are.

Revision ID: b9e4f2a7c815
Revises: a7c3e9b1d524
Create Date: 2026-12-02 12:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b9e4f2a7c815"
down_revision: Union[str, None] = "a7c3e9b1d524"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES = ("model_session", "notebook")


def upgrade() -> None:
    for table in TABLES:
        with op.batch_alter_table(table) as batch_op:
            batch_op.add_column(sa.Column("project_id", sa.Integer(), nullable=True))
            batch_op.create_foreign_key(
                f"fk_{table}_project_id_project",
                "project",
                ["project_id"],
                ["id"],
                ondelete="RESTRICT",
            )
        op.execute(
            f"UPDATE {table} SET project_id = "
            f"(SELECT dataset.project_id FROM dataset "
            f"WHERE dataset.id = {table}.dataset_id)"
        )

    with op.batch_alter_table("model_session") as batch_op:
        batch_op.drop_constraint("uq_model_session_name", type_="unique")
        batch_op.create_unique_constraint(
            "uq_model_session_project_id_name", ["project_id", "name"]
        )

    # SQLite treats every NULL as distinct, so the constraint above does not
    # stop two sessions without a project from sharing a name; this index does
    op.create_index(
        "uq_model_session_no_project_name",
        "model_session",
        ["name"],
        unique=True,
        sqlite_where=sa.text("project_id IS NULL"),
    )


def downgrade() -> None:
    # Fails if two projects have a session with the same name, since the old
    # constraint made names unique across the instance
    op.drop_index("uq_model_session_no_project_name", table_name="model_session")

    with op.batch_alter_table("model_session") as batch_op:
        batch_op.drop_constraint("uq_model_session_project_id_name", type_="unique")
        batch_op.create_unique_constraint("uq_model_session_name", ["name"])

    for table in TABLES:
        with op.batch_alter_table(table) as batch_op:
            batch_op.drop_constraint(
                f"fk_{table}_project_id_project", type_="foreignkey"
            )
            batch_op.drop_column("project_id")
