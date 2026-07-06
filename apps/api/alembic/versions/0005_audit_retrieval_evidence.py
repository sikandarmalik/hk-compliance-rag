"""Add chat audit outcome and retrieval evidence."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_audit_retrieval_evidence"
down_revision: Union[str, None] = "0004_azure_search_index_state"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("audit_logs", sa.Column("outcome", sa.String(length=32), nullable=True))
    op.add_column("audit_logs", sa.Column("abstain_reason", sa.String(length=64), nullable=True))
    op.add_column("audit_logs", sa.Column("safety_category", sa.String(length=64), nullable=True))
    op.add_column("audit_logs", sa.Column("retrieval_metadata", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("audit_logs", "retrieval_metadata")
    op.drop_column("audit_logs", "safety_category")
    op.drop_column("audit_logs", "abstain_reason")
    op.drop_column("audit_logs", "outcome")
