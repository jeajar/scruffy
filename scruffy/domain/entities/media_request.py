from dataclasses import dataclass
from datetime import datetime

from scruffy.domain.value_objects.media_status import MediaStatus
from scruffy.domain.value_objects.media_type import MediaType
from scruffy.domain.value_objects.request_status import RequestStatus


@dataclass(frozen=True)
class MediaRequest:
    """Core business entity representing a media request."""

    user_id: int
    user_email: str
    media_type: MediaType
    request_id: int
    request_status: RequestStatus
    updated_at: datetime
    media_status: MediaStatus
    external_service_id: int | None
    seasons: list[int]
    tmdb_id: int | None = None

    @property
    def is_approved(self) -> bool:
        """Whether the request got past approval. Scruffy ignores it otherwise."""
        return self.request_status in (RequestStatus.APPROVED, RequestStatus.COMPLETED)
