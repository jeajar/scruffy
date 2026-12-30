"""Abstract interface for job run history."""

from abc import ABC, abstractmethod

from scruffy.use_cases.dtos.job_run_dto import JobRunDTO


class JobRunRepositoryInterface(ABC):
    """Abstract interface for job run history."""

    @abstractmethod
    def add(
        self,
        job_type: str,
        success: bool,
        error_message: str | None = None,
        summary: dict | None = None,
    ) -> None:
        """Record a finished run."""
        pass

    @abstractmethod
    def list_runs(
        self, offset: int = 0, limit: int | None = 25, job_type: str | None = None
    ) -> tuple[list[JobRunDTO], int]:
        """Return runs newest first, plus the total count.

        limit=None means all runs, job_type=None means both jobs.
        """
        pass
