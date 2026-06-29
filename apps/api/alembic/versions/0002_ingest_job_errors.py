"""Add structured error fields to ingest_jobs."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_ingest_job_errors"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("ingest_jobs", sa.Column("failure_stage", sa.String(length=32), nullable=True))
    op.add_column("ingest_jobs", sa.Column("error_code", sa.String(length=64), nullable=True))
    op.add_column(
        "ingest_jobs",
        sa.Column("attempt", sa.Integer(), nullable=False, server_default="1"),
    )


def downgrade() -> None:
    op.drop_column("ingest_jobs", "attempt")
    op.drop_column("ingest_jobs", "error_code")
    op.drop_column("ingest_jobs", "failure_stage")
