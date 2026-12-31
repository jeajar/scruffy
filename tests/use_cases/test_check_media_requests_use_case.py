"""Tests for CheckMediaRequestsUseCase."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, Mock

import pytest

from scruffy.domain.value_objects.media_status import MediaStatus
from scruffy.domain.value_objects.request_status import RequestStatus
from scruffy.use_cases.check_media_requests_use_case import CheckMediaRequestsUseCase
from scruffy.use_cases.dtos.request_dto import RequestDTO


@pytest.fixture
def use_case(
    mock_request_repository,
    mock_media_repository,
    mock_extension_repository,
    mock_reminder_repository,
    mock_notification_service,
    mock_email_opt_outs,
    get_policy,
):
    """Create CheckMediaRequestsUseCase instance."""
    mock_extension_repository.get_extension_dates.return_value = {}
    mock_extension_repository.get_extension_days.return_value = 7
    mock_reminder_repository.get_reminder_dates.return_value = {}
    mock_notification_service.is_enabled.return_value = False
    return CheckMediaRequestsUseCase(
        mock_request_repository,
        mock_media_repository,
        mock_extension_repository,
        mock_reminder_repository,
        mock_notification_service,
        mock_email_opt_outs,
        get_policy,
    )


@pytest.fixture
def get_policy(retention_policy):
    return Mock(return_value=retention_policy)


@pytest.mark.asyncio
async def test_execute_filters_by_media_status(
    use_case,
    mock_request_repository,
    mock_media_repository,
    sample_media_info_dto,
):
    """Test execute filters to only AVAILABLE and PARTIALLY_AVAILABLE requests."""
    available_request = RequestDTO(
        user_id=1,
        user_email="test@example.com",
        type="movie",
        request_id=1,
        request_status=RequestStatus.APPROVED,
        updated_at=datetime(2020, 1, 1, tzinfo=UTC),
        media_status=MediaStatus.AVAILABLE,
        media_id=99,
        external_service_id=101,
        seasons=[],
    )
    partially_available_request = RequestDTO(
        user_id=2,
        user_email="test2@example.com",
        type="movie",
        request_id=2,
        request_status=RequestStatus.APPROVED,
        updated_at=datetime(2020, 1, 1, tzinfo=UTC),
        media_status=MediaStatus.PARTIALLY_AVAILABLE,
        media_id=100,
        external_service_id=102,
        seasons=[],
    )
    pending_request = RequestDTO(
        user_id=3,
        user_email="test3@example.com",
        type="movie",
        request_id=3,
        request_status=RequestStatus.APPROVED,
        updated_at=datetime(2020, 1, 1, tzinfo=UTC),
        media_status=MediaStatus.PENDING,
        media_id=101,
        external_service_id=103,
        seasons=[],
    )

    mock_request_repository.get_requests = AsyncMock(
        return_value=[available_request, partially_available_request, pending_request]
    )
    mock_media_repository.get_media = AsyncMock(return_value=sample_media_info_dto)

    results = (await use_case.execute()).results

    # Should only return available and partially available
    assert len(results) == 2
    assert all(
        result.request.media_status
        in [MediaStatus.AVAILABLE, MediaStatus.PARTIALLY_AVAILABLE]
        for result in results
    )


@pytest.mark.asyncio
async def test_execute_filters_unavailable_media(
    use_case,
    mock_request_repository,
    mock_media_repository,
    sample_request_dto_movie,
    sample_media_info_dto_unavailable,
):
    """Test execute filters out unavailable media."""
    mock_request_repository.get_requests = AsyncMock(
        return_value=[sample_request_dto_movie]
    )
    mock_media_repository.get_media = AsyncMock(
        return_value=sample_media_info_dto_unavailable
    )

    results = (await use_case.execute()).results

    assert len(results) == 0


@pytest.mark.asyncio
async def test_execute_returns_empty_list_when_no_requests(
    use_case, mock_request_repository
):
    """Test execute returns empty list when no requests."""
    mock_request_repository.get_requests = AsyncMock(return_value=[])

    results = (await use_case.execute()).results

    assert results == []


@pytest.mark.asyncio
async def test_execute_returns_dtos(
    use_case,
    mock_request_repository,
    mock_media_repository,
    sample_request_dto_movie,
    sample_media_info_dto,
):
    """Test execute returns DTOs with retention information."""
    mock_request_repository.get_requests = AsyncMock(
        return_value=[sample_request_dto_movie]
    )
    mock_media_repository.get_media = AsyncMock(return_value=sample_media_info_dto)

    results = (await use_case.execute()).results

    assert len(results) == 1
    result = results[0]
    assert result.request == sample_request_dto_movie
    assert result.media == sample_media_info_dto
    assert result.retention.remind is not None
    assert result.retention.delete is not None
    assert isinstance(result.retention.days_left, int)


@pytest.mark.asyncio
async def test_execute_reminder_sent_true_when_reminder_exists(
    use_case,
    mock_request_repository,
    mock_media_repository,
    mock_reminder_repository,
    sample_request_dto_movie,
    sample_media_info_dto,
):
    """Test execute sets reminder_sent=True when reminder was sent."""
    mock_reminder_repository.get_reminder_dates = Mock(
        return_value={sample_request_dto_movie.request_id: datetime.now(UTC)}
    )
    mock_request_repository.get_requests = AsyncMock(
        return_value=[sample_request_dto_movie]
    )
    mock_media_repository.get_media = AsyncMock(return_value=sample_media_info_dto)

    results = (await use_case.execute()).results

    assert len(results) == 1
    assert results[0].retention.reminder_sent is True
    mock_reminder_repository.get_reminder_dates.assert_called_once_with(
        [sample_request_dto_movie.request_id]
    )


@pytest.mark.asyncio
async def test_execute_reminder_sent_false_when_no_reminder(
    use_case,
    mock_request_repository,
    mock_media_repository,
    sample_request_dto_movie,
    sample_media_info_dto,
):
    """Test execute sets reminder_sent=False when no reminder was sent."""
    mock_request_repository.get_requests = AsyncMock(
        return_value=[sample_request_dto_movie]
    )
    mock_media_repository.get_media = AsyncMock(return_value=sample_media_info_dto)

    results = (await use_case.execute()).results

    assert len(results) == 1
    assert results[0].retention.reminder_sent is False


@pytest.mark.asyncio
async def test_execute_handles_tv_requests(
    use_case,
    mock_request_repository,
    mock_media_repository,
    sample_request_dto_tv,
    sample_media_info_dto_tv,
):
    """Test execute handles TV requests with seasons."""
    mock_request_repository.get_requests = AsyncMock(
        return_value=[sample_request_dto_tv]
    )
    mock_media_repository.get_media = AsyncMock(return_value=sample_media_info_dto_tv)

    results = (await use_case.execute()).results

    assert len(results) == 1
    result = results[0]
    assert result.request.type == "tv"
    assert result.request.seasons == [1, 2]
    assert result.media.seasons == [1, 2]


@pytest.mark.asyncio
async def test_execute_reports_failed_lookups(
    use_case,
    mock_request_repository,
    mock_media_repository,
    sample_request_dto_movie,
):
    mock_request_repository.get_requests = AsyncMock(
        return_value=[sample_request_dto_movie]
    )
    mock_media_repository.get_media = AsyncMock(side_effect=RuntimeError("down"))

    checked = await use_case.execute()

    assert checked.results == []
    assert [(f["action"], f["error"]) for f in checked.failures] == [("lookup", "down")]


def _request(request_id, sample, **changes):
    return replace(sample, request_id=request_id, **changes)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status",
    [RequestStatus.PENDING_APPROVAL, RequestStatus.DECLINED, RequestStatus.FAILED],
)
async def test_unapproved_requests_are_ignored(
    use_case,
    mock_request_repository,
    mock_media_repository,
    sample_request_dto_movie,
    sample_media_info_dto,
    status,
):
    """Neither the list nor the jobs see a request that was not approved."""
    mock_request_repository.get_requests = AsyncMock(
        return_value=[
            _request(1, sample_request_dto_movie, request_status=status),
            _request(
                2, sample_request_dto_movie, request_status=RequestStatus.COMPLETED
            ),
        ]
    )
    mock_media_repository.get_media = AsyncMock(return_value=sample_media_info_dto)

    results = (await use_case.execute()).results
    listed = await use_case.list_requests()

    assert [r.request.request_id for r in results] == [2]
    assert [r.request.request_id for r in listed.tracked] == [2]
    assert listed.processing == []


@pytest.mark.asyncio
async def test_list_requests_keeps_processing_apart(
    use_case,
    mock_request_repository,
    mock_media_repository,
    sample_request_dto_movie,
    sample_media_info_dto_unavailable,
):
    """Processing requests are listed, but never handed to the jobs."""
    base = sample_request_dto_movie
    mock_request_repository.get_requests = AsyncMock(
        return_value=[
            # Partial: known to Seerr as available, but files are missing
            _request(1, base),
            _request(2, base, media_status=MediaStatus.PROCESSING),
            _request(
                3,
                base,
                media_status=MediaStatus.PENDING,
                external_service_id=None,
                tmdb_id=42,
            ),
            _request(
                4,
                base,
                media_status=MediaStatus.PENDING,
                external_service_id=None,
                tmdb_id=None,
            ),
            _request(5, base, media_status=MediaStatus.DELETED),
        ]
    )
    mock_media_repository.get_media = AsyncMock(
        return_value=sample_media_info_dto_unavailable
    )
    from_seerr = replace(sample_media_info_dto_unavailable, title="From Seerr")
    mock_request_repository.get_media_details = AsyncMock(return_value=from_seerr)

    listed = await use_case.list_requests()

    assert listed.tracked == []
    assert [p.request.request_id for p in listed.processing] == [1, 2, 3]
    assert listed.processing[2].media.title == "From Seerr"
    assert [f["request_id"] for f in listed.failures] == [4]
    assert (await use_case.execute()).results == []


@pytest.mark.asyncio
async def test_deletion_does_not_wait_for_reminders_turned_off(
    use_case,
    mock_request_repository,
    mock_media_repository,
    mock_reminder_repository,
    mock_notification_service,
    mock_email_opt_outs,
    sample_request_dto_movie,
    sample_media_info_dto,
):
    """Overdue media waits for a reminder, unless the requester wants none."""
    overdue = replace(
        sample_media_info_dto, available_since=datetime.now(UTC) - timedelta(days=60)
    )
    mock_request_repository.get_requests = AsyncMock(
        return_value=[
            sample_request_dto_movie,
            replace(sample_request_dto_movie, request_id=2, user_id=2),
        ]
    )
    mock_media_repository.get_media = AsyncMock(return_value=overdue)
    mock_reminder_repository.get_reminder_dates.return_value = {}
    mock_notification_service.is_enabled.return_value = True
    mock_email_opt_outs.opted_out.return_value = {2}

    results = (await use_case.execute()).results

    assert [r.retention.delete for r in results] == [False, True]


@pytest.mark.asyncio
async def test_one_policy_for_the_whole_run(
    use_case,
    get_policy,
    mock_request_repository,
    mock_media_repository,
    sample_request_dto_movie,
    sample_media_info_dto,
):
    """Saving settings during a run cannot split it between two policies."""
    mock_request_repository.get_requests = AsyncMock(
        return_value=[_request(i, sample_request_dto_movie) for i in range(3)]
    )
    mock_media_repository.get_media = AsyncMock(return_value=sample_media_info_dto)

    assert len((await use_case.execute()).results) == 3

    get_policy.assert_called_once_with()
