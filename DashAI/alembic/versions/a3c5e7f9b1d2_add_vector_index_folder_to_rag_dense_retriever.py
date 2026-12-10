"""add the vector index folder to RAG dense retrievers

A dense retriever whose vector database keeps its index on disk (FAISS) records
the folder that holds it, so the folder is removed together with the retriever
row. It stays NULL for retrievers whose vector database keeps no index, such as
every dense retriever saved before vector databases existed.

Revision ID: a3c5e7f9b1d2
Revises: b1e5c3a7d9f2
Create Date: 2026-11-29 12:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a3c5e7f9b1d2"
down_revision: Union[str, Sequence[str], None] = "b1e5c3a7d9f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("rag_dense_retriever") as batch_op:
        batch_op.add_column(
            sa.Column("vector_index_folder", sa.String(), nullable=True)
        )


def downgrade() -> None:
    with op.batch_alter_table("rag_dense_retriever") as batch_op:
        batch_op.drop_column("vector_index_folder")
