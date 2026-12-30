"""Tests for PendingDeletionStore."""

import json

from sqlmodel import Session

from scruffy.domain.value_objects.media_type import MediaType
from scruffy.frameworks_and_drivers.database.pending_deletion_model import (
    PendingDeletionModel,
)
from scruffy.frameworks_and_drivers.database.pending_deletion_store import (
    PendingDeletionStore,
)
from scruffy.use_cases.dtos.pending_deletion_dto import PendingDeletionDTO


def test_round_trip_replace_and_remove(in_memory_engine):
    store = PendingDeletionStore(in_memory_engine)
    pending = PendingDeletionDTO(1, "a@b.c", MediaType.TV, 5, [1, 2], "T", "p")

    store.add(pending)
    store.add(pending)

    assert store.list_all() == [pending]
    store.remove(1)
    store.remove(1)
    assert store.list_all() == []


def test_reads_rows_written_by_0_7_0(in_memory_engine):
    """An upgrade must not lose a deletion that was interrupted before it."""
    payload = {
        "request_id": 1,
        "user_email": "a@b.c",
        "media_type": "tv",
        "external_service_id": 5,
        "media_id": 9,
        "seasons": [1, 2],
        "title": "T",
        "poster": "p",
    }
    with Session(in_memory_engine) as session:
        session.add(PendingDeletionModel(request_id=1, payload=json.dumps(payload)))
        session.commit()

    assert PendingDeletionStore(in_memory_engine).list_all() == [
        PendingDeletionDTO(1, "a@b.c", MediaType.TV, 5, [1, 2], "T", "p")
    ]
