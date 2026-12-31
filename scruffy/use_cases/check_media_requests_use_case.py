"""Use case for checking media requests and their status."""

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime

from scruffy.domain.services.retention_calculator import RetentionCalculator
from scruffy.domain.value_objects.email_kind import EmailKind
from scruffy.domain.value_objects.media_status import MediaStatus
from scruffy.use_cases.dtos.media_check_result_dto import (
    MediaCheckResultDTO,
    ProcessingRequestDTO,
    RequestListDTO,
    RetentionResultDTO,
)
from scruffy.use_cases.dtos.media_info_dto import MediaInfoDTO
from scruffy.use_cases.dtos.request_dto import RequestDTO
from scruffy.use_cases.interfaces.email_opt_out_repository_interface import (
    EmailOptOutRepositoryInterface,
)
from scruffy.use_cases.interfaces.extension_repository_interface import (
    ExtensionRepositoryInterface,
)
from scruffy.use_cases.interfaces.media_repository_interface import (
    MediaNotFoundError,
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

_AVAILABLE_STATUSES = frozenset(
    {MediaStatus.PARTIALLY_AVAILABLE, MediaStatus.AVAILABLE}
)
_PROCESSING_STATUSES = frozenset(
    {MediaStatus.UNKNOWN, MediaStatus.PENDING, MediaStatus.PROCESSING}
)


@dataclass(frozen=True)
class _LookedUp:
    available: list[tuple[RequestDTO, MediaInfoDTO]]
    incomplete: list[ProcessingRequestDTO]
    failures: list[dict]


def _lookup_failure(dto: RequestDTO, error: BaseException) -> dict:
    logger.error(
        "Failed to look up media",
        extra={"request_id": dto.request_id, "error": str(error)},
    )
    return {
        "request_id": dto.request_id,
        "email": dto.user_email,
        "title": f"request {dto.request_id}",
        "action": "lookup",
        "error": str(error),
    }


class CheckMediaRequestsUseCase:
    """Orchestrates checking all media requests."""

    def __init__(
        self,
        request_repository: RequestRepositoryInterface,
        media_repository: MediaRepositoryInterface,
        extension_repository: ExtensionRepositoryInterface | None = None,
        reminder_repository: ReminderRepositoryInterface | None = None,
        notification_service: NotificationServiceInterface | None = None,
        email_opt_outs: EmailOptOutRepositoryInterface | None = None,
    ):
        """Initialize with required repositories."""
        self.request_repository = request_repository
        self.media_repository = media_repository
        self.extension_repository = extension_repository
        self.reminder_repository = reminder_repository
        self.notification_service = notification_service
        self.email_opt_outs = email_opt_outs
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
        looked_up = await self._look_up(await self._approved(_AVAILABLE_STATUSES))
        if failures is not None:
            failures.extend(looked_up.failures)
        return await self._evaluate(looked_up.available, retention_calculator)

    async def list_requests(
        self, retention_calculator: RetentionCalculator
    ) -> RequestListDTO:
        """List every approved request, including those still processing.

        Processing requests are returned apart from the rest, so nothing that
        acts on retention can pick them up.
        """
        requests = await self._approved(_AVAILABLE_STATUSES | _PROCESSING_STATUSES)
        waiting = [r for r in requests if r.media_status in _PROCESSING_STATUSES]
        looked_up, described = await asyncio.gather(
            self._look_up(
                [r for r in requests if r.media_status in _AVAILABLE_STATUSES]
            ),
            asyncio.gather(
                *[self._describe(r) for r in waiting], return_exceptions=True
            ),
        )
        processing = list(looked_up.incomplete)
        failures = list(looked_up.failures)
        for dto, outcome in zip(waiting, described, strict=True):
            if isinstance(outcome, BaseException):
                failures.append(_lookup_failure(dto, outcome))
            else:
                processing.append(ProcessingRequestDTO(dto, outcome))
        return RequestListDTO(
            tracked=await self._evaluate(looked_up.available, retention_calculator),
            processing=processing,
            failures=failures,
        )

    async def _approved(self, statuses: frozenset[MediaStatus]) -> list[RequestDTO]:
        """Approved requests whose media has one of the given statuses."""
        return [
            dto
            for dto in await self.request_repository.get_requests()
            if dto.media_status in statuses
            and map_request_dto_to_entity(dto).is_approved
        ]

    async def _get_media(self, dto: RequestDTO) -> MediaInfoDTO:
        if dto.external_service_id is None:
            raise MediaNotFoundError("Not in the media manager")
        return await self.media_repository.get_media(
            dto.external_service_id,
            map_request_dto_to_entity(dto).media_type,
            dto.seasons,
        )

    async def _describe(self, dto: RequestDTO) -> MediaInfoDTO:
        """Media details for a request that may not be in the media manager yet."""
        try:
            return await self._get_media(dto)
        except MediaNotFoundError:
            if dto.tmdb_id is None:
                raise
            return await self.request_repository.get_media_details(
                dto.tmdb_id, map_request_dto_to_entity(dto).media_type, dto.seasons
            )

    async def _look_up(self, dtos: list[RequestDTO]) -> "_LookedUp":
        """Fetch media for each request, sorting out incomplete and failed ones."""
        result = _LookedUp([], [], [])
        outcomes = await asyncio.gather(
            *[self._get_media(dto) for dto in dtos], return_exceptions=True
        )
        for dto, outcome in zip(dtos, outcomes, strict=True):
            if isinstance(outcome, BaseException):
                result.failures.append(_lookup_failure(dto, outcome))
            elif map_media_dto_to_entity(outcome).is_available():
                result.available.append((dto, outcome))
            else:
                result.incomplete.append(ProcessingRequestDTO(dto, outcome))
        return result

    async def _evaluate(
        self,
        available: list[tuple[RequestDTO, MediaInfoDTO]],
        retention_calculator: RetentionCalculator,
    ) -> list[MediaCheckResultDTO]:
        """Apply the retention rules to requests with available media."""
        # Extensions, and extension_days for the retention calculation
        extended: dict[int, datetime] = {}
        extension_days = 0
        if self.extension_repository is not None:
            extended, extension_days = await asyncio.gather(
                asyncio.to_thread(self.extension_repository.get_extension_dates),
                asyncio.to_thread(self.extension_repository.get_extension_days),
            )

        sent_at: dict[int, datetime] = {}
        if self.reminder_repository is not None and available:
            sent_at = await asyncio.to_thread(
                self.reminder_repository.get_reminder_dates,
                [req.request_id for req, _ in available],
            )

        # Deletion waits for a reminder only if one can be sent and recorded
        notices_enabled = (
            self.reminder_repository is not None
            and self.notification_service is not None
            and await asyncio.to_thread(self.notification_service.is_enabled)
        )

        no_reminders: set[int] = set()
        if notices_enabled and self.email_opt_outs is not None:
            no_reminders = await asyncio.to_thread(
                self.email_opt_outs.opted_out, EmailKind.REMINDER
            )
        final_result = []
        for req, media_dto in available:
            media = map_media_dto_to_entity(media_dto)
            is_extended = req.request_id in extended
            notices = notices_enabled and bool(req.user_email)
            waived = req.user_id in no_reminders
            retention = retention_calculator.evaluate(
                media,
                extension_days=extension_days if is_extended else 0,
                extended_at=extended.get(req.request_id),
                notice_required=notices and not waived,
                notice_waived=notices and waived,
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
                    request=req,
                    media=media_dto,
                    retention=RetentionResultDTO(
                        remind=retention.remind,
                        delete=retention.delete,
                        days_left=retention.days_left,
                        extended=is_extended,
                        reminder_sent=retention.notified,
                        extension_days=extension_days,
                    ),
                )
            )

        logger.info(
            "Completed retention check",
            extra={"results_count": len(final_result)},
        )
        return final_result
