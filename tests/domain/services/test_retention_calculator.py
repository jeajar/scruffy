"""Tests for RetentionCalculator domain service."""

from datetime import UTC, datetime, timedelta

import pytest

from scruffy.domain.entities.media import Media
from scruffy.domain.services.retention_calculator import (
    RetentionCalculator,
    RetentionResult,
    Verdict,
)
from scruffy.domain.value_objects.retention_policy import RetentionPolicy


def test_retention_calculator_initialization(retention_policy):
    """Test RetentionCalculator can be initialized with policy."""
    calculator = RetentionCalculator(retention_policy)

    assert calculator.policy == retention_policy


def test_evaluate_unavailable_media(retention_policy):
    """Test evaluate returns no action for unavailable media."""
    calculator = RetentionCalculator(retention_policy)
    media = Media(
        id=1,
        title="Test Movie",
        available=False,
        available_since=None,
        size_on_disk=0,
        poster="",
        seasons=[],
    )

    result = calculator.evaluate(media)

    assert isinstance(result, RetentionResult)
    assert result.remind is False
    assert result.delete is False
    assert result.days_left == 0


def test_evaluate_media_with_none_available_since(retention_policy):
    """Test evaluate returns no action when available_since is None."""
    calculator = RetentionCalculator(retention_policy)
    media = Media(
        id=1,
        title="Test Movie",
        available=True,
        available_since=None,
        size_on_disk=1000000,
        poster="",
        seasons=[],
    )

    result = calculator.evaluate(media)

    assert result.remind is False
    assert result.delete is False
    assert result.days_left == 0


def test_evaluate_media_should_delete(retention_policy):
    """Test evaluate returns delete=True for media past retention period."""
    calculator = RetentionCalculator(retention_policy)
    media = Media(
        id=1,
        title="Test Movie",
        available=True,
        available_since=datetime.now(UTC) - timedelta(days=31),
        size_on_disk=1000000,
        poster="",
        seasons=[],
    )

    result = calculator.evaluate(media)

    assert result.delete is True
    assert result.remind is False  # exactly one verdict
    assert result.days_left < 0


def test_evaluate_media_should_remind(retention_policy):
    """Test evaluate returns remind=True for media within reminder window."""
    calculator = RetentionCalculator(retention_policy)
    media = Media(
        id=1,
        title="Test Movie",
        available=True,
        available_since=datetime.now(UTC) - timedelta(days=24),
        size_on_disk=1000000,
        poster="",
        seasons=[],
    )

    result = calculator.evaluate(media)

    assert result.remind is True
    assert result.delete is False
    assert result.days_left == 6


def test_evaluate_media_no_action_needed(retention_policy):
    """Test evaluate returns no action for media before reminder window."""
    calculator = RetentionCalculator(retention_policy)
    media = Media(
        id=1,
        title="Test Movie",
        available=True,
        available_since=datetime.now(UTC) - timedelta(days=20),
        size_on_disk=1000000,
        poster="",
        seasons=[],
    )

    result = calculator.evaluate(media)

    assert result.remind is False
    assert result.delete is False
    assert result.days_left == 10


def test_evaluate_media_at_retention_boundary(retention_policy):
    """Test evaluate at exact retention boundary."""
    calculator = RetentionCalculator(retention_policy)
    media = Media(
        id=1,
        title="Test Movie",
        available=True,
        available_since=datetime.now(UTC) - timedelta(days=30),
        size_on_disk=1000000,
        poster="",
        seasons=[],
    )

    result = calculator.evaluate(media)

    assert result.delete is True
    assert result.days_left == 0


def test_evaluate_media_at_reminder_boundary(retention_policy):
    """Test evaluate at exact reminder boundary."""
    calculator = RetentionCalculator(retention_policy)
    media = Media(
        id=1,
        title="Test Movie",
        available=True,
        available_since=datetime.now(UTC) - timedelta(days=23),
        size_on_disk=1000000,
        poster="",
        seasons=[],
    )

    result = calculator.evaluate(media)

    assert result.remind is True
    assert result.delete is False
    assert result.days_left == 7


def test_evaluate_with_custom_policy():
    """Test evaluate with custom retention policy."""
    custom_policy = RetentionPolicy(retention_days=60, reminder_days=14)
    calculator = RetentionCalculator(custom_policy)
    media = Media(
        id=1,
        title="Test Movie",
        available=True,
        available_since=datetime.now(UTC) - timedelta(days=50),
        size_on_disk=1000000,
        poster="",
        seasons=[],
    )

    result = calculator.evaluate(media)

    assert result.remind is True
    assert result.delete is False
    assert result.days_left == 10


