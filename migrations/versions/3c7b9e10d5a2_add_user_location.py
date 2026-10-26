"""Give every member a satellite.

Revision ID: 3c7b9e10d5a2
Revises: 9f1c4d2ba7e3
Create Date: 2026-10-26
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "3c7b9e10d5a2"
down_revision = "9f1c4d2ba7e3"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("user", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "location",
                sa.String(length=40),
                nullable=False,
                server_default="COG Dasma-Main",
            )
        )


def downgrade():
    with op.batch_alter_table("user", schema=None) as batch_op:
        batch_op.drop_column("location")
