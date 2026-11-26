"""create_system_alerts_table

Revision ID: i6j7k8l9m0n1
Revises: h5i6j7k8l9m0
Create Date: 2026-11-26 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "i6j7k8l9m0n1"
down_revision: Union[str, Sequence[str], None] = "h5i6j7k8l9m0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create the system_alerts table."""
    op.create_table(
        "system_alerts",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        # 1 maintenance, 2 update, 3 info
        sa.Column("alert_type", sa.SmallInteger(), nullable=False),
        # 1 CTC, 2 site investigator, 3 both
        sa.Column("target", sa.SmallInteger(), nullable=False),
        sa.Column("send_email", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("email_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("alert_type IN (1, 2, 3)", name="ck_system_alerts_alert_type"),
        sa.CheckConstraint("target IN (1, 2, 3)", name="ck_system_alerts_target"),
    )


def downgrade() -> None:
    """Drop the system_alerts table."""
    op.drop_table("system_alerts")
