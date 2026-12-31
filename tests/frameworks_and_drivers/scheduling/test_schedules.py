"""Tests for Schedules."""

import asyncio
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from scruffy.frameworks_and_drivers.database.schedule_model import ScheduleJobModel
from scruffy.frameworks_and_drivers.scheduling.schedules import (
    ScheduleExistsError,
    ScheduleNotFoundError,
    Schedules,
)
from scruffy.use_cases.dtos.job_run_dto import JobResultDTO

DAILY = "0 4 * * *"


@pytest.fixture
def engine():
    # One shared connection, because writes happen in other threads
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    SQLModel.metadata.create_all(engine)
    return engine


@pytest.fixture
def run_job():
    return AsyncMock(return_value=JobResultDTO(success=True))


@pytest.fixture
def schedules(engine, run_job):
    schedules = Schedules(engine, run_job)
    yield schedules


@pytest.fixture
async def started(schedules):
    schedules.start()
    yield schedules
    schedules.stop()


def _live(schedules):
    """Job type and hour of every live job."""
    return [
        (job.args[0], str(job.trigger.fields[5]))
        for job in schedules._scheduler.get_jobs()
    ]


@pytest.mark.asyncio
async def test_changes_reach_the_live_job(started):
    row = await started.create("check", DAILY)
    assert _live(started) == [("check", "4")]

    await started.update(row.id, job_type="process", cron_expression="0 12 * * *")
    assert _live(started) == [("process", "12")]

    await started.update(row.id, enabled=False)
    assert _live(started) == []
    await started.update(row.id, enabled=True)
    assert _live(started) == [("process", "12")]

    await started.delete(row.id)
    assert _live(started) == []
    assert await started.all() == []


@pytest.mark.asyncio
async def test_a_refused_change_leaves_the_live_job_alone(started):
    await started.create("check", DAILY)
    row = await started.create("process", "0 5 * * *")

    with pytest.raises(ScheduleExistsError):
        await started.update(row.id, job_type="check")
    with pytest.raises(ValueError, match="Invalid cron"):
        await started.update(row.id, cron_expression="99 * * * *")
    with pytest.raises(ScheduleNotFoundError):
        await started.delete(999)

    assert sorted(_live(started)) == [("check", "4"), ("process", "5")]
    assert (await started.get(row.id)).cron_expression == "0 5 * * *"


@pytest.mark.asyncio
async def test_only_one_of_two_simultaneous_creations_wins(started):
    outcomes = await asyncio.gather(
        started.create("check", DAILY),
        started.create("check", DAILY),
        return_exceptions=True,
    )
    assert [type(o) for o in outcomes] == [ScheduleJobModel, ScheduleExistsError]
    assert len(_live(started)) == 1


@pytest.mark.asyncio
async def test_start_loads_what_it_can(engine, schedules, run_job):
    """Expressions were not always checked before being saved."""
    with Session(engine) as session:
        session.add(ScheduleJobModel(job_type="check", cron_expression="99 * * * *"))
        session.add(ScheduleJobModel(job_type="process", cron_expression=DAILY))
        session.add(
            ScheduleJobModel(job_type="digest", cron_expression=DAILY, enabled=False)
        )
        session.commit()

    schedules.start()
    try:
        assert _live(schedules) == [("process", "4")]
        job = schedules._scheduler.get_jobs()[0]
        await job.func(*job.args)
        run_job.assert_awaited_once_with("process")
        # The broken one can still be turned off
        await schedules.update(1, enabled=False)
    finally:
        schedules.stop()


@pytest.mark.asyncio
@pytest.mark.parametrize("enabled", [True, False])
async def test_next_times(schedules, enabled):
    """They come from the cron, even while it is disabled or not started."""
    assert schedules.next_times("digest") is None
    await schedules.create("digest", "0 8 * * mon", enabled=enabled)

    times = schedules.next_times("digest")

    assert times is not None
    upcoming, following = times
    assert upcoming > datetime.now(UTC)
    assert (upcoming.weekday(), upcoming.hour) == (0, 8)
    assert (following.date() - upcoming.date()).days == 7
