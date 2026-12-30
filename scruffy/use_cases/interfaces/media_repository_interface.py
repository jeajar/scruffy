from abc import ABC, abstractmethod

from scruffy.domain.value_objects.media_type import MediaType
from scruffy.use_cases.dtos.media_info_dto import MediaInfoDTO


class MediaNotFoundError(Exception):
    """The media manager has no media with that ID."""


class MediaRepositoryInterface(ABC):
    """Abstract interface for fetching media information."""

    @abstractmethod
    async def get_media(
        self, external_service_id: int, media_type: MediaType, seasons: list[int]
    ) -> MediaInfoDTO:
        """Get media by external service ID. Raises MediaNotFoundError."""
        pass

    @abstractmethod
    async def delete_media(
        self, external_service_id: int, media_type: MediaType, seasons: list[int]
    ) -> None:
        """Delete media by external service ID. Already gone is success."""
        pass
