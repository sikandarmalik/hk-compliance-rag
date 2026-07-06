"""HNSW index on chunk embeddings for cosine similarity search."""

from typing import Sequence, Union

revision: str = "0003_chunks_embedding_hnsw"
down_revision: Union[str, None] = "0002_ingest_job_errors"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Retained as a historical placeholder after Azure AI Search replaced pgvector.
    # Fresh Azure-aligned databases no longer install the vector extension.
    pass


def downgrade() -> None:
    pass
