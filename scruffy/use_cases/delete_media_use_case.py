"""Use case for deleting media and sending notifications."""

import asyncio
import logging

from scruffy.domain.entities.media import Media
from scruffy.domain.entities.media_request import MediaRequest
from scruffy.domain.value_objects.email_kind import EmailKind
from scruffy.domain.value_objects.request_status import RequestStatus
from scruffy.use_cases.dtos.media_info_dto import MediaInfoDTO
from scruffy.use_cases.dtos.pending_deletion_dto import PendingDeletionDTO
from scruffy.use_cases.interfaces.deletion_log_repository_interface import (
    DeletionLogRepositoryInterface,
)
from scruffy.use_cases.interfaces.email_opt_out_repository_interface import (
    EmailOptOutRepositoryInterface,
)
from scruffy.use_cases.interfaces.media_repository_interface import (
    MediaNotFoundError,
    MediaRepositoryInterface,
)
from scruffy.use_cases.interfaces.notification_service_interface import (
    NotificationServiceInterface,
)
from scruffy.use_cases.interfaces.pending_deletion_repository_interface import (
    PendingDeletionRepositoryInterface,
)
from scruffy.use_cases.interfaces.request_repository_interface import (
    RequestRepositoryInterface,
)

logger = logging.getLogger(__name__)


class DeleteMediaUseCase:
    """Handles media deletion, including finishing interrupted ones."""

    def __init__(
        self,
        media_repository: MediaRepositoryInterface,
        request_repository: RequestRepositoryInterface,
        notification_service: NotificationServiceInterface,
        pending_repository: PendingDeletionRepositoryInterface,
        deletion_log: DeletionLogRepositoryInterface,
        email_opt_outs: EmailOptOutRepositoryInterface,
    ):
        """Initialize with required dependencies."""
        self.media_repository = media_repository
        self.request_repository = request_repository
        self.notification_service = notification_service
        self.pending_repository = pending_repository
        self.deletion_log = deletion_log
        self.email_opt_outs = email_opt_outs
        logger.debug("Initialized DeleteMediaUseCase")

    async def execute(self, request: MediaRequest, media: Media) -> bool:
        """Delete media, then notify. Returns False if only the notice failed."""
        if request.external_service_id is None:
            raise ValueError("Request has no media to delete")
        return await self._delete(
            PendingDeletionDTO(
                request_id=request.request_id,
                user_email=request.user_email,
                media_type=request.media_type,
                external_service_id=request.external_service_id,
                seasons=request.seasons,
                title=media.title,
                poster=media.poster,
                tmdb_id=request.tmdb_id,
                user_id=request.user_id,
            )
        )

    async def pending(self) -> list[PendingDeletionDTO]:
        """Deletions that started and have not finished."""
        return await asyncio.to_thread(self.pending_repository.list_all)

    async def discard(self, request_id: int) -> None:
        """Drop an unfinished deletion that should no longer happen."""
        await asyncio.to_thread(self.pending_repository.remove, request_id)

    async def retry(self, pending: PendingDeletionDTO) -> bool | None:
        """Finish an interrupted deletion.

        Returns None, deleting nothing, if the media is fully available again
        (the normal retention rules apply to it) or a newer request wants it.
        """
        try:
            info = await self.media_repository.get_media(
                pending.external_service_id, pending.media_type, pending.seasons
            )
            if info.available:
                return None
        except MediaNotFoundError:
            pass
        if await self._wanted_again(pending):
            await self.discard(pending.request_id)
            return None
        return await self._delete(pending)

    async def _wanted_again(self, pending: PendingDeletionDTO) -> bool:
        return any(
            other.request_id != pending.request_id
            and other.request_status is not RequestStatus.DECLINED
            and other.type == pending.media_type.value
            and other.external_service_id == pending.external_service_id
            and (not pending.seasons or bool(set(other.seasons) & set(pending.seasons)))
            for other in await self.request_repository.get_requests()
        )

    async def _delete(self, pending: PendingDeletionDTO) -> bool:
        """Delete everywhere. Recorded first so a partial failure is retried."""
        log = {"request_id": pending.request_id, "title": pending.title}
        logger.info("Starting media deletion", extra=log)

        await asyncio.to_thread(self.pending_repository.add, pending)
        await self.media_repository.delete_media(
            pending.external_service_id, pending.media_type, pending.seasons
        )
        await self.request_repository.delete_request(pending.request_id)
        # Before the pending record goes, so an interruption cannot lose it
        await asyncio.to_thread(self.deletion_log.add, pending)
        await self.discard(pending.request_id)

        logger.info("Media deletion completed", extra=log)
        if not pending.user_email:
            return True
        try:
            if pending.user_id in await asyncio.to_thread(
                self.email_opt_outs.opted_out, EmailKind.DELETION
            ):
                return True
            await self.notification_service.send_deletion_notice(
                pending.user_email,
                MediaInfoDTO(
                    available_since=None,
                    available=False,
                    id=pending.external_service_id,
                    poster=pending.poster,
                    seasons=pending.seasons,
                    size_on_disk=0,
                    title=pending.title,
                ),
                pending.media_type,
                pending.tmdb_id,
            )
        except Exception as e:
            logger.error(
                "Failed to send deletion notice", extra={**log, "error": str(e)}
            )
            return False
        return True
