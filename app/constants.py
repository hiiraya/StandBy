"""Shared constants and permanent account-identity rules.

Kept in one place so the user model, web form, CLI, and seed data agree on the
satellite names, temporary password, and member-ID format.
"""

import re

#: The satellite sites the ministry serves.
LOCATIONS = ("COG Dasma", "COG Silang", "COG Jabez", "COG Trece")

#: Password a newly added member signs in with, before choosing their own.
DEFAULT_MEMBER_PASSWORD = "member12345"

# Permanent member IDs use: batch year - account type - five-digit sequence.
# ``1`` is issued to a member account and ``2`` to an administrator account.
MEMBER_ID_PATTERN = re.compile(
    r"^(?P<batch>20\d{2})-(?P<account_type>[12])-(?P<sequence>\d{5})$"
)
MEMBER_ID_EXAMPLE = "2025-1-00001"
RESERVED_MEMBER_ID_SEQUENCE = "00000"
MIN_GRADUATION_YEAR = 2000
MAX_GRADUATION_YEAR = 2099
MAX_MEMBER_ID_SEQUENCE = 99_999


def validate_graduation_year(value):
    """Return a graduation year that can be represented in a permanent ID."""
    try:
        year = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("Enter a four-digit graduation year.") from exc

    if not MIN_GRADUATION_YEAR <= year <= MAX_GRADUATION_YEAR:
        raise ValueError(
            f"Graduation year must be between {MIN_GRADUATION_YEAR} and "
            f"{MAX_GRADUATION_YEAR}."
        )
    return year


def normalize_member_id(value):
    """Return the canonical stored value for a supplied member ID."""
    return (value or "").strip()


def validate_permanent_member_id(value, *, is_admin=None):
    """Validate and return a permanent ``YYYY-T-NNNNN`` member ID.

    ``is_admin`` is optional so existing IDs can retain their issued identity
    after a later permission change. New-account paths pass it to make the
    type segment agree with the account being created.
    """
    member_id = normalize_member_id(value)
    match = MEMBER_ID_PATTERN.fullmatch(member_id)
    if not match:
        raise ValueError(
            "Use the permanent format YYYY-T-NNNNN, for example "
            f"{MEMBER_ID_EXAMPLE}."
        )

    if match.group("sequence") == RESERVED_MEMBER_ID_SEQUENCE:
        raise ValueError("The identifier 00000 is reserved for system use.")

    if is_admin is not None:
        expected_type = "2" if is_admin else "1"
        if match.group("account_type") != expected_type:
            account_name = "an administrator" if is_admin else "a member"
            raise ValueError(
                f"Use account type {expected_type} for {account_name} account."
            )

    return member_id
