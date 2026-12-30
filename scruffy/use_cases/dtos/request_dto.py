from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

from scruffy.domain.value_objects.media_status import MediaStatus
from scruffy.domain.value_objects.request_status import RequestStatus


def _extract_tmdb_id(media: dict, media_type: str) -> int | None:
    """Extract TMDB ID from Seerr media object for media page URLs."""
    # Seerr: media.movie.tmdbId or media.tv.tmdbId
    sub = media.get("movie") if media_type == "movie" else media.get("tv")
    if isinstance(sub, dict) and "tmdbId" in sub:
        return int(sub["tmdbId"])
    # Fallback: media.tmdbId (some API versions)
    if "tmdbId" in media:
        return int(media["tmdbId"])
    return None


def _requester_name(user: dict) -> str | None:
    """Display name, never a full email (Seerr falls back to it)."""
    name = user.get("displayName")
    return name.split("@")[0] if name else None


@dataclass(frozen=True)
class RequestDTO:
    """Data Transfer Object for media requests."""

    user_id: int
    user_email: str
    type: Literal["movie", "tv"]
    request_id: int
    request_status: RequestStatus
    updated_at: datetime
    media_id: int
    media_status: MediaStatus
    external_service_id: int | None  # None until sent to Radarr/Sonarr
    seasons: list[int]
    tmdb_id: int | None = None
    created_at: datetime | None = None
    requester_name: str | None = None
    requester_plex_id: int | None = None

    @classmethod
    def from_seerr_response(cls, response: dict) -> "RequestDTO":
        """Create DTO from Seerr API response."""
        media: dict = response.get("media", {})

        # Handle request status - Seerr can return either integer or string
        raw_status = response.get("status")
        if raw_status is None:
            request_status = RequestStatus.PENDING_APPROVAL
        elif isinstance(raw_status, int):
            # Direct integer mapping to enum values
            try:
                request_status = RequestStatus(raw_status)
            except (ValueError, TypeError):
                request_status = RequestStatus.PENDING_APPROVAL
        else:
            # Map Seerr status strings to RequestStatus enum
            status_map = {
                "pendingApproval": RequestStatus.PENDING_APPROVAL,
                "pendingapproval": RequestStatus.PENDING_APPROVAL,
                "approved": RequestStatus.APPROVED,
                "declined": RequestStatus.DECLINED,
                "failed": RequestStatus.FAILED,
                "completed": RequestStatus.COMPLETED,
            }
            request_status = status_map.get(
                str(raw_status).lower(), RequestStatus.PENDING_APPROVAL
            )

        # Handle media status - Seerr can return either integer or string
        raw_media_status = media.get("status")
        if raw_media_status is None:
            media_status = MediaStatus.UNKNOWN
        elif isinstance(raw_media_status, int):
            # Direct integer mapping to enum values
            try:
                media_status = MediaStatus(raw_media_status)
            except (ValueError, TypeError):
                media_status = MediaStatus.UNKNOWN
        else:
            # Map Seerr media status strings to MediaStatus enum
            media_status_map = {
                "unknown": MediaStatus.UNKNOWN,
                "pending": MediaStatus.PENDING,
                "processing": MediaStatus.PROCESSING,
                "partiallyAvailable": MediaStatus.PARTIALLY_AVAILABLE,
                "partiallyavailable": MediaStatus.PARTIALLY_AVAILABLE,
                "available": MediaStatus.AVAILABLE,
                "blocklisted": MediaStatus.BLOCKLISTED,
                "deleted": MediaStatus.DELETED,
            }
            media_status_str = str(raw_media_status).lower()
            media_status = media_status_map.get(media_status_str, MediaStatus.UNKNOWN)

        media_type = response.get("type", "movie")
        tmdb_id = _extract_tmdb_id(media, media_type)

        requester: Any = response.get("requestedBy") or {}
        created_at = response.get("createdAt")

        return cls(
            user_id=requester.get("id"),
            user_email=requester.get("email"),
            type=response["type"],
            request_id=response["id"],
            updated_at=datetime.fromisoformat(media["updatedAt"]),
            request_status=request_status,
            media_id=media["id"],
            media_status=media_status,
            external_service_id=media.get("externalServiceId"),
            seasons=[season["seasonNumber"] for season in response.get("seasons", [])],
            tmdb_id=tmdb_id,
            created_at=datetime.fromisoformat(created_at) if created_at else None,
            requester_name=_requester_name(requester),
            requester_plex_id=requester.get("plexId"),
        )

    def json(self):
        """Convert to JSON-serializable dict."""
        return {
            "user_id": int(self.user_id),
            "user_email": str(self.user_email),
            "type": str(self.type),
            "request_id": int(self.request_id),
            "request_status": self.request_status.name,
            "updated_at": self.updated_at.isoformat(),
            "media_id": int(self.media_id),
            "media_status": self.media_status.name,
            "external_service_id": self.external_service_id,
            "seasons": list(self.seasons),
            "tmdb_id": self.tmdb_id,
        }
