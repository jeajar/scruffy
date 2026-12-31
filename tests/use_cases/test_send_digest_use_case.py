"""Tests for SendDigestUseCase."""

import asyncio
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from scruffy.domain.value_objects.media_type import MediaType
from scruffy.use_cases.dtos.digest_dto import LoggedDeletionDTO, UserDTO
from scruffy.use_cases.dtos.media_check_result_dto import CheckedRequestsDTO
from scruffy.use_cases.dtos.pending_deletion_dto import PendingDeletionDTO
from scruffy.use_cases.send_digest_use_case import SendDigestUseCase

USERS = [UserDTO(1, "a@x.com"), UserDTO(2, "b@x.com"), UserDTO(3, "c@x.com")]


def _result(title, days_left):
    return SimpleNamespace(
        media=SimpleNamespace(title=title, seasons=[], poster=""),
        request=SimpleNamespace(user_email="a@x.com"),
        retention=SimpleNamespace(days_left=days_left),
    )


def _run(summary):
    return SimpleNamespace(summary=summary)


@pytest.fixture
def make(mock_notification_service):
    """A digest due in 7 days, then every 7 days."""

    def _make(results=(), deleted=(), runs=(), opted_out=()):
        mock_notification_service.is_enabled.return_value = True
        mock_notification_service.send_digest = AsyncMock()
        upcoming = datetime.now().astimezone() + timedelta(days=7)
        use_case = SendDigestUseCase(
            check_use_case=Mock(
                execute=AsyncMock(return_value=CheckedRequestsDTO(list(results)))
            ),
            user_repository=Mock(list_users=AsyncMock(return_value=USERS)),
            email_opt_outs=Mock(opted_out=Mock(return_value=set(opted_out))),
            deletion_log=Mock(list_between=Mock(return_value=list(deleted))),
            job_run_repository=Mock(
                list_runs=Mock(return_value=(list(runs), len(runs)))
            ),
            notification_service=mock_notification_service,
            schedule_times=lambda: (upcoming, upcoming + timedelta(days=7)),
        )
        return use_case, mock_notification_service.send_digest

    return _make


@pytest.mark.asyncio
async def test_leaving_covers_up_to_the_next_digest_day(make):
    use_case, send = make(
        [_result("Later", 8), _result("Last day", 7), _result("Overdue", -3)]
    )

    summary = await use_case.execute()

    digest = send.call_args[0][1]
    today = date.today()
    assert [(i.title, i.date) for i in digest.leaving] == [
        ("Overdue", today),
        ("Last day", today + timedelta(days=7)),
    ]
    assert (summary["leaving"], summary["deleted"], summary["sent"]) == (2, 0, 3)


@pytest.mark.asyncio
async def test_deleted_items(make):
    deletion = PendingDeletionDTO(1, "b@x.com", MediaType.TV, 7, [2], "Wire", "p")
    use_case, send = make(deleted=[LoggedDeletionDTO(deletion, datetime.now(UTC))])

    await use_case.execute()

    [item] = send.call_args[0][1].deleted
    assert (item.title, item.seasons, item.date) == ("Wire", [2], date.today())
    assert item.requested_by("B@x.com")
    assert not item.requested_by("a@x.com")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("runs", "days_back"),
    [
        ([], 7),  # first digest: one schedule interval
        ([20], 20),  # downtime, or a new schedule
        ([None, 14], 14),  # crashed since
        ([(3, 0), 14], 14),  # every email failed since
    ],
)
async def test_deleted_starts_where_the_last_received_digest_ended(
    make, runs, days_back
):
    now = datetime.now(UTC)

    def run(value):
        if value is None:
            return _run(None)
        days, sent = value if isinstance(value, tuple) else (value, 1)
        end = now - timedelta(days=days)
        return _run({"period_end": end.isoformat(), "sent": sent})

    use_case, _ = make(runs=[run(value) for value in runs])

    summary = await use_case.execute()

    start, end = use_case.deletion_log.list_between.call_args[0]
    assert abs(start - (now - timedelta(days=days_back))) < timedelta(seconds=10)
    # The next digest starts exactly where this one stops
    assert end == datetime.fromisoformat(summary["period_end"])


@pytest.mark.asyncio
async def test_one_failure_does_not_stop_the_rest(make):
    use_case, send = make([_result("Movie", 1)], opted_out=[2])
    send.side_effect = [OSError("mailbox full"), None]

    summary = await use_case.execute()

    assert [call[0][0].id for call in send.call_args_list] == [1, 3]
    assert summary["sent"] == 1
    assert summary["failures"] == [
        {
            "email": "a@x.com",
            "title": "a@x.com",
            "action": "digest",
            "error": "mailbox full",
        }
    ]


@pytest.mark.asyncio
async def test_nothing_is_sent_when_empty(make):
    use_case, send = make([_result("Later", 30)])

    summary = await use_case.execute()

    assert summary["sent"] == 0
    assert await use_case.preview(USERS[0]) is False
    send.assert_not_called()


@pytest.mark.asyncio
async def test_preview_goes_to_one_person_even_if_unsubscribed(make):
    use_case, send = make([_result("Movie", 1)], opted_out=[1])

    assert await use_case.preview(USERS[0]) is True

    send.assert_awaited_once()
    assert send.call_args[0][0] == USERS[0]


@pytest.mark.asyncio
async def test_cannot_run_without_email_or_schedule(make):
    use_case, send = make([_result("Movie", 1)])
    use_case.schedule_times = lambda: None
    with pytest.raises(ValueError, match="no schedule"):
        await use_case.execute()
    use_case.notification_service.is_enabled.return_value = False
    with pytest.raises(ValueError, match="turned off"):
        await use_case.execute()
    send.assert_not_called()


@pytest.mark.asyncio
async def test_a_second_run_at_the_same_time_is_refused(make):
    use_case, send = make([_result("Movie", 1)])

    outcomes = await asyncio.gather(
        use_case.execute(), use_case.execute(), return_exceptions=True
    )

    assert sum(isinstance(o, RuntimeError) for o in outcomes) == 1
    assert send.await_count == len(USERS)
