"""Admin routes for job run history."""

import asyncio
import logging
from dataclasses import asdict
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel

from scruffy.frameworks_and_drivers.api.auth import AdminUser
from scruffy.frameworks_and_drivers.api.dependencies import ContainerDep

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/admin/jobs", tags=["admin", "jobs"])


class JobRunResponse(BaseModel):
    """Job run as returned by API."""

    id: int
    job_type: str
    finished_at: datetime
    success: bool
    error_message: str | None
    summary: dict | None = None


class PaginatedJobRunResponse(BaseModel):
    """Paginated list of job runs."""

    items: list[JobRunResponse]
    total: int
    page: int
    page_size: int | None


@router.get("", response_model=PaginatedJobRunResponse)
async def list_job_runs(
    _user: AdminUser,
    container: ContainerDep,
    page: int = Query(default=1, ge=1),
    page_size: int | None = Query(default=25, ge=0),
    job_type: Literal["check", "process", "digest"] | None = None,
) -> PaginatedJobRunResponse:
    """List job runs, newest first. Admin only."""
    normalized_page_size: int | None = None if page_size == 0 else page_size
    offset = 0 if normalized_page_size is None else (page - 1) * normalized_page_size

    runs, total = await asyncio.to_thread(
        container.run_job_use_case.list_runs, offset, normalized_page_size, job_type
    )
    return PaginatedJobRunResponse(
        items=[JobRunResponse(**asdict(run)) for run in runs],
        total=total,
        page=page,
        page_size=normalized_page_size,
    )
