"""processing_profile on jobs

Revision ID: 20251230_0002
Revises: 20251229_0001
Create Date: 2025-12-30

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20251230_0002"
down_revision: Union[str, Sequence[str], None] = "20251229_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "processing_jobs",
        sa.Column("processing_profile", sa.String(length=32), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("processing_jobs", "processing_profile")