"""Tests for ReminderStore."""

from datetime import UTC, datetime

import pytest
from sqlalchemy import text

from scruffy.frameworks_and_drivers.database.reminder_model import ReminderModel
from scruffy.frameworks_and_drivers.database.reminder_store import ReminderStore


@pytest.fixture
def store(in_memory_engine):
    """Create ReminderStore instance with in-memory database."""
    return ReminderStore(in_memory_engine)


def test_has_reminder_when_not_exists(store):
    """Test has_reminder returns False when reminder doesn't exist."""
    assert store.has_reminder(request_id=1) is False


def test_has_reminder_when_exists(store, in_memory_engine):
    """Test has_reminder returns True when reminder exists."""
    from sqlmodel import Session

    # Add reminder directly to database
    with Session(in_memory_engine) as session:
        reminder = ReminderModel(request_id=1, user_id=1)
        session.add(reminder)
        session.commit()

    assert store.has_reminder(request_id=1) is True


def test_add_reminder(store):
    """Test add_reminder creates reminder record."""
    store.add_reminder(request_id=1, user_id=1)

    assert store.has_reminder(request_id=1) is True


def test_add_reminder_multiple_times(store):
    """Test adding multiple reminders."""
    store.add_reminder(request_id=1, user_id=1)
    store.add_reminder(request_id=2, user_id=1)

    assert store.has_reminder(request_id=1) is True
    assert store.has_reminder(request_id=2) is True


def test_has_reminder_with_multiple_entries(store):
    """Test has_reminder with multiple entries in database."""
    store.add_reminder(request_id=1, user_id=1)
    store.add_reminder(request_id=2, user_id=1)

    assert store.has_reminder(request_id=1) is True
    assert store.has_reminder(request_id=2) is True
    assert store.has_reminder(request_id=3) is False


def test_store_initialization_default_engine():
    """Test store initialization with default engine."""
    store = ReminderStore()

    # Should not raise error
    assert store.has_reminder(request_id=999) is False


def test_get_reminder_dates_empty_list(store):
    """Test get_reminder_dates returns empty dict for empty input."""
    assert store.get_reminder_dates([]) == {}


def test_get_reminder_dates_returns_only_reminded(store):
    """Test get_reminder_dates maps reminded IDs to the date sent."""
    store.add_reminder(request_id=1, user_id=1)
    store.add_reminder(request_id=3, user_id=1)

    result = store.get_reminder_dates([1, 2, 3, 4])

    assert set(result) == {1, 3}
    assert result[1].date() == datetime.now(UTC).date()


def test_add_reminder_replaces_an_earlier_one(store, in_memory_engine):
    """A new retention period can record a new reminder for the same request."""
    from sqlmodel import Session

    with Session(in_memory_engine) as session:
        session.add(
            ReminderModel(request_id=1, user_id=1, date_sent=datetime(2020, 1, 1))
        )
        session.commit()

    store.add_reminder(request_id=1, user_id=1)

    assert store.get_reminder_dates([1])[1].date() == datetime.now(UTC).date()


def test_reminders_from_earlier_versions_are_ignored(store, in_memory_engine):
    """Rows in the old table may record emails that were never sent."""
    with in_memory_engine.begin() as conn:
        conn.execute(text("CREATE TABLE remindermodel (request_id INTEGER)"))
        conn.execute(text("INSERT INTO remindermodel VALUES (1)"))

    assert store.get_reminder_dates([1]) == {}
