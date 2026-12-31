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


def deletion_to_json(deletion: PendingDeletionDTO) -> str:
    return json.dumps(asdict(deletion) | {"media_type": deletion.media_type.value})


def deletion_from_json(payload: str) -> PendingDeletionDTO:
    data = json.loads(payload)
    data.pop("media_id", None)  # written by 0.7.0
    return PendingDeletionDTO(**data | {"media_type": MediaType(data["media_type"])})


class PendingDeletionStore(PendingDeletionRepositoryInterface):
    """Store for unfinished deletions."""

    def __init__(self, engine: Engine):
        self.engine = engine

    def add(self, pending: PendingDeletionDTO) -> None:
        with Session(self.engine) as session:
            session.merge(
                PendingDeletionModel(
                    request_id=pending.request_id, payload=deletion_to_json(pending)
                )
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
            return [
                deletion_from_json(row.payload)
                for row in session.exec(select(PendingDeletionModel))
            ]
