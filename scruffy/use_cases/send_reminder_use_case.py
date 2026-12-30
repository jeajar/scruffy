"""Use case for sending reminder notifications."""

import asyncio
import logging

from scruffy.domain.entities.media import Media
from scruffy.domain.entities.media_request import MediaRequest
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
    ):
        """Initialize with required dependencies."""
        self.reminder_repository = reminder_repository
        self.notification_service = notification_service
        logger.debug("Initialized SendReminderUseCase")

    async def execute(
        self, request: MediaRequest, media: Media, days_left: int
    ) -> bool:
        """Send a reminder if one is due. Returns True only if sent now.

        The reminder is recorded only after a real send, because the record
        is what permits deletion later.
        """
        if await asyncio.to_thread(
            self.reminder_repository.has_reminder, request.request_id
        ):
            logger.debug(
                "Reminder already sent, skipping",
                extra={"request_id": request.request_id},
            )
            return False
        if not request.user_email or not await asyncio.to_thread(
            self.notification_service.is_enabled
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
        )
        await asyncio.to_thread(
            self.reminder_repository.add_reminder,
            request.request_id,
            request.user_id,
        )
        return True
