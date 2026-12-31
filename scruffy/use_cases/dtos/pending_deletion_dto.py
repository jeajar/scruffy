"""DTO for a deletion that has started but not finished."""

from dataclasses import dataclass

from scruffy.domain.value_objects.media_type import MediaType


@dataclass(frozen=True)
class PendingDeletionDTO:
    """Everything needed to finish a deletion without the original request."""

    request_id: int
    user_email: str
    media_type: MediaType
    external_service_id: int
    seasons: list[int]
    title: str
    poster: str
    tmdb_id: int | None = None  # absent from rows written before 0.9.1
    user_id: int | None = None  # absent from rows written before 0.10.0
