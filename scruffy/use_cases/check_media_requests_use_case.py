"""Use case for checking media requests and their status."""

import asyncio
import logging
from datetime import datetime

from scruffy.domain.services.retention_calculator import RetentionCalculator
from scruffy.domain.value_objects.media_status import MediaStatus
from scruffy.use_cases.dtos.media_check_result_dto import (
    MediaCheckResultDTO,
    RetentionResultDTO,
)
from scruffy.use_cases.interfaces.extension_repository_interface import (
    ExtensionRepositoryInterface,
)
from scruffy.use_cases.interfaces.media_repository_interface import (
    MediaRepositoryInterface,
)
from scruffy.use_cases.interfaces.notification_service_interface import (
    NotificationServiceInterface,
)
from scruffy.use_cases.interfaces.reminder_repository_interface import (
    ReminderRepositoryInterface,
)
from scruffy.use_cases.interfaces.request_repository_interface import (
    RequestRepositoryInterface,
)
from scruffy.use_cases.mappers import map_media_dto_to_entity, map_request_dto_to_entity

logger = logging.getLogger(__name__)


class CheckMediaRequestsUseCase:
    """Orchestrates checking all media requests."""

    def __init__(
        self,
        request_repository: RequestRepositoryInterface,
        media_repository: MediaRepositoryInterface,
        extension_repository: ExtensionRepositoryInterface | None = None,
        reminder_repository: ReminderRepositoryInterface | None = None,
        notification_service: NotificationServiceInterface | None = None,
    ):
        """Initialize with required repositories."""
        self.request_repository = request_repository
        self.media_repository = media_repository
        self.extension_repository = extension_repository
        self.reminder_repository = reminder_repository
        self.notification_service = notification_service
        logger.debug("Initialized CheckMediaRequestsUseCase")

    async def execute_with_retention(
        self,
        retention_calculator: RetentionCalculator,
        failures: list[dict] | None = None,
    ) -> list[MediaCheckResultDTO]:
        """Check all media requests and return DTOs with retention information.

        Requests whose media lookup fails are left out of the result and, if a
        failures list is given, appended to it.
        """
        logger.info("Checking media requests with retention info")
        request_dtos = await self.request_repository.get_requests()

        # Extensions, and extension_days for the retention calculation
        extended: dict[int, datetime] = {}
        extension_days = 0
        if self.extension_repository is not None:
            extended, extension_days = await asyncio.gather(
                asyncio.to_thread(self.extension_repository.get_extension_dates),
                asyncio.to_thread(self.extension_repository.get_extension_days),
            )

        # Convert DTOs to entities for business logic
        requests = [map_request_dto_to_entity(dto) for dto in request_dtos]

        # Filter to only available or partially available requests
        to_check = [
            req
            for req in requests
            if req.media_status
            in [MediaStatus.PARTIALLY_AVAILABLE, MediaStatus.AVAILABLE]
        ]
        logger.debug(
            "Filtered requests for retention check",
            extra={"to_check": len(to_check)},
        )

        coros = [
            self.media_repository.get_media(
                req.external_service_id, req.media_type, req.seasons
            )
            for req in to_check
        ]
        gathered = await asyncio.gather(*coros, return_exceptions=True)

        available = []
        for req, outcome in zip(to_check, gathered, strict=True):
            if isinstance(outcome, BaseException):
                logger.error(
                    "Failed to process media for retention",
                    extra={
                        "request_id": req.request_id,
                        "error": str(outcome),
                    },
                )
                if failures is not None:
                    failures.append(
                        {
                            "request_id": req.request_id,
                            "email": req.user_email,
                            "title": f"request {req.request_id}",
                            "action": "lookup",
                            "error": str(outcome),
                        }
                    )
                continue
            media = map_media_dto_to_entity(outcome)
            if media.is_available():
                available.append((req, outcome, media))

        sent_at: dict[int, datetime] = {}
        if self.reminder_repository is not None and available:
            sent_at = await asyncio.to_thread(
                self.reminder_repository.get_reminder_dates,
                [req.request_id for req, _, _ in available],
            )

        # Deletion waits for a reminder only if one can be sent and recorded
        notices_enabled = (
            self.reminder_repository is not None
            and self.notification_service is not None
            and await asyncio.to_thread(self.notification_service.is_enabled)
        )
        dtos_by_id = {dto.request_id: dto for dto in request_dtos}

        final_result = []
        for req, media_dto, media in available:
            is_extended = req.request_id in extended
            retention = retention_calculator.evaluate(
                media,
                extension_days=extension_days if is_extended else 0,
                extended_at=extended.get(req.request_id),
                notice_required=notices_enabled and bool(req.user_email),
                notice_sent_at=sent_at.get(req.request_id),
            )
            logger.debug(
                "Evaluated retention for media",
                extra={
                    "request_id": req.request_id,
                    "title": media.title,
                    "days_left": retention.days_left,
                    "verdict": retention.verdict.value,
                    "extended": is_extended,
                },
            )
            final_result.append(
                MediaCheckResultDTO(
                    request=dtos_by_id[req.request_id],
                    media=media_dto,
                    retention=RetentionResultDTO(
                        remind=retention.remind,
                        delete=retention.delete,
                        days_left=retention.days_left,
                        extended=is_extended,
                        reminder_sent=retention.notified,
                    ),
                )
            )

        logger.info(
            "Completed retention check",
            extra={"results_count": len(final_result)},
        )
        return final_result
