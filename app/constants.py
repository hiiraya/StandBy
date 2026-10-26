"""Shared constants.

Kept in one place so the user model, the forms, and the seed data agree on the
satellite names and the temporary password handed to new members.
"""

#: The satellite sites the ministry serves.
LOCATIONS = ("COG Dasma", "COG Silang", "COG Jabez", "COG Trece")

#: Password a newly added member signs in with, before choosing their own.
DEFAULT_MEMBER_PASSWORD = "member12345"
