"""Use case for sending reminder notifications."""

import asyncio
import logging

from scruffy.domain.entities.media import Media
from scruffy.domain.entities.media_request import MediaRequest
from scruffy.domain.value_objects.email_kind import EmailKind
from scruffy.use_cases.interfaces.email_opt_out_repository_interface import (
    EmailOptOutRepositoryInterface,
)
from scruffy.use_cases.interfaces.notification_service_interface import (
    NotificationServiceInterface,
)
from scruffy.use_cases.interfaces.reminder_repository_interface import (
    ReminderRepositoryInterface,
)
from scruffy.use_cases.mappers import map_media_entity_to_dto

logger = logging.getLogger(__name__)


class SendReminderUseCase:
    """Handles sending reminder notifications."""

    def __init__(
        self,
        reminder_repository: ReminderRepositoryInterface,
        notification_service: NotificationServiceInterface,
        email_opt_outs: EmailOptOutRepositoryInterface,
    ):
        """Initialize with required dependencies."""
        self.reminder_repository = reminder_repository
        self.notification_service = notification_service
        self.email_opt_outs = email_opt_outs
        logger.debug("Initialized SendReminderUseCase")

    async def execute(
        self,
        request: MediaRequest,
        media: Media,
        days_left: int,
        *,
        extended: bool = False,
        extension_days: int = 0,
    ) -> bool:
        """Send a reminder. Returns False if it cannot be or is not wanted.

        The caller decides one is due. It is recorded only after a real send,
        because the record is what permits deletion later.
        """
        if not request.user_email or not await asyncio.to_thread(
            self.notification_service.is_enabled
        ):
            return False
        if request.user_id in await asyncio.to_thread(
            self.email_opt_outs.opted_out, EmailKind.REMINDER
        ):
            return False

        logger.info(
            "Sending reminder notification",
            extra={
                "request_id": request.request_id,
                "title": media.title,
                "user_email": request.user_email,
                "days_left": days_left,
            },
        )
        await self.notification_service.send_reminder_notice(
            request.user_email,
            map_media_entity_to_dto(media),
            days_left,
            request.request_id,
            extended=extended,
            extension_days=extension_days,
        )
        await asyncio.to_thread(
            self.reminder_repository.add_reminder,
            request.request_id,
            request.user_id,
        )
        return True
