"""When jobs run: the saved schedules and the live jobs they stand for."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import Engine
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from scruffy.frameworks_and_drivers.database.schedule_model import ScheduleJobModel
from scruffy.use_cases.dtos.job_run_dto import JobResultDTO

logger = logging.getLogger(__name__)


class ScheduleNotFoundError(Exception):
    """No schedule has that ID."""


class ScheduleExistsError(Exception):
    """The job already has a schedule."""


def parse_cron(expression: str) -> CronTrigger:
    """Raises ValueError for anything that would never run."""
    try:
        trigger = CronTrigger.from_crontab(expression)
    except ValueError as e:
        raise ValueError(f"Invalid cron expression: {e}") from e
    if trigger.get_next_fire_time(None, datetime.now(UTC)) is None:
        raise ValueError("Invalid cron expression: that date never occurs")
    return trigger


def _live_id(schedule_id: int | None) -> str:
    return f"schedule-{schedule_id}"


class Schedules:
    """Every change is saved and, between start and stop, applied to the live job."""

    def __init__(
        self, engine: Engine, run_job: Callable[[str], Awaitable[JobResultDTO]]
    ):
        self._engine = engine
        self._run_job = run_job
        self._scheduler: AsyncIOScheduler | None = None
        # Keeps saved and live in the same order when two changes overlap
        self._lock = asyncio.Lock()

    def start(self) -> None:
        """Start running jobs on their schedules. Needs a running event loop."""
        # The default grace of a second lets a busy server skip a monthly job
        self._scheduler = AsyncIOScheduler(job_defaults={"misfire_grace_time": 3600})
        for row in self._list():
            try:
                self._apply(row)
            except ValueError as e:
                # Saved before expressions were checked
                logger.warning(
                    "Failed to load schedule",
                    extra={"schedule_id": row.id, "error": str(e)},
                )
        self._scheduler.start()
        logger.info("Background scheduler started")

    def stop(self) -> None:
        if self._scheduler is not None:
            self._scheduler.shutdown(wait=False)
            self._scheduler = None
            logger.info("Background scheduler shut down")

    async def all(self) -> list[ScheduleJobModel]:
        return await asyncio.to_thread(self._list)

    async def get(self, schedule_id: int) -> ScheduleJobModel:
        """Raises ScheduleNotFoundError."""
        return await asyncio.to_thread(self._get, schedule_id)

    async def create(
        self, job_type: str, cron_expression: str, enabled: bool = True
    ) -> ScheduleJobModel:
        """Raises ScheduleExistsError, or ValueError for the expression."""
        row = ScheduleJobModel(
            job_type=job_type, cron_expression=cron_expression, enabled=enabled
        )
        async with self._lock:
            return await self._save(row)

    async def update(
        self,
        schedule_id: int,
        *,
        job_type: str | None = None,
        cron_expression: str | None = None,
        enabled: bool | None = None,
    ) -> ScheduleJobModel:
        """Change what is given. Raises like get and create."""
        async with self._lock:
            row = await self.get(schedule_id)
            if job_type is not None:
                row.job_type = job_type
            if cron_expression is not None:
                row.cron_expression = cron_expression
            if enabled is not None:
                row.enabled = enabled
            row.updated_at = datetime.now(UTC)
            return await self._save(row)

    async def delete(self, schedule_id: int) -> None:
        """Raises ScheduleNotFoundError."""
        async with self._lock:
            await asyncio.to_thread(self._delete, schedule_id)
            self._remove_live(schedule_id)
        logger.info("Schedule deleted", extra={"schedule_id": schedule_id})

    async def run(self, job_type: str) -> None:
        """Run a job now. The outcome goes to the job history."""
        outcome = await self._run_job(job_type)
        if outcome.success:
            logger.info("%s job completed", job_type.capitalize())

    def next_times(self, job_type: str) -> tuple[datetime, datetime] | None:
        """The next two times a job is due, in local time.

        Counts a disabled schedule too, for jobs run by hand.
        """
        with Session(self._engine) as session:
            cron = session.exec(
                select(ScheduleJobModel.cron_expression).where(
                    ScheduleJobModel.job_type == job_type
                )
            ).first()
        if cron is None:
            return None
        trigger = CronTrigger.from_crontab(cron)
        # A minute ahead, so a run that starts early does not find itself
        soon = datetime.now().astimezone() + timedelta(minutes=1)
        upcoming = trigger.get_next_fire_time(None, soon)
        following = upcoming and trigger.get_next_fire_time(upcoming, upcoming)
        return (upcoming, following) if upcoming and following else None

    async def _save(self, row: ScheduleJobModel) -> ScheduleJobModel:
        if row.enabled:
            parse_cron(row.cron_expression)  # so applying it cannot fail
        await asyncio.to_thread(self._write, row)
        self._apply(row)
        logger.info(
            "Schedule saved",
            extra={
                "schedule_id": row.id,
                "job_type": row.job_type,
                "cron": row.cron_expression,
                "enabled": row.enabled,
            },
        )
        return row

    def _apply(self, row: ScheduleJobModel) -> None:
        """Make the live job match the saved schedule."""
        if self._scheduler is None:
            return
        if not row.enabled:
            self._remove_live(row.id)
            return
        self._scheduler.add_job(
            self.run,
            parse_cron(row.cron_expression),
            args=[row.job_type],
            id=_live_id(row.id),
            replace_existing=True,
        )

    def _remove_live(self, schedule_id: int | None) -> None:
        if self._scheduler and self._scheduler.get_job(_live_id(schedule_id)):
            self._scheduler.remove_job(_live_id(schedule_id))

    # --- Database, off the event loop ---

    def _list(self) -> list[ScheduleJobModel]:
        with Session(self._engine) as session:
            return list(session.exec(select(ScheduleJobModel).order_by("id")))

    def _get(self, schedule_id: int) -> ScheduleJobModel:
        with Session(self._engine) as session:
            row = session.get(ScheduleJobModel, schedule_id)
        if row is None:
            raise ScheduleNotFoundError
        return row

    def _write(self, row: ScheduleJobModel) -> None:
        with Session(self._engine) as session:
            session.add(row)
            try:
                session.commit()
            except IntegrityError as e:  # job_type is unique
                raise ScheduleExistsError from e
            session.refresh(row)

    def _delete(self, schedule_id: int) -> None:
        with Session(self._engine) as session:
            row = session.get(ScheduleJobModel, schedule_id)
            if row is None:
                raise ScheduleNotFoundError
            session.delete(row)
            session.commit()
