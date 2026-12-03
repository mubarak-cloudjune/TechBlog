"""Track ownership of local demo seed records.

Revision ID: c4a8f0d1e632
Revises: ab41d7e9c326
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "c4a8f0d1e632"
down_revision: Union[str, Sequence[str], None] = "ab41d7e9c326"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "demo_seed_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dataset", sa.String(length=80), nullable=False),
        sa.Column("record_type", sa.String(length=30), nullable=False),
        sa.Column("record_key", sa.String(length=200), nullable=False),
        sa.Column("record_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "dataset",
            "record_type",
            "record_key",
            name="uq_demo_seed_records_dataset_type_key",
        ),
        sa.UniqueConstraint(
            "record_type", "record_id", name="uq_demo_seed_records_type_id"
        ),
    )


def downgrade() -> None:
    op.drop_table("demo_seed_records")
