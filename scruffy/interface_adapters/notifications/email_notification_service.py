from scruffy.domain.value_objects.media_type import MediaType
from scruffy.interface_adapters.interfaces.email_client_interface import IEmailClient
from scruffy.use_cases.dtos.digest_dto import DigestDTO, UserDTO
from scruffy.use_cases.dtos.media_info_dto import MediaInfoDTO
from scruffy.use_cases.interfaces.notification_service_interface import (
    NotificationServiceInterface,
)


class EmailNotificationService(NotificationServiceInterface):
    """Email notification service implementing NotificationServiceInterface."""

    def __init__(self, email_client: IEmailClient):
        """Initialize with email client."""
        self.email_client = email_client

    def is_enabled(self) -> bool:
        """Whether notices are actually delivered."""
        return self.email_client.is_enabled()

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
        """Send a reminder notification to the user."""
        await self.email_client.send_reminder_notice(
            user_email,
            media_dto,
            days_left,
            request_id,
            extended=extended,
            extension_days=extension_days,
        )

    async def send_deletion_notice(
        self,
        user_email: str,
        media_dto: MediaInfoDTO,
        media_type: MediaType,
        tmdb_id: int | None,
    ) -> None:
        """Send a deletion notification to the user."""
        await self.email_client.send_deletion_notice(
            user_email, media_dto, media_type, tmdb_id
        )

    async def send_digest(self, user: UserDTO, digest: DigestDTO) -> None:
        """Send the digest to one person."""
        await self.email_client.send_digest(user, digest)
