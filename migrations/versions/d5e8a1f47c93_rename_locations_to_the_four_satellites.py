"""Rename the old venue and move every row to the four current satellites.

"COG Dasma-Main" becomes "COG Dasma"; COG Silang, COG Jabez, and COG Trece are
new options. Existing rows keep their data, just with the current name.

Revision ID: d5e8a1f47c93
Revises: 3c7b9e10d5a2
Create Date: 2026-10-26
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "d5e8a1f47c93"
down_revision = "3c7b9e10d5a2"
branch_labels = None
depends_on = None

OLD = "COG Dasma-Main"
NEW = "COG Dasma"

# (table, column) pairs that store a satellite name.
COLUMNS = (
    ("user", "location"),
    ("checklist_report", "venue"),
    ("schedule_event", "venue"),
    ("incident_report", "location"),
)


def _rename(source, target):
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    for table, column in COLUMNS:
        if table not in tables:
            continue
        op.execute(
            sa.text(
                f"UPDATE {table} SET {column} = :target WHERE {column} = :source"
            ).bindparams(target=target, source=source)
        )


def upgrade():
    _rename(OLD, NEW)


def downgrade():
    _rename(NEW, OLD)
