"""HNSW index on chunk embeddings for cosine similarity search."""

from typing import Sequence, Union

from alembic import op

revision: str = "0003_chunks_embedding_hnsw"
down_revision: Union[str, None] = "0002_ingest_job_errors"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_chunks_embedding_hnsw
        ON chunks USING hnsw (embedding vector_cosine_ops)
        WHERE embedding IS NOT NULL
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_chunks_embedding_hnsw")
