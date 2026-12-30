"""SQLModel-backed store for unfinished deletions."""

import json
from dataclasses import asdict

from sqlalchemy import Engine
from sqlmodel import Session, select

from scruffy.domain.value_objects.media_type import MediaType
from scruffy.frameworks_and_drivers.database.pending_deletion_model import (
    PendingDeletionModel,
)
from scruffy.use_cases.dtos.pending_deletion_dto import PendingDeletionDTO
from scruffy.use_cases.interfaces.pending_deletion_repository_interface import (
    PendingDeletionRepositoryInterface,
)


class PendingDeletionStore(PendingDeletionRepositoryInterface):
    """Store for unfinished deletions."""

    def __init__(self, engine: Engine):
        self.engine = engine

    def add(self, pending: PendingDeletionDTO) -> None:
        payload = json.dumps(asdict(pending) | {"media_type": pending.media_type.value})
        with Session(self.engine) as session:
            session.merge(
                PendingDeletionModel(request_id=pending.request_id, payload=payload)
            )
            session.commit()

    def remove(self, request_id: int) -> None:
        with Session(self.engine) as session:
            row = session.get(PendingDeletionModel, request_id)
            if row is not None:
                session.delete(row)
                session.commit()

    def list_all(self) -> list[PendingDeletionDTO]:
        with Session(self.engine) as session:
            rows = [
                json.loads(r.payload)
                for r in session.exec(select(PendingDeletionModel))
            ]
        for row in rows:
            row.pop("media_id", None)  # written by 0.7.0
        return [
            PendingDeletionDTO(**row | {"media_type": MediaType(row["media_type"])})
            for row in rows
        ]
