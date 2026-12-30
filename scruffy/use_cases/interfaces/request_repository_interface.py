from abc import ABC, abstractmethod

from scruffy.domain.value_objects.media_type import MediaType
from scruffy.use_cases.dtos.media_info_dto import MediaInfoDTO
from scruffy.use_cases.dtos.request_dto import RequestDTO


class RequestRepositoryInterface(ABC):
    """Abstract interface for managing media requests."""

    @abstractmethod
    async def get_request(self, request_id: int) -> RequestDTO | None:
        """Get a single request by ID. Returns None if not found."""
        pass

    @abstractmethod
    async def get_requests(self) -> list[RequestDTO]:
        """Get all media requests. Filtering by status happens in the use case layer."""
        pass

    @abstractmethod
    async def get_media_details(
        self, tmdb_id: int, media_type: MediaType, seasons: list[int]
    ) -> MediaInfoDTO:
        """Describe media the media manager does not have yet."""
        pass

    @abstractmethod
    async def delete_request(self, request_id: int) -> None:
        """Delete one request, leaving any others for the same title.

        Already gone is success.
        """
        pass

    @abstractmethod
    async def status(self) -> bool:
        """Check if the repository connection is valid."""
        pass
