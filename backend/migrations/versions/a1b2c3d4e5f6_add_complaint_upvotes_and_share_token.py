"""add complaint_upvotes table and upvote_count, share_token on complaints

Revision ID: a1b2c3d4e5f6
Revises: 79b9357c2868
Create Date: 2026-11-30 21:31:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = "79b9357c2868"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "complaints",
        sa.Column("upvote_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )
    op.add_column(
        "complaints",
        sa.Column("share_token", sa.String(length=64), nullable=True),
    )
    op.create_index(op.f("ix_complaints_share_token"), "complaints", ["share_token"], unique=True)

    op.create_table(
        "complaint_upvotes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("complaint_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["complaint_id"], ["complaints.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("complaint_id", "user_id", name="uq_complaint_upvote_user"),
    )
    op.create_index(
        op.f("ix_complaint_upvotes_complaint_id"),
        "complaint_upvotes",
        ["complaint_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_complaint_upvotes_user_id"),
        "complaint_upvotes",
        ["user_id"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_complaint_upvotes_user_id"), table_name="complaint_upvotes")
    op.drop_index(op.f("ix_complaint_upvotes_complaint_id"), table_name="complaint_upvotes")
    op.drop_table("complaint_upvotes")
    op.drop_index(op.f("ix_complaints_share_token"), table_name="complaints")
    op.drop_column("complaints", "share_token")
    op.drop_column("complaints", "upvote_count")
