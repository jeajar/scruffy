"""Tests for the digest stores."""

from datetime import UTC, datetime, timedelta, timezone

from sqlmodel import Session

from scruffy.domain.value_objects.media_type import MediaType
from scruffy.frameworks_and_drivers.database.digest_models import DeletionLogModel
from scruffy.frameworks_and_drivers.database.digest_stores import (
    DeletionLogStore,
    DigestOptOutStore,
)
from scruffy.use_cases.dtos.pending_deletion_dto import PendingDeletionDTO


def _deletion(request_id=1):
    return PendingDeletionDTO(
        request_id=request_id,
        user_email="a@example.com",
        media_type=MediaType.TV,
        external_service_id=7,
        seasons=[1, 2],
        title="The Wire",
        poster="p",
        tmdb_id=1438,
    )


def test_logging_a_deletion_twice_keeps_one(in_memory_engine):
    store = DeletionLogStore(in_memory_engine)
    before = datetime.now(UTC)

    store.add(_deletion())
    store.add(_deletion())

    [entry] = store.list_between(before, datetime.now(UTC) + timedelta(seconds=1))
    assert entry.deletion == _deletion()
    assert entry.deleted_at >= before


def test_list_between_includes_start_not_end(in_memory_engine):
    store = DeletionLogStore(in_memory_engine)
    noon = datetime(2027, 1, 4, 12, tzinfo=UTC)
    for request_id in range(3):
        store.add(_deletion(request_id))
        with Session(in_memory_engine) as session:
            row = session.get(DeletionLogModel, request_id)
            assert row is not None
            row.deleted_at = noon + timedelta(hours=request_id)
            session.add(row)
            session.commit()

    # Same instants as 12:00 and 14:00 UTC, given in another time zone
    zone = timezone(timedelta(hours=-5))
    found = store.list_between(
        noon.astimezone(zone), (noon + timedelta(hours=2)).astimezone(zone)
    )

    assert [entry.deletion.request_id for entry in found] == [1, 0]


def test_opting_out_and_back_in(in_memory_engine):
    store = DigestOptOutStore(in_memory_engine)
    assert store.opted_out() == set()

    store.set_subscribed(5, False)
    store.set_subscribed(5, False)
    assert store.opted_out() == {5}

    store.set_subscribed(5, True)
    store.set_subscribed(5, True)
    assert store.opted_out() == set()
