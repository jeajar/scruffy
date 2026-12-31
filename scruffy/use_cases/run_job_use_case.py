"""Use case for running a job and recording it."""

import asyncio
import logging
from collections.abc import Callable
from typing import Literal, get_args

from scruffy.use_cases.check_media_requests_use_case import CheckMediaRequestsUseCase
from scruffy.use_cases.dtos.job_run_dto import JobResultDTO, JobRunDTO
from scruffy.use_cases.interfaces.job_run_repository_interface import (
    JobRunRepositoryInterface,
)
from scruffy.use_cases.process_media_use_case import ProcessMediaUseCase
from scruffy.use_cases.send_digest_use_case import SendDigestUseCase

logger = logging.getLogger(__name__)

JobType = Literal["check", "process", "digest"]
JOB_TYPES = get_args(JobType)


class RunJobUseCase:
    """The one way to run a job, whatever triggered it."""

    def __init__(
        self,
        check_use_case: CheckMediaRequestsUseCase,
        process_use_case: ProcessMediaUseCase,
        digest_use_case: SendDigestUseCase,
        job_run_repository: JobRunRepositoryInterface,
        on_media_changed: Callable[[], None] | None = None,
    ):
        self.check_use_case = check_use_case
        self.process_use_case = process_use_case
        self.digest_use_case = digest_use_case
        self.job_run_repository = job_run_repository
        self.on_media_changed = on_media_changed
        # ponytail: in-process lock; a CLI run alongside the API is not covered
        self._process_lock = asyncio.Lock()

    async def execute(self, job_type: str) -> JobResultDTO:
        """Run a job and record it. Job errors are returned, not raised."""
        if job_type not in JOB_TYPES:
            raise ValueError(f"Unknown job type: {job_type}")

        success = False
        error: str | None = None
        summary: dict | None = None
        results = []
        try:
            if job_type == "check":
                checked = await self.check_use_case.execute()
                results = checked.results
                summary = {
                    "items_checked": len(results),
                    "needing_attention": sum(r.retention.leaving_soon for r in results),
                    "failures": checked.failures,
                }
            elif job_type == "digest":
                summary = await self.digest_use_case.execute()
            else:
                # Overlapping runs would send and delete twice
                async with self._process_lock:
                    summary = await self.process_use_case.execute()
            failures = (summary or {}).get("failures") or []
            if failures:
                first = failures[0]
                error = (
                    f"{len(failures)} action(s) failed; first: "
                    f"{first['action']} of {first['title']}: {first['error']}"
                )
            success = error is None
        except Exception as e:
            error = str(e)
            logger.exception("Job %s failed: %s", job_type, e)
        finally:
            if job_type == "process" and self.on_media_changed:
                self.on_media_changed()
            await asyncio.to_thread(
                self.job_run_repository.add, job_type, success, error, summary
            )
        return JobResultDTO(success, error, summary, results)

    def list_runs(
        self, offset: int = 0, limit: int | None = 25, job_type: str | None = None
    ) -> tuple[list[JobRunDTO], int]:
        """Past runs, newest first, plus the total count."""
        return self.job_run_repository.list_runs(offset, limit, job_type)
