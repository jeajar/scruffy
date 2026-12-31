"""Use case for emailing the digest to its subscribers."""

import asyncio
import logging
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta

from scruffy.domain.services.retention_calculator import RetentionCalculator
from scruffy.domain.value_objects.email_kind import EmailKind
from scruffy.use_cases.check_media_requests_use_case import CheckMediaRequestsUseCase
from scruffy.use_cases.dtos.digest_dto import DigestDTO, DigestItemDTO, UserDTO
from scruffy.use_cases.interfaces.deletion_log_repository_interface import (
    DeletionLogRepositoryInterface,
)
from scruffy.use_cases.interfaces.email_opt_out_repository_interface import (
    EmailOptOutRepositoryInterface,
)
from scruffy.use_cases.interfaces.job_run_repository_interface import (
    JobRunRepositoryInterface,
)
from scruffy.use_cases.interfaces.notification_service_interface import (
    NotificationServiceInterface,
)
from scruffy.use_cases.interfaces.user_repository_interface import (
    UserRepositoryInterface,
)

logger = logging.getLogger(__name__)

# The next two times a digest is due, or None without a schedule
ScheduleTimes = Callable[[], tuple[datetime, datetime] | None]


class SendDigestUseCase:
    """Builds the digest and sends it."""

    def __init__(
        self,
        check_use_case: CheckMediaRequestsUseCase,
        retention_calculator: RetentionCalculator,
        user_repository: UserRepositoryInterface,
        email_opt_outs: EmailOptOutRepositoryInterface,
        deletion_log: DeletionLogRepositoryInterface,
        job_run_repository: JobRunRepositoryInterface,
        notification_service: NotificationServiceInterface,
        schedule_times: ScheduleTimes,
    ):
        self.check_use_case = check_use_case
        self.retention_calculator = retention_calculator
        self.user_repository = user_repository
        self.email_opt_outs = email_opt_outs
        self.deletion_log = deletion_log
        self.job_run_repository = job_run_repository
        self.notification_service = notification_service
        self.schedule_times = schedule_times
        # ponytail: in-process lock; several API workers would each send a digest
        self._lock = asyncio.Lock()

    async def execute(self) -> dict:
        """Send the digest to every subscriber and return the run summary.

        The summary's period_end is where the next digest's deletions start,
        provided at least one email was sent.
        """
        if self._lock.locked():
            raise RuntimeError("A digest is already being sent")
        async with self._lock:
            # Taken first: what is deleted during the run goes in the next one
            now = datetime.now(UTC)
            digest, failures = await self._build(now)
            sent = 0
            if not digest.is_empty:
                for user in await self._subscribers():
                    try:
                        await self.notification_service.send_digest(user, digest)
                        sent += 1
                    except Exception as e:
                        logger.error(
                            "Failed to send digest",
                            extra={"user_id": user.id, "error": str(e)},
                        )
                        failures.append(
                            {
                                "email": user.email,
                                "title": user.email,
                                "action": "digest",
                                "error": str(e),
                            }
                        )
        summary = {
            "period_end": now.isoformat(),
            "leaving": len(digest.leaving),
            "deleted": len(digest.deleted),
            "sent": sent,
            "failures": failures,
        }
        logger.info("Digest completed", extra={**summary, "failures": len(failures)})
        return summary

    async def preview(self, user: UserDTO) -> bool:
        """Send the current digest to one person only.

        Returns False, sending nothing, if it would be empty.
        """
        digest, _ = await self._build(datetime.now(UTC))
        if digest.is_empty:
            return False
        await self.notification_service.send_digest(user, digest)
        return True

    async def _subscribers(self) -> list[UserDTO]:
        users, opted_out = await asyncio.gather(
            self.user_repository.list_users(),
            asyncio.to_thread(self.email_opt_outs.opted_out, EmailKind.DIGEST),
        )
        return [user for user in users if user.id not in opted_out]

    async def _build(self, now: datetime) -> tuple[DigestDTO, list[dict]]:
        if not await asyncio.to_thread(self.notification_service.is_enabled):
            raise ValueError("Email is turned off")
        times = await asyncio.to_thread(self.schedule_times)
        if times is None:
            raise ValueError("The digest has no schedule")
        next_digest, following = times
        until = next_digest.date()
        since = await asyncio.to_thread(self._last_period_end)
        if since is None:
            since = now - (following - next_digest)

        failures: list[dict] = []
        results = await self.check_use_case.execute_with_retention(
            self.retention_calculator, failures
        )
        # Same local calendar as reminders and the web UI
        today = date.today()
        leaving = [
            DigestItemDTO(
                title=r.media.title,
                seasons=r.media.seasons,
                poster=r.media.poster,
                date=today + timedelta(days=max(r.retention.days_left, 0)),
                requester_email=r.request.user_email,
            )
            for r in results
        ]
        deleted = [
            DigestItemDTO(
                title=entry.deletion.title,
                seasons=entry.deletion.seasons,
                poster=entry.deletion.poster,
                date=entry.deleted_at.astimezone().date(),
                requester_email=entry.deletion.user_email,
            )
            for entry in await asyncio.to_thread(
                self.deletion_log.list_between, since, now
            )
        ]
        return (
            DigestDTO(
                since=since.astimezone().date(),
                until=until,
                # Includes the next digest's own day: a clean-up may run before
                # it, and listing a title twice beats never announcing it
                leaving=sorted(
                    (item for item in leaving if item.date <= until),
                    key=lambda item: (item.date, item.title),
                ),
                deleted=deleted,
            ),
            failures,
        )

    def _last_period_end(self) -> datetime | None:
        """End of the period covered by the last digest anyone received."""
        runs, _ = self.job_run_repository.list_runs(limit=None, job_type="digest")
        for run in runs:
            if run.summary and run.summary.get("sent"):
                return datetime.fromisoformat(run.summary["period_end"])
        return None