def test_evaluate_with_extension_days(retention_policy):
    """Test evaluate with extension_days pushes the clock back."""
    calculator = RetentionCalculator(retention_policy)
    # Media at 24 days old - would normally remind (6 days left)
    media = Media(
        id=1,
        title="Test Movie",
        available=True,
        available_since=datetime.now(UTC) - timedelta(days=24),
        size_on_disk=1000000,
        poster="",
        seasons=[],
    )

    # Without extension: 6 days left, remind=True
    result_no_ext = calculator.evaluate(media)
    assert result_no_ext.remind is True
    assert result_no_ext.days_left == 6

    # With 7 days extension: effective age 17 days, 13 days left, no remind
    result_ext = calculator.evaluate(media, extension_days=7)
    assert result_ext.remind is False
    assert result_ext.delete is False
    assert result_ext.days_left == 13


def _media(age_days):
    return Media(
        id=1,
        title="Test Movie",
        available=True,
        available_since=datetime.now(UTC) - timedelta(days=age_days),
        size_on_disk=1,
        poster="",
        seasons=[],
    )


def _days_ago(days):
    return None if days is None else datetime.now(UTC) - timedelta(days=days)


@pytest.mark.parametrize(
    ("age", "reminded", "extended", "verdict", "days_left"),
    [
        (100, None, None, Verdict.REMIND, 7),  # overdue, never told: full window
        (100, 0, None, Verdict.REMIND, 7),
        (100, 6, None, Verdict.REMIND, 1),
        (100, 7, None, Verdict.DELETE, 0),
        (30, 7, None, Verdict.DELETE, 0),  # normal flow is unchanged
        (26, 0, None, Verdict.REMIND, 7),  # late first reminder
        # extended before the reminder: counted once, deleted on day 37
        (30, None, 25, Verdict.REMIND, 7),
        (37, 7, 32, Verdict.DELETE, 0),
        # extended after the reminder: reminded again, deleted on day 37
        (29, 6, 4, Verdict.KEEP, 8),
        (30, 7, 5, Verdict.REMIND, 7),
        (31, 1, 6, Verdict.REMIND, 6),
        (37, 7, 12, Verdict.DELETE, 0),
        # the second reminder never went out: no deletion until it has
        (37, 14, 12, Verdict.REMIND, 7),
        # already overdue when extended: still gets the extra days
        (100, None, 0, Verdict.REMIND, 14),
        (100, 7, 7, Verdict.REMIND, 7),
        (100, 14, 14, Verdict.DELETE, 0),
        # overdue, reminded, extended, reminded again: gets its full window
        (100, 0, 3, Verdict.REMIND, 11),
        # reminder from before this period: a new one is due
        (30, 40, None, Verdict.REMIND, 7),
    ],
)
def test_notice_window(retention_policy, age, reminded, extended, verdict, days_left):
    """Deletion requires a full reminder window after a current reminder."""
    result = RetentionCalculator(retention_policy).evaluate(
        _media(age),
        extension_days=0 if extended is None else 7,
        extended_at=_days_ago(extended),
        notice_required=True,
        notice_sent_at=_days_ago(reminded),
    )

    assert (result.verdict, result.days_left) == (verdict, days_left)


@pytest.mark.parametrize(
    ("reminded", "extended", "extension_days", "notified"),
    [
        (7, None, 0, True),
        (7, 5, 7, False),  # extended since: a second reminder is due
        (0, 5, 7, True),  # and has been sent
        (7, 5, 0, True),  # an extension of 0 days changes nothing
    ],
)
def test_extension_calls_for_a_second_reminder(
    retention_policy, reminded, extended, extension_days, notified
):
    result = RetentionCalculator(retention_policy).evaluate(
        _media(30),
        extension_days=extension_days,
        extended_at=_days_ago(extended),
        notice_required=True,
        notice_sent_at=_days_ago(reminded),
    )

    assert result.notified is notified


@pytest.mark.parametrize(
    ("age", "reminded", "extended", "verdict", "days_left"),
    [
        (25, None, None, Verdict.REMIND, 5),
        (30, None, None, Verdict.DELETE, 0),  # on schedule, without a reminder
        (100, None, None, Verdict.DELETE, 0),
        (100, 2, None, Verdict.REMIND, 5),  # a date was already emailed
        (100, 7, None, Verdict.DELETE, 0),
        (100, 2, 1, Verdict.REMIND, 12),  # and then extended by 7 days
        (100, 14, 13, Verdict.DELETE, 0),  # no second reminder to wait for
        (100, None, 1, Verdict.REMIND, 13),  # extended while overdue
    ],
)
def test_notice_waived(retention_policy, age, reminded, extended, verdict, days_left):
    """Without reminders media goes on time, but never before a promised date."""
    result = RetentionCalculator(retention_policy).evaluate(
        _media(age),
        extension_days=7 if extended is not None else 0,
        extended_at=_days_ago(extended),
        notice_waived=True,
        notice_sent_at=_days_ago(reminded),
    )

    assert (result.verdict, result.days_left) == (verdict, days_left)
