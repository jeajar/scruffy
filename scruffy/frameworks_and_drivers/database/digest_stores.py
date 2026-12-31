"""SQLModel-backed store for the digest."""

from datetime import UTC, datetime

from sqlalchemy import Engine, desc
from sqlmodel import Session, col, select

from scruffy.frameworks_and_drivers.database.digest_models import (
    DeletionLogModel,
)
from scruffy.frameworks_and_drivers.database.pending_deletion_store import (
    deletion_from_json,
    deletion_to_json,
)
from scruffy.use_cases.dtos.digest_dto import LoggedDeletionDTO
from scruffy.use_cases.dtos.pending_deletion_dto import PendingDeletionDTO
from scruffy.use_cases.interfaces.deletion_log_repository_interface import (
    DeletionLogRepositoryInterface,
)


class DeletionLogStore(DeletionLogRepositoryInterface):
    """Store for finished deletions."""

    def __init__(self, engine: Engine):
        self.engine = engine

    def add(self, deletion: PendingDeletionDTO) -> None:
        with Session(self.engine) as session:
            session.merge(
                DeletionLogModel(
                    request_id=deletion.request_id,
                    deleted_at=datetime.now(UTC),
                    payload=deletion_to_json(deletion),
                )
            )
            session.commit()

    def list_between(self, start: datetime, end: datetime) -> list[LoggedDeletionDTO]:
        # SQLite compares the stored digits and ignores the timezone
        start, end = start.astimezone(UTC), end.astimezone(UTC)
        deleted_at = col(DeletionLogModel.deleted_at)
        query = (
            select(DeletionLogModel)
            .where(deleted_at >= start, deleted_at < end)
            .order_by(desc(deleted_at))
        )
        with Session(self.engine) as session:
            return [
                LoggedDeletionDTO(
                    deletion=deletion_from_json(row.payload),
                    deleted_at=row.deleted_at.replace(tzinfo=UTC),
                )
                for row in session.exec(query)
            ]
