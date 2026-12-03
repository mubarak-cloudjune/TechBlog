"""Cap failed email verification OTP attempts.

Revision ID: ab41d7e9c326
Revises: 9c1a7f5d2b30
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "ab41d7e9c326"
down_revision: Union[str, Sequence[str], None] = "9c1a7f5d2b30"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "email_verification_tokens",
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("email_verification_tokens", "attempts")
