"""Use case for deleting media and sending notifications."""

import logging

from scruffy.domain.entities.media import Media
from scruffy.domain.entities.media_request import MediaRequest
from scruffy.use_cases.interfaces.media_repository_interface import (
    MediaRepositoryInterface,
)
from scruffy.use_cases.interfaces.notification_service_interface import (
    NotificationServiceInterface,
)
from scruffy.use_cases.interfaces.request_repository_interface import (
    RequestRepositoryInterface,
)
from scruffy.use_cases.mappers import map_media_entity_to_dto

logger = logging.getLogger(__name__)


class DeleteMediaUseCase:
    """Handles media deletion."""

    def __init__(
        self,
        media_repository: MediaRepositoryInterface,
        request_repository: RequestRepositoryInterface,
        notification_service: NotificationServiceInterface,
    ):
        """Initialize with required dependencies."""
        self.media_repository = media_repository
        self.request_repository = request_repository
        self.notification_service = notification_service
        logger.debug("Initialized DeleteMediaUseCase")

    async def execute(self, request: MediaRequest, media: Media) -> bool:
        """Delete media, then notify. Returns False if only the notice failed.

        The media manager goes first: if it fails, the Seerr request survives
        and the next run retries.
        """
        logger.info(
            "Starting media deletion",
            extra={
                "request_id": request.request_id,
                "media_id": request.media_id,
                "title": media.title,
                "media_type": str(request.media_type),
                "user_email": request.user_email,
                "size_on_disk": media.size_on_disk,
            },
        )

        await self.media_repository.delete_media(
            request.external_service_id, request.media_type, request.seasons
        )
        await self.request_repository.delete_request(request.request_id)
        await self.request_repository.delete_media(request.media_id)

        logger.info(
            "Media deletion completed",
            extra={"request_id": request.request_id, "title": media.title},
        )
        if not request.user_email:
            return True
        try:
            await self.notification_service.send_deletion_notice(
                request.user_email, map_media_entity_to_dto(media)
            )
        except Exception as e:
            logger.error(
                "Failed to send deletion notice",
                extra={"request_id": request.request_id, "error": str(e)},
            )
            return False
        return True
