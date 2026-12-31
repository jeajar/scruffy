"""Tests for EmailOptOutStore."""

from scruffy.domain.value_objects.email_kind import EmailKind
from scruffy.frameworks_and_drivers.database.email_opt_out_store import EmailOptOutStore


def test_each_email_is_turned_off_and_on_by_itself(in_memory_engine):
    store = EmailOptOutStore(in_memory_engine)

    store.set_subscribed(5, EmailKind.DIGEST, False)
    store.set_subscribed(5, EmailKind.DIGEST, False)
    store.set_subscribed(6, EmailKind.REMINDER, False)

    assert store.opted_out(EmailKind.DIGEST) == {5}
    assert store.opted_out(EmailKind.REMINDER) == {6}
    assert store.opted_out(EmailKind.DELETION) == set()

    store.set_subscribed(5, EmailKind.DIGEST, True)
    store.set_subscribed(5, EmailKind.DIGEST, True)
    assert store.opted_out(EmailKind.DIGEST) == set()
