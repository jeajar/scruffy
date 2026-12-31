"""Admin routes for scheduled jobs."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, HTTPException, status
from pydantic import AfterValidator, BaseModel, Field

from scruffy.frameworks_and_drivers.api.auth import AdminUser
from scruffy.frameworks_and_drivers.api.dependencies import ContainerDep
from scruffy.frameworks_and_drivers.database.schedule_model import ScheduleJobModel
from scruffy.frameworks_and_drivers.scheduling.schedules import (
    ScheduleExistsError,
    ScheduleNotFoundError,
    parse_cron,
)
from scruffy.use_cases.run_job_use_case import JobType

router = APIRouter(prefix="/api/admin/schedules", tags=["admin", "schedules"])


def _validate_cron(expression: str) -> str:
    parse_cron(expression)
    return expression.strip()


CronExpression = Annotated[str, Field(min_length=9), AfterValidator(_validate_cron)]


class ScheduleCreate(BaseModel):
    """Payload to create a schedule."""

    job_type: JobType
    cron_expression: CronExpression
    enabled: bool = True


class ScheduleUpdate(BaseModel):
    """Payload to update a schedule."""

    job_type: JobType | None = None
    cron_expression: CronExpression | None = None
    enabled: bool | None = None


class ScheduleResponse(BaseModel):
    """Schedule as returned by API."""

    id: int
    job_type: str
    cron_expression: str
    enabled: bool
    created_at: datetime
    updated_at: datetime


@contextmanager
def _http_errors() -> Iterator[None]:
    try:
        yield
    except ScheduleNotFoundError as e:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Schedule not found") from e
    except ScheduleExistsError as e:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "A schedule for this job already exists"
        ) from e
    except ValueError as e:
        # An expression saved before they were checked
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e)) from e


@router.get("", response_model=list[ScheduleResponse])
async def list_schedules(
    container: ContainerDep, _user: AdminUser
) -> list[ScheduleJobModel]:
    """List all scheduled jobs. Admin only."""
    return await container.schedules.all()


@router.post("", response_model=ScheduleResponse, status_code=status.HTTP_201_CREATED)
async def create_schedule(
    body: ScheduleCreate, container: ContainerDep, _user: AdminUser
) -> ScheduleJobModel:
    """Create a new schedule. Admin only."""
    with _http_errors():
        return await container.schedules.create(**body.model_dump())


@router.get("/{schedule_id}", response_model=ScheduleResponse)
async def get_schedule(
    schedule_id: int, container: ContainerDep, _user: AdminUser
) -> ScheduleJobModel:
    """Get a single schedule by id. Admin only."""
    with _http_errors():
        return await container.schedules.get(schedule_id)


@router.patch("/{schedule_id}", response_model=ScheduleResponse)
async def update_schedule(
    schedule_id: int, body: ScheduleUpdate, container: ContainerDep, _user: AdminUser
) -> ScheduleJobModel:
    """Update a schedule. Admin only."""
    with _http_errors():
        return await container.schedules.update(schedule_id, **body.model_dump())


@router.delete("/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_schedule(
    schedule_id: int, container: ContainerDep, _user: AdminUser
) -> None:
    """Delete a schedule. Admin only."""
    with _http_errors():
        await container.schedules.delete(schedule_id)


@router.post("/{schedule_id}/run")
async def run_schedule_now(
    schedule_id: int,
    background_tasks: BackgroundTasks,
    container: ContainerDep,
    _user: AdminUser,
) -> dict:
    """Run this schedule's job once now (in background). Admin only."""
    with _http_errors():
        schedule = await container.schedules.get(schedule_id)
    background_tasks.add_task(container.schedules.run, schedule.job_type)
    return {
        "status": "started",
        "job_type": schedule.job_type,
        "message": "Job started in background",
    }
