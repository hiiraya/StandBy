"""Shared constants and permanent account-identity rules.

Kept in one place so the user model, web form, CLI, and seed data agree on the
satellite names, temporary password, and member-ID format.
"""

import re

#: The satellite sites the ministry serves.
LOCATIONS = ("COG Dasma", "COG Silang", "COG Jabez", "COG Trece")

#: Stable satellite code used in every permanent member ID.
SATELLITE_CODES = {
    "COG Dasma": "1",
    "COG Silang": "2",
    "COG Jabez": "3",
    "COG Trece": "4",
}

#: Password a newly added member signs in with, before choosing their own.
DEFAULT_MEMBER_PASSWORD = "member12345"

# Permanent member IDs use: graduation year - satellite code - four-digit
# satellite-local sequence. The first allocated account is 0001; 0000 remains
# reserved so an unset value cannot look like a valid identity.
MEMBER_ID_PATTERN = re.compile(
    r"^(?P<batch>20\d{2})-(?P<satellite>[1-4])-(?P<sequence>\d{4})$"
)
MEMBER_ID_EXAMPLE = "2025-1-0001"
RESERVED_MEMBER_ID_SEQUENCE = "0000"
MIN_GRADUATION_YEAR = 2000
MAX_GRADUATION_YEAR = 2099
MAX_MEMBER_ID_SEQUENCE = 9_999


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


def satellite_code_for_location(location):
    """Return the permanent ID code for one of the supported satellites."""
    normalized = (location or "").strip()
    try:
        return SATELLITE_CODES[normalized]
    except KeyError as exc:
        raise ValueError("Choose one of the configured satellite locations.") from exc


def normalize_member_id(value):
    """Return the canonical stored value for a supplied member ID."""
    return (value or "").strip()


def validate_permanent_member_id(value, *, location=None):
    """Validate and return a permanent ``YYYY-S-NNNN`` member ID.

    ``location`` is optional because an issued ID remains permanent even if a
    member later updates their current satellite. New-account paths pass the
    issuing location to ensure the middle code is correct.
    """
    member_id = normalize_member_id(value)
    match = MEMBER_ID_PATTERN.fullmatch(member_id)
    if not match:
        raise ValueError(
            "Use the permanent format YYYY-S-NNNN, for example "
            f"{MEMBER_ID_EXAMPLE}."
        )

    if match.group("sequence") == RESERVED_MEMBER_ID_SEQUENCE:
        raise ValueError("The identifier 0000 is reserved for system use.")

    if location is not None:
        expected_code = satellite_code_for_location(location)
        if match.group("satellite") != expected_code:
            raise ValueError(
                f"Use satellite code {expected_code} for {location}."
            )

    return member_id
