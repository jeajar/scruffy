"""DTOs for job runs."""

from dataclasses import dataclass, field
from datetime import datetime

from scruffy.use_cases.dtos.media_check_result_dto import MediaCheckResultDTO


@dataclass(frozen=True)
class JobRunDTO:
    """A recorded job run."""

    id: int
    job_type: str
    finished_at: datetime
    success: bool
    error_message: str | None
    summary: dict | None


@dataclass(frozen=True)
class JobResultDTO:
    """Outcome of running a job just now."""

    success: bool
    error_message: str | None = None
    summary: dict | None = None
    results: list[MediaCheckResultDTO] = field(default_factory=list)  # check only
