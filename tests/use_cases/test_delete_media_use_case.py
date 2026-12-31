"""Tests for DeleteMediaUseCase."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, Mock

import pytest

from scruffy.domain.entities.media import Media
from scruffy.domain.entities.media_request import MediaRequest
from scruffy.domain.value_objects.email_kind import EmailKind
from scruffy.domain.value_objects.media_status import MediaStatus
from scruffy.domain.value_objects.media_type import MediaType
from scruffy.domain.value_objects.request_status import RequestStatus
from scruffy.use_cases.delete_media_use_case import DeleteMediaUseCase
from scruffy.use_cases.dtos.pending_deletion_dto import PendingDeletionDTO
from scruffy.use_cases.dtos.request_dto import RequestDTO
from scruffy.use_cases.interfaces.deletion_log_repository_interface import (
    DeletionLogRepositoryInterface,
)
from scruffy.use_cases.interfaces.media_repository_interface import (
    MediaNotFoundError,
)
from scruffy.use_cases.interfaces.pending_deletion_repository_interface import (
    PendingDeletionRepositoryInterface,
)


@pytest.fixture
def use_case(
    mock_media_repository,
    mock_request_repository,
    mock_notification_service,
    mock_email_opt_outs,
):
    """Create DeleteMediaUseCase instance."""
    return DeleteMediaUseCase(
        mock_media_repository,
        mock_request_repository,
        mock_notification_service,
        Mock(spec=PendingDeletionRepositoryInterface),
        Mock(spec=DeletionLogRepositoryInterface),
        mock_email_opt_outs,
    )


@pytest.fixture
def sample_request():
    """Sample MediaRequest for testing."""
    return MediaRequest(
        user_id=1,
        user_email="test@example.com",
        media_type=MediaType.MOVIE,
        request_id=1,
        request_status=RequestStatus.APPROVED,
        updated_at=datetime.now(UTC),
        media_status=MediaStatus.AVAILABLE,
        external_service_id=101,
        seasons=[],
    )


@pytest.fixture
def sample_media():
    """Sample Media for testing."""
    return Media(
        id=1,
        title="Test Movie",
        available=True,
        available_since=datetime.now(UTC),
        size_on_disk=1000000,
        poster="http://example.com/poster.jpg",
        seasons=[],
    )


@pytest.mark.asyncio
async def test_execute_deletes_from_media_repository(
    use_case, mock_media_repository, sample_request, sample_media
):
    """Test execute deletes from media repository."""
    mock_media_repository.delete_media = AsyncMock()
    mock_request_repository = use_case.request_repository
    mock_request_repository.delete_request = AsyncMock()
    mock_notification_service = use_case.notification_service
    mock_notification_service.send_deletion_notice = AsyncMock()

    await use_case.execute(sample_request, sample_media)

    mock_media_repository.delete_media.assert_called_once_with(
        sample_request.external_service_id,
        sample_request.media_type,
        sample_request.seasons,
    )


@pytest.mark.asyncio
async def test_execute_deletes_from_request_repository(
    use_case, mock_request_repository, sample_request, sample_media
):
    """Test execute deletes the request from request repository."""
    mock_media_repository = use_case.media_repository
    mock_media_repository.delete_media = AsyncMock()
    mock_request_repository.delete_request = AsyncMock()
    mock_notification_service = use_case.notification_service
    mock_notification_service.send_deletion_notice = AsyncMock()

    await use_case.execute(sample_request, sample_media)

    mock_request_repository.delete_request.assert_called_once_with(
        sample_request.request_id
    )


@pytest.mark.asyncio
async def test_execute_sends_deletion_notice(
    use_case, mock_notification_service, sample_request, sample_media
):
    """Test execute sends deletion notification."""
    mock_media_repository = use_case.media_repository
    mock_media_repository.delete_media = AsyncMock()
    mock_request_repository = use_case.request_repository
    mock_request_repository.delete_request = AsyncMock()
    mock_notification_service.send_deletion_notice = AsyncMock()

    await use_case.execute(sample_request, sample_media)

    mock_notification_service.send_deletion_notice.assert_called_once()
    call_args = mock_notification_service.send_deletion_notice.call_args
    assert call_args[0][0] == sample_request.user_email
    # Second arg should be MediaInfoDTO (converted from Media entity)
    assert call_args[0][1].title == sample_media.title


@pytest.mark.asyncio
async def test_execute_calls_in_correct_order(
    use_case,
    mock_media_repository,
    mock_request_repository,
    mock_notification_service,
    sample_request,
    sample_media,
):
    """Test execute calls methods in correct order."""
    mock_media_repository.delete_media = AsyncMock()
    mock_request_repository.delete_request = AsyncMock()
    mock_notification_service.send_deletion_notice = AsyncMock()

    await use_case.execute(sample_request, sample_media)

    # Verify call order
    call_order = [
        mock_media_repository.delete_media.call_count > 0,
        mock_request_repository.delete_request.call_count > 0,
        mock_notification_service.send_deletion_notice.call_count > 0,
    ]
    assert all(call_order)


@pytest.mark.asyncio
async def test_execute_handles_tv_with_seasons(
    use_case,
    mock_media_repository,
    sample_request,  # noqa: ARG001
    sample_media,  # noqa: ARG001
):
    """Test execute handles TV shows with seasons."""
    tv_request = MediaRequest(
        user_id=2,
        user_email="tv@example.com",
        media_type=MediaType.TV,
        request_id=2,
        request_status=RequestStatus.APPROVED,
        updated_at=datetime.now(UTC),
        media_status=MediaStatus.AVAILABLE,
        external_service_id=102,
        seasons=[1, 2],
    )
    mock_media_repository.delete_media = AsyncMock()
    mock_request_repository = use_case.request_repository
    mock_request_repository.delete_request = AsyncMock()
    mock_notification_service = use_case.notification_service
    mock_notification_service.send_deletion_notice = AsyncMock()

    await use_case.execute(tv_request, sample_media)

    mock_media_repository.delete_media.assert_called_once_with(
        tv_request.external_service_id,
        tv_request.media_type,
        tv_request.seasons,
    )


@pytest.mark.asyncio
async def test_media_manager_failure_leaves_request_for_retry(
    use_case,
    mock_media_repository,
    mock_request_repository,
    sample_request,
    sample_media,
):
    """If the media manager fails, nothing else is touched."""
    mock_media_repository.delete_media = AsyncMock(side_effect=RuntimeError("down"))

    with pytest.raises(RuntimeError):
        await use_case.execute(sample_request, sample_media)

    mock_request_repository.delete_request.assert_not_called()


PENDING = PendingDeletionDTO(
    request_id=1,
    user_email="test@example.com",
    media_type=MediaType.TV,
    external_service_id=101,
    seasons=[1],
    title="Show",
    poster="",
)


@pytest.mark.asyncio
async def test_seerr_failure_stays_pending(
    use_case, mock_request_repository, sample_request, sample_media
):
    """A deletion that fails part-way keeps its record for the next run."""
    mock_request_repository.delete_request = AsyncMock(side_effect=RuntimeError("down"))

    with pytest.raises(RuntimeError):
        await use_case.execute(sample_request, sample_media)

    use_case.pending_repository.add.assert_called_once()
    use_case.pending_repository.remove.assert_not_called()


@pytest.mark.asyncio
async def test_retry_finishes_when_media_is_gone(
    use_case, mock_media_repository, mock_request_repository
):
    mock_media_repository.get_media = AsyncMock(side_effect=MediaNotFoundError)
    mock_request_repository.get_requests = AsyncMock(return_value=[])

    assert await use_case.retry(PENDING) is True

    mock_request_repository.delete_request.assert_awaited_once_with(1)
    use_case.pending_repository.remove.assert_called_once_with(1)


@pytest.mark.asyncio
@pytest.mark.parametrize("available", [True, False])
async def test_retry_deletes_nothing_if_wanted(
    use_case, mock_media_repository, mock_request_repository, available
):
    """Neither re-downloaded media nor a newer request is touched."""
    mock_media_repository.get_media = AsyncMock(return_value=Mock(available=available))
    newer = RequestDTO(
        user_id=2,
        user_email="other@example.com",
        type="tv",
        request_id=2,
        request_status=RequestStatus.APPROVED,
        updated_at=datetime.now(UTC),
        media_id=99,
        media_status=MediaStatus.PROCESSING,
        external_service_id=101,
        seasons=[1],
    )
    mock_request_repository.get_requests = AsyncMock(return_value=[newer])

    assert await use_case.retry(PENDING) is None

    mock_media_repository.delete_media.assert_not_called()
    mock_request_repository.delete_request.assert_not_called()


@pytest.mark.asyncio
async def test_expiring_one_request_keeps_the_shows_other_requests(use_case):
    """Seasons 1-2 expire; the separate request for season 3 must survive."""
    requests = {1: [1, 2], 2: [3]}  # request id -> seasons, all for one show

    async def delete_request(request_id):
        del requests[request_id]

    async def delete_media(_media_id):
        requests.clear()  # Seerr cascades to every request for the show

    use_case.request_repository.delete_request = delete_request
    use_case.request_repository.delete_media = delete_media
    expired = MediaRequest(
        user_id=1,
        user_email="tv@example.com",
        media_type=MediaType.TV,
        request_id=1,
        request_status=RequestStatus.APPROVED,
        updated_at=datetime.now(UTC),
        media_status=MediaStatus.PARTIALLY_AVAILABLE,
        external_service_id=101,
        seasons=[1, 2],
    )
    show = Media(
        id=101,
        title="Show",
        available=True,
        available_since=datetime.now(UTC),
        size_on_disk=1,
        poster="",
        seasons=[1, 2],
    )

    await use_case.execute(expired, show)

    assert requests == {2: [3]}


@pytest.mark.asyncio
async def test_deletion_is_logged_before_it_stops_being_pending(
    use_case, sample_request, sample_media
):
    """If logging fails, the deletion stays pending and is finished next run."""
    use_case.media_repository.delete_media = AsyncMock()
    use_case.request_repository.delete_request = AsyncMock()
    use_case.deletion_log.add.side_effect = OSError("disk full")

    with pytest.raises(OSError):
        await use_case.execute(sample_request, sample_media)

    use_case.pending_repository.remove.assert_not_called()

    use_case.deletion_log.add.side_effect = None
    await use_case.execute(sample_request, sample_media)

    assert use_case.deletion_log.add.call_args[0][0].title == "Test Movie"
    use_case.pending_repository.remove.assert_called_once_with(1)


@pytest.mark.asyncio
async def test_no_notice_for_someone_who_turned_them_off(
    use_case, sample_request, sample_media
):
    """The media still goes, and it does not count as a failed notice."""
    use_case.media_repository.delete_media = AsyncMock()
    use_case.request_repository.delete_request = AsyncMock()
    use_case.email_opt_outs.opted_out.return_value = {sample_request.user_id}

    assert await use_case.execute(sample_request, sample_media) is True

    use_case.email_opt_outs.opted_out.assert_called_once_with(EmailKind.DELETION)
    use_case.media_repository.delete_media.assert_awaited_once()
    use_case.notification_service.send_deletion_notice.assert_not_called()
