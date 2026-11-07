"""Add locally recorded System Open and System Off checklist times.

Revision ID: f13e5b25d8a4
Revises: c5f203f7b671
Create Date: 2026-11-07
"""

from alembic import op
import sqlalchemy as sa


revision = "f13e5b25d8a4"
down_revision = "c5f203f7b671"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("checklist_report", schema=None) as batch_op:
        batch_op.add_column(sa.Column("system_open_time", sa.Time(), nullable=True))
        batch_op.add_column(sa.Column("system_off_time", sa.Time(), nullable=True))


def downgrade():
    with op.batch_alter_table("checklist_report", schema=None) as batch_op:
        batch_op.drop_column("system_off_time")
        batch_op.drop_column("system_open_time")
