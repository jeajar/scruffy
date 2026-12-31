from abc import ABC, abstractmethod

from scruffy.domain.value_objects.media_type import MediaType
from scruffy.use_cases.dtos.digest_dto import DigestDTO, UserDTO
from scruffy.use_cases.dtos.media_info_dto import MediaInfoDTO


class NotificationServiceInterface(ABC):
    """Abstract interface for sending notifications."""

    @abstractmethod
    def is_enabled(self) -> bool:
        """Whether notices are actually delivered."""
        pass

    @abstractmethod
    async def send_reminder_notice(
        self,
        user_email: str,
        media_dto: MediaInfoDTO,
        days_left: int,
        request_id: int,
        *,
        extended: bool = False,
        extension_days: int = 0,
    ) -> None:
        """Send a reminder notification to the user.

        extended: the request's one extension is already used.
        extension_days: what an extension adds.
        """
        pass

    @abstractmethod
    async def send_deletion_notice(
        self,
        user_email: str,
        media_dto: MediaInfoDTO,
        media_type: MediaType,
        tmdb_id: int | None,
    ) -> None:
        """Send a deletion notification to the user."""
        pass

    @abstractmethod
    async def send_digest(self, user: UserDTO, digest: DigestDTO) -> None:
        """Send the digest to one person."""
        pass
