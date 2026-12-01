"""merge custom component and develop heads

Revision ID: f966f7d43454
Revises: d0e5a6c7b8d1, b1e5c3a7d9f2
Create Date: 2026-12-01 14:53:47.966639

"""

from typing import Sequence, Union

revision: str = "f966f7d43454"
down_revision: Union[str, Sequence[str], None] = ("d0e5a6c7b8d1", "b1e5c3a7d9f2")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
