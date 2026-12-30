"""SQLModel-backed store for job run history."""

import json
from datetime import UTC

from sqlalchemy import Engine, desc, func
from sqlmodel import Session, select

from scruffy.frameworks_and_drivers.database.job_run_model import JobRunModel
from scruffy.use_cases.dtos.job_run_dto import JobRunDTO
from scruffy.use_cases.interfaces.job_run_repository_interface import (
    JobRunRepositoryInterface,
)


def _parse_summary(summary_json: str | None) -> dict | None:
    if summary_json is None:
        return None
    try:
        return json.loads(summary_json)
    except (json.JSONDecodeError, TypeError):
        return None


class JobRunStore(JobRunRepositoryInterface):
    """Store for job run history using SQLModel."""

    def __init__(self, engine: Engine):
        self.engine = engine

    def add(
        self,
        job_type: str,
        success: bool,
        error_message: str | None = None,
        summary: dict | None = None,
    ) -> None:
        model = JobRunModel(
            job_type=job_type,
            success=success,
            error_message=error_message,
            summary=json.dumps(summary) if summary is not None else None,
        )
        with Session(self.engine) as session:
            session.add(model)
            session.commit()

    def list_runs(
        self, offset: int = 0, limit: int | None = 25, job_type: str | None = None
    ) -> tuple[list[JobRunDTO], int]:
        with Session(self.engine) as session:
            count = select(func.count()).select_from(JobRunModel)
            query = (
                select(JobRunModel)
                .order_by(desc(JobRunModel.finished_at))  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
                .offset(offset)
            )
            if job_type is not None:
                count = count.where(JobRunModel.job_type == job_type)
                query = query.where(JobRunModel.job_type == job_type)
            total = session.exec(count).one()
            if limit is not None:
                query = query.limit(limit)
            runs = [
                JobRunDTO(
                    id=row.id,
                    job_type=row.job_type,
                    # SQLite drops the timezone; without it browsers assume local time
                    finished_at=row.finished_at.replace(tzinfo=UTC),
                    success=row.success,
                    error_message=row.error_message,
                    summary=_parse_summary(row.summary),
                )
                for row in session.exec(query)
                if row.id is not None
            ]
        return runs, int(total)
