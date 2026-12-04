"""add project to generative_session

Generative sessions now belong to the project they are created in, as model
sessions do. Their processes, parameter history and RAG documents follow the
session. Existing sessions keep no project, and only administrators reach
them. Session names become unique inside a project.

Revision ID: c4d8e2f6a913
Revises: b9e4f2a7c815
Create Date: 2026-12-04 12:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c4d8e2f6a913"
down_revision: Union[str, None] = "b9e4f2a7c815"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("generative_session") as batch_op:
        batch_op.add_column(sa.Column("project_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_generative_session_project_id_project",
            "project",
            ["project_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.drop_constraint("uq_generative_session_name", type_="unique")
        batch_op.create_unique_constraint(
            "uq_generative_session_project_id_name", ["project_id", "name"]
        )

    # SQLite treats every NULL as distinct, so the constraint above does not
    # stop two sessions without a project from sharing a name; this index does
    op.create_index(
        "uq_generative_session_no_project_name",
        "generative_session",
        ["name"],
        unique=True,
        sqlite_where=sa.text("project_id IS NULL"),
    )


def downgrade() -> None:
    # Fails if two projects have a session with the same name, since the old
    # constraint made names unique across the instance
    op.drop_index(
        "uq_generative_session_no_project_name", table_name="generative_session"
    )

    with op.batch_alter_table("generative_session") as batch_op:
        batch_op.drop_constraint(
            "uq_generative_session_project_id_name", type_="unique"
        )
        batch_op.create_unique_constraint("uq_generative_session_name", ["name"])
        batch_op.drop_constraint(
            "fk_generative_session_project_id_project", type_="foreignkey"
        )
        batch_op.drop_column("project_id")
