"""Tests for PendingDeletionStore."""

from scruffy.domain.value_objects.media_type import MediaType
from scruffy.frameworks_and_drivers.database.pending_deletion_store import (
    PendingDeletionStore,
)
from scruffy.use_cases.dtos.pending_deletion_dto import PendingDeletionDTO


def test_round_trip_replace_and_remove(in_memory_engine):
    store = PendingDeletionStore(in_memory_engine)
    pending = PendingDeletionDTO(1, "a@b.c", MediaType.TV, 5, 9, [1, 2], "T", "p")

    store.add(pending)
    store.add(pending)

    assert store.list_all() == [pending]
    store.remove(1)
    store.remove(1)
    assert store.list_all() == []
