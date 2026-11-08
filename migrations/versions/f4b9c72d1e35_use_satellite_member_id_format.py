"""Use satellite-scoped permanent member IDs

Revision ID: f4b9c72d1e35
Revises: ea84c9a01b72
Create Date: 2026-10-25

"""
from collections import defaultdict
import re

from alembic import op
import sqlalchemy as sa


revision = "f4b9c72d1e35"
down_revision = "ea84c9a01b72"
branch_labels = None
depends_on = None


LEGACY_MEMBER_ID = re.compile(r"^(?P<year>20\d{2})-[12]-(?P<sequence>\d{5})$")
SATELLITE_MEMBER_ID = re.compile(
    r"^(?P<year>20\d{2})-(?P<satellite>[1-4])-(?P<sequence>\d{4})$"
)
SATELLITE_CODES = {
    "COG Dasma": "1",
    "COG Silang": "2",
    "COG Jabez": "3",
    "COG Trece": "4",
}


def _user_table():
    """A lightweight table definition that quotes the reserved ``user`` name."""
    return sa.table(
        "user",
        sa.column("id", sa.Integer),
        sa.column("member_id", sa.String),
        sa.column("location", sa.String),
        sa.column("is_admin", sa.Boolean),
    )


def _recreate_sequence_table(satellite_scoped):
    """Replace the counter table because its primary key shape changes."""
    op.drop_table("member_id_sequence")
    if satellite_scoped:
        op.create_table(
            "member_id_sequence",
            sa.Column("graduation_year", sa.Integer(), nullable=False),
            sa.Column("satellite_code", sa.String(length=1), nullable=False),
            sa.Column("last_sequence", sa.Integer(), nullable=False, server_default="0"),
            sa.PrimaryKeyConstraint("graduation_year", "satellite_code"),
        )
    else:
        op.create_table(
            "member_id_sequence",
            sa.Column("graduation_year", sa.Integer(), nullable=False),
            sa.Column("last_sequence", sa.Integer(), nullable=False, server_default="0"),
            sa.PrimaryKeyConstraint("graduation_year"),
        )


def upgrade():
    """Convert YYYY-role-NNNNN IDs to YYYY-satellite-NNNN IDs.

    Existing users retain their graduation year. Within each graduation
    year/satellite combination, their old sequence order determines the new
    sequence. Account permission is intentionally no longer encoded in the ID.
    """
    connection = op.get_bind()
    user = _user_table()
    rows = connection.execute(
        sa.select(user.c.id, user.c.member_id, user.c.location).order_by(user.c.id)
    ).mappings().all()

    groups = defaultdict(list)
    for row in rows:
        match = LEGACY_MEMBER_ID.fullmatch(row["member_id"] or "")
        if match is None:
            raise RuntimeError(
                f"Cannot migrate invalid legacy member ID {row['member_id']!r} "
                f"for user {row['id']}."
            )
        try:
            satellite_code = SATELLITE_CODES[row["location"]]
        except KeyError as exc:
            raise RuntimeError(
                f"Cannot map satellite {row['location']!r} for user {row['id']}."
            ) from exc
        groups[(int(match.group("year")), satellite_code)].append(
            (int(match.group("sequence")), row["id"])
        )

    counter_rows = []
    for (graduation_year, satellite_code), members in sorted(groups.items()):
        for sequence, (_legacy_sequence, user_id) in enumerate(sorted(members), start=1):
            connection.execute(
                user.update()
                .where(user.c.id == user_id)
                .values(
                    member_id=f"{graduation_year}-{satellite_code}-{sequence:04d}"
                )
            )
        counter_rows.append(
            {
                "graduation_year": graduation_year,
                "satellite_code": satellite_code,
                "last_sequence": len(members),
            }
        )

    _recreate_sequence_table(satellite_scoped=True)
    if counter_rows:
        sequence = sa.table(
            "member_id_sequence",
            sa.column("graduation_year", sa.Integer),
            sa.column("satellite_code", sa.String),
            sa.column("last_sequence", sa.Integer),
        )
        connection.execute(sequence.insert(), counter_rows)


def downgrade():
    """Restore the former role-scoped five-digit format if needed."""
    connection = op.get_bind()
    user = _user_table()
    rows = connection.execute(
        sa.select(user.c.id, user.c.member_id, user.c.is_admin).order_by(user.c.id)
    ).mappings().all()

    groups = defaultdict(list)
    for row in rows:
        match = SATELLITE_MEMBER_ID.fullmatch(row["member_id"] or "")
        if match is None:
            raise RuntimeError(
                f"Cannot downgrade invalid satellite member ID {row['member_id']!r} "
                f"for user {row['id']}."
            )
        groups[int(match.group("year"))].append(
            (int(match.group("sequence")), row["id"], bool(row["is_admin"]))
        )

    counter_rows = []
    for graduation_year, members in sorted(groups.items()):
        for sequence, (_satellite_sequence, user_id, is_admin) in enumerate(
            sorted(members), start=1
        ):
            account_type = "2" if is_admin else "1"
            connection.execute(
                user.update()
                .where(user.c.id == user_id)
                .values(member_id=f"{graduation_year}-{account_type}-{sequence:05d}")
            )
        counter_rows.append(
            {"graduation_year": graduation_year, "last_sequence": len(members)}
        )

    _recreate_sequence_table(satellite_scoped=False)
    if counter_rows:
        sequence = sa.table(
            "member_id_sequence",
            sa.column("graduation_year", sa.Integer),
            sa.column("last_sequence", sa.Integer),
        )
        connection.execute(sequence.insert(), counter_rows)
