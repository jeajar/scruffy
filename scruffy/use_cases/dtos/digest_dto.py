"""DTOs for the digest."""

from dataclasses import dataclass
from datetime import date, datetime

from scruffy.use_cases.dtos.pending_deletion_dto import PendingDeletionDTO


@dataclass(frozen=True)
class UserDTO:
    """Someone with access to the library."""

    id: int
    email: str


@dataclass(frozen=True)
class LoggedDeletionDTO:
    """A deletion that finished."""

    deletion: PendingDeletionDTO
    deleted_at: datetime


@dataclass(frozen=True)
class DigestItemDTO:
    """One request in a digest, with its expected or actual deletion date."""

    title: str
    seasons: list[int]
    poster: str
    date: date
    requester_email: str | None

    def requested_by(self, email: str) -> bool:
        return (self.requester_email or "").lower() == email.lower()


@dataclass(frozen=True)
class DigestDTO:
    """What is leaving up to `until`, and what was deleted from `since` on."""

    since: date
    until: date
    leaving: list[DigestItemDTO]
    deleted: list[DigestItemDTO]

    @property
    def is_empty(self) -> bool:
        return not self.leaving and not self.deleted
