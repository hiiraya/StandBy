"""Add birthday and contact number to member profiles.

Revision ID: c5f203f7b671
Revises: bbd1e9d0a1c2
Create Date: 2026-11-07
"""

from alembic import op
import sqlalchemy as sa


revision = "c5f203f7b671"
down_revision = "bbd1e9d0a1c2"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("user", schema=None) as batch_op:
        batch_op.add_column(sa.Column("birthday", sa.Date(), nullable=True))
        batch_op.add_column(sa.Column("phone_number", sa.String(length=30), nullable=True))


def downgrade():
    with op.batch_alter_table("user", schema=None) as batch_op:
        batch_op.drop_column("phone_number")
        batch_op.drop_column("birthday")
