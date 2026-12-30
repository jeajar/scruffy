"""Main orchestration use case for processing media requests."""

import asyncio
import logging
from collections.abc import Callable

from scruffy.domain.services.retention_calculator import RetentionCalculator
from scruffy.domain.value_objects.retention_policy import RetentionPolicy
from scruffy.use_cases.check_media_requests_use_case import CheckMediaRequestsUseCase
from scruffy.use_cases.delete_media_use_case import DeleteMediaUseCase
from scruffy.use_cases.dtos.media_check_result_dto import MediaCheckResultDTO
from scruffy.use_cases.mappers import map_media_dto_to_entity, map_request_dto_to_entity
from scruffy.use_cases.send_reminder_use_case import SendReminderUseCase

logger = logging.getLogger(__name__)


class ProcessMediaUseCase:
    """Main orchestration use case for processing media."""

    def __init__(
        self,
        check_use_case: CheckMediaRequestsUseCase,
        send_reminder_use_case: SendReminderUseCase,
        delete_media_use_case: DeleteMediaUseCase,
        retention_policy_or_provider: RetentionPolicy | Callable[[], RetentionPolicy],
    ):
        """Initialize with required use cases and policy (or policy provider)."""
        self.check_use_case = check_use_case
        self.send_reminder_use_case = send_reminder_use_case
        self.delete_media_use_case = delete_media_use_case
        self.retention_calculator = RetentionCalculator(retention_policy_or_provider)
        policy = (
            retention_policy_or_provider
            if isinstance(retention_policy_or_provider, RetentionPolicy)
            else retention_policy_or_provider()
        )
        logger.debug(
            "Initialized ProcessMediaUseCase",
            extra={
                "retention_days": policy.retention_days,
                "reminder_days": policy.reminder_days,
            },
        )

    async def execute(self) -> dict:
        """Process all media requests and take appropriate actions.

        Returns summary dict with:
        - reminders_sent: items for which an email was actually sent this run
        - needs_attention: items due for a reminder with no email this run
        - deletions: items that were deleted
        - failures: actions (or deletion notices) that failed
        """
        logger.info("Starting media processing")
        results = await self.check_use_case.execute_with_retention(
            self.retention_calculator
        )
        to_handle = [r for r in results if r.retention.remind or r.retention.delete]
        outcomes = await asyncio.gather(
            *[self._handle_result(r) for r in to_handle], return_exceptions=True
        )

        summary: dict[str, list[dict]] = {
            "reminders_sent": [],
            "needs_attention": [],
            "deletions": [],
            "failures": [],
        }
        for result, outcome in zip(to_handle, outcomes, strict=True):
            item = {"email": result.request.user_email, "title": result.media.title}
            deleting = result.retention.delete
            if isinstance(outcome, BaseException):
                action = "deletion" if deleting else "reminder"
                logger.error(
                    "Process media action failed",
                    extra={**item, "action": action, "error": str(outcome)},
                )
                summary["failures"].append(
                    {**item, "action": action, "error": str(outcome)}
                )
            elif deleting:
                summary["deletions"].append(item)
                if not outcome:
                    summary["failures"].append(
                        {**item, "action": "deletion notice", "error": "not sent"}
                    )
            else:
                key = "reminders_sent" if outcome else "needs_attention"
                summary[key].append({**item, "days_left": result.retention.days_left})

        logger.info(
            "Media processing completed",
            extra={
                "total_processed": len(results),
                **{key: len(entries) for key, entries in summary.items()},
            },
        )
        return summary

    async def _handle_result(self, result: MediaCheckResultDTO) -> bool:
        """Carry out the single action a result calls for."""
        request = map_request_dto_to_entity(result.request)
        media = map_media_dto_to_entity(result.media)
        if result.retention.delete:
            return await self.delete_media_use_case.execute(request, media)
        if result.retention.reminder_sent:
            return False
        return await self.send_reminder_use_case.execute(
            request, media, result.retention.days_left
        )
