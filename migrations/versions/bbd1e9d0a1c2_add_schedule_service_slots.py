"""Add a named service slot to schedule events.

A day can now carry several lighting rosters — for example, Sunday Service's
Main slot and Mid slot — instead of treating every date as one schedule entry.

Revision ID: bbd1e9d0a1c2
Revises: e2a64b8f1c07
Create Date: 2026-10-26
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "bbd1e9d0a1c2"
down_revision = "e2a64b8f1c07"
branch_labels = None
depends_on = None


def upgrade():
    # A server default safely backfills existing schedules as the primary
    # service run, so every historical roster remains editable immediately.
    with op.batch_alter_table("schedule_event", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "slot_name",
                sa.String(length=80),
                nullable=False,
                server_default="Main slot",
            )
        )
    op.execute(
        "UPDATE schedule_event SET slot_name = 'Main slot' "
        "WHERE slot_name IS NULL OR slot_name = ''"
    )


def downgrade():
    with op.batch_alter_table("schedule_event", schema=None) as batch_op:
        batch_op.drop_column("slot_name")
