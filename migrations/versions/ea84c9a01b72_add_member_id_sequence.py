"""Add permanent member ID allocation counters

Revision ID: ea84c9a01b72
Revises: f13e5b25d8a4
Create Date: 2026-11-08

"""
from alembic import op
import sqlalchemy as sa


revision = "ea84c9a01b72"
down_revision = "f13e5b25d8a4"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "member_id_sequence",
        sa.Column("graduation_year", sa.Integer(), nullable=False),
        sa.Column("last_sequence", sa.Integer(), nullable=False, server_default="0"),
        sa.PrimaryKeyConstraint("graduation_year"),
    )


def downgrade():
    op.drop_table("member_id_sequence")
