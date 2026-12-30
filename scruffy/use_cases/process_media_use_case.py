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
        lookup_failures: list[dict] = []
        results = await self.check_use_case.execute_with_retention(
            self.retention_calculator, lookup_failures
        )

        # Unfinished deletions: available media goes through the normal rules
        # below; the rest no longer shows up there and is finished directly.
        evaluated = {r.request.request_id: r for r in results}
        retries = []
        pending_ids = set()
        for pending in await self.delete_media_use_case.pending():
            pending_ids.add(pending.request_id)
            current = evaluated.get(pending.request_id)
            if current is None:
                retries.append(pending)
            elif not current.retention.delete:
                await self.delete_media_use_case.discard(pending.request_id)

        to_handle = [r for r in results if r.retention.remind or r.retention.delete]
        outcomes = await asyncio.gather(
            *[self._handle_result(r) for r in to_handle], return_exceptions=True
        )
        retried = await asyncio.gather(
            *[self.delete_media_use_case.retry(p) for p in retries],
            return_exceptions=True,
        )

        summary: dict[str, list[dict]] = {
            "reminders_sent": [],
            "needs_attention": [],
            "deletions": [],
            # A failed lookup is expected for a deletion being finished
            "failures": [
                {k: v for k, v in failure.items() if k != "request_id"}
                for failure in lookup_failures
                if failure["request_id"] not in pending_ids
            ],
        }
        for pending, outcome in zip(retries, retried, strict=True):
            if outcome is None:
                continue
            item = {"email": pending.user_email, "title": pending.title}
            self._record_deletion(summary, item, outcome)
        for result, outcome in zip(to_handle, outcomes, strict=True):
            item = {"email": result.request.user_email, "title": result.media.title}
            deleting = result.retention.delete
            if deleting:
                self._record_deletion(summary, item, outcome)
            elif isinstance(outcome, BaseException):
                logger.error("Reminder failed", extra={**item, "error": str(outcome)})
                summary["failures"].append(
                    {**item, "action": "reminder", "error": str(outcome)}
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

    @staticmethod
    def _record_deletion(
        summary: dict[str, list[dict]], item: dict, outcome: bool | BaseException
    ) -> None:
        if isinstance(outcome, BaseException):
            logger.error("Deletion failed", extra={**item, "error": str(outcome)})
            summary["failures"].append(
                {**item, "action": "deletion", "error": str(outcome)}
            )
            return
        summary["deletions"].append(item)
        if not outcome:
            summary["failures"].append(
                {**item, "action": "deletion notice", "error": "not sent"}
            )

    async def _handle_result(self, result: MediaCheckResultDTO) -> bool:
        """Carry out the single action a result calls for."""
        request = map_request_dto_to_entity(result.request)
        media = map_media_dto_to_entity(result.media)
        if result.retention.delete:
            return await self.delete_media_use_case.execute(request, media)
        if result.retention.reminder_sent:
            return False
        return await self.send_reminder_use_case.execute(
            request,
            media,
            result.retention.days_left,
            extended=result.retention.extended,
            extension_days=result.retention.extension_days,
        )
