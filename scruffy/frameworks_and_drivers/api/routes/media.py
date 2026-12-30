"""Media listing routes."""

import asyncio
import logging
import time
from dataclasses import asdict, dataclass

from fastapi import APIRouter, HTTPException

from scruffy.frameworks_and_drivers.api.auth import AuthenticatedUser, PlexUser
from scruffy.frameworks_and_drivers.api.dependencies import ContainerDep
from scruffy.frameworks_and_drivers.database.settings_store import read_settings
from scruffy.frameworks_and_drivers.di.container import Container
from scruffy.use_cases.dtos.media_check_result_dto import RetentionResultDTO
from scruffy.use_cases.dtos.media_info_dto import MediaInfoDTO
from scruffy.use_cases.dtos.request_dto import RequestDTO

logger = logging.getLogger(__name__)

router = APIRouter(tags=["media"])


def media_info_to_dict(media: MediaInfoDTO) -> dict:
    """Convert a MediaInfoDTO to its JSON-serializable representation.

    Shared by the `/api/media` and `/check/sync` routes so both stay in sync.
    """
    return {
        "id": media.id,
        "title": media.title,
        "poster": media.poster,
        "seasons": media.seasons,
        "size_on_disk": media.size_on_disk,
        "available_since": (
            media.available_since.isoformat() if media.available_since else None
        ),
        "available": media.available,
    }


def _list_item(
    request: RequestDTO, media: MediaInfoDTO, retention: RetentionResultDTO | None
) -> dict:
    """Shape one request for the list. Retention is None while processing."""
    return {
        "request": {
            "id": request.request_id,
            "type": request.type,
            "tmdb_id": request.tmdb_id,
            "requester": request.requester_name,
            "requested_at": (
                request.created_at.isoformat() if request.created_at else None
            ),
        },
        "media": {
            **media_info_to_dict(media),
            "backdrop": media.backdrop,
            "episodes_available": media.episodes_available,
            "episodes_total": media.episodes_total,
        },
        "retention": asdict(retention) if retention else None,
    }


@dataclass(frozen=True)
class _Snapshot:
    items: list[tuple[RequestDTO, dict]]
    failed_lookups: int
    fresh_until: float


# Building the list takes a call per request, so the last one is served right
# away and refreshed in the background once it is older than this.
_FRESH_SECONDS = 60
_snapshot: _Snapshot | None = None
_refresh: asyncio.Task[_Snapshot] | None = None


def invalidate_media_list_cache() -> None:
    """Forget the list, including a refresh that started before this change."""
    global _snapshot, _refresh
    _snapshot = None
    _refresh = None


async def _build(container: Container) -> _Snapshot:
    listed = await container.check_media_requests_use_case.list_requests(
        container.retention_calculator
    )
    # Soonest deletion first, then whatever is still processing
    tracked = sorted(listed.tracked, key=lambda r: r.retention.days_left)
    return _Snapshot(
        items=[
            *(
                (r.request, _list_item(r.request, r.media, r.retention))
                for r in tracked
            ),
            *(
                (r.request, _list_item(r.request, r.media, None))
                for r in listed.processing
            ),
        ],
        failed_lookups=len(listed.failures),
        fresh_until=time.monotonic() + _FRESH_SECONDS,
    )


async def _load(container: Container) -> _Snapshot:
    """Build the list and keep it, unless it was invalidated meanwhile."""
    global _snapshot, _refresh
    task = asyncio.current_task()
    snapshot = None
    try:
        snapshot = await _build(container)
        return snapshot
    except Exception as e:
        logger.error("Failed to fetch media list", extra={"error": str(e)})
        raise
    finally:
        if _refresh is task:
            # A failure drops the old list too, so it can't be served forever
            _snapshot = snapshot
            _refresh = None


async def _get_snapshot(container: Container) -> tuple[_Snapshot, bool]:
    """The current list, and whether a newer one is on its way."""
    global _refresh
    snapshot = _snapshot
    if snapshot and time.monotonic() < snapshot.fresh_until:
        return snapshot, False
    if _refresh is None:
        _refresh = asyncio.create_task(_load(container))
        # Nobody may be waiting for it; _load already logged any error
        _refresh.add_done_callback(lambda t: t.cancelled() or t.exception())
    if snapshot:
        return snapshot, True
    # Shielded: others may be waiting for the same task
    return await asyncio.shield(_refresh), False


def _is_mine(request: RequestDTO, user: PlexUser) -> bool:
    if request.requester_plex_id:
        return request.requester_plex_id == user.id
    return bool(user.email) and (request.user_email or "").lower() == user.email.lower()


@router.get("/api/media")
async def get_media_list(container: ContainerDep, user: AuthenticatedUser):
    """
    List approved requests with their retention, or null while processing.

    May return a slightly old list with `refreshing` set; ask again shortly.
    Requires authentication via Seerr session.
    """
    try:
        snapshot, refreshing = await _get_snapshot(container)
    except Exception as e:
        raise HTTPException(status_code=500, detail="Failed to fetch media list") from e

    current = read_settings()
    return {
        "media": [
            {**item, "mine": _is_mine(request, user)}
            for request, item in snapshot.items
        ],
        "count": len(snapshot.items),
        "failed_lookups": snapshot.failed_lookups,
        "refreshing": refreshing,
        # NOTE: JSON key stays "overseerr_url" for frontend API compatibility.
        "overseerr_url": current.seerr_url.rstrip("/") if current.seerr_url else None,
        "extension_days": current.extension_days,
    }
