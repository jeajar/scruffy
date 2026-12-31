"""Abstract email client interface for dependency inversion.

Implementations live in frameworks_and_drivers. EmailNotificationService depends
on this interface only, not on the concrete FastMail-based client.
"""

from abc import ABC, abstractmethod

from scruffy.domain.value_objects.media_type import MediaType
from scruffy.use_cases.dtos.digest_dto import DigestDTO, UserDTO
from scruffy.use_cases.dtos.media_info_dto import MediaInfoDTO


class IEmailClient(ABC):
    """Abstract interface for sending emails."""

    @abstractmethod
    def is_enabled(self) -> bool:
        """Whether emails are actually sent."""
        ...

    @abstractmethod
    async def send_deletion_notice(
        self,
        to_email: str,
        media: MediaInfoDTO,
        media_type: MediaType,
        tmdb_id: int | None,
    ) -> None:
        """Send deletion notice email."""
        ...

    @abstractmethod
    async def send_reminder_notice(
        self,
        to_email: str,
        media: MediaInfoDTO,
        days_left: int,
        request_id: int,
        *,
        extended: bool = False,
        extension_days: int = 0,
    ) -> None:
        """Send reminder notice email."""
        ...

    @abstractmethod
    async def send_digest(self, user: UserDTO, digest: DigestDTO) -> None:
        """Send the digest to one person, with a link to unsubscribe."""
        ...
