from enum import StrEnum


class EmailKind(StrEnum):
    """The emails a person can turn off."""

    REMINDER = "reminder"
    DELETION = "deletion"
    DIGEST = "digest"
