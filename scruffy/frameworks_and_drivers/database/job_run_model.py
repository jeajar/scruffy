"""SQLModel for job run history (check/process/digest executions)."""

from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class JobRunModel(SQLModel, table=True):
    """
    Record of a job execution (check, process or digest).

    job_type: "check" (scan media) "process" (send reminders + delete)
        or "digest" (email the digest).
    finished_at: when the job completed.
    success: whether the job completed without exception.
    error_message: exception message if failed.
    """

    id: int | None = Field(default=None, primary_key=True)
    job_type: str = Field(index=True)  # "check" | "process" | "digest"
    finished_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    success: bool = Field()
    error_message: str | None = Field(default=None)
    summary: str | None = Field(
        default=None
    )  # JSON: reminders/deletions or items_checked
