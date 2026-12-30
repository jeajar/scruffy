"""Admin routes for application settings."""

import asyncio
import logging

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from scruffy.frameworks_and_drivers.api.auth import AdminUser
from scruffy.frameworks_and_drivers.api.dependencies import ContainerDep
from scruffy.frameworks_and_drivers.api.routes.media import invalidate_media_list_cache
from scruffy.frameworks_and_drivers.database.settings_store import (
    read_settings,
    update_settings,
)
from scruffy.interface_adapters.gateways.radarr_gateway import RadarrGateway
from scruffy.interface_adapters.gateways.seerr_gateway import SeerrGateway
from scruffy.interface_adapters.gateways.sonarr_gateway import SonarrGateway

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/admin/settings", tags=["admin", "settings"])


# --- Response/Request models ---


class ServiceConfigResponse(BaseModel):
    """Service config as returned by API (api_key masked)."""

    url: str
    api_key_set: bool


class ServicesResponse(BaseModel):
    """Services section.

    NOTE: field stays "overseerr" for frontend API compatibility (Seerr uses
    the same request-management API as the now-discontinued Overseerr).
    """

    overseerr: ServiceConfigResponse
    radarr: ServiceConfigResponse
    sonarr: ServiceConfigResponse


class EmailConfigResponse(BaseModel):
    """Email config as returned by API (password masked)."""

    enabled: bool
    smtp_host: str
    smtp_port: int
    smtp_username: str | None
    smtp_password_set: bool
    smtp_from_email: str
    smtp_ssl_tls: bool
    smtp_starttls: bool


class NotificationsResponse(BaseModel):
    """Notifications section."""

    email: EmailConfigResponse


class SettingsResponse(BaseModel):
    """Settings as returned by API."""

    retention_days: int
    reminder_days: int
    extension_days: int
    app_base_url: str
    services: ServicesResponse
    notifications: NotificationsResponse


class ServiceConfigUpdate(BaseModel):
    """Partial service config update."""

    url: str | None = None
    api_key: str | None = None


class ServicesUpdate(BaseModel):
    """Partial services update.

    NOTE: field stays "overseerr" for frontend API compatibility.
    """

    overseerr: ServiceConfigUpdate | None = None
    radarr: ServiceConfigUpdate | None = None
    sonarr: ServiceConfigUpdate | None = None


class EmailConfigUpdate(BaseModel):
    """Partial email config update."""

    enabled: bool | None = None
    smtp_host: str | None = None
    smtp_port: int | None = Field(None, ge=1, le=65535)
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str | None = None
    smtp_ssl_tls: bool | None = None
    smtp_starttls: bool | None = None


class NotificationsUpdate(BaseModel):
    """Partial notifications update."""

    email: EmailConfigUpdate | None = None


class SettingsUpdate(BaseModel):
    """Payload to update settings."""

    retention_days: int | None = Field(None, ge=1, le=365)
    reminder_days: int | None = Field(None, ge=1, le=365)
    extension_days: int | None = Field(None, ge=1, le=365)
    app_base_url: str | None = None
    services: ServicesUpdate | None = None
    notifications: NotificationsUpdate | None = None


# --- Helpers ---


def _build_settings_response() -> SettingsResponse:
    """Build full settings response from store."""
    current = read_settings()
    return SettingsResponse(
        retention_days=current.retention_days,
        reminder_days=current.reminder_days,
        extension_days=current.extension_days,
        app_base_url=current.app_base_url,
        services=ServicesResponse(
            overseerr=ServiceConfigResponse(
                url=current.seerr_url,
                api_key_set=bool(current.seerr_api_key),
            ),
            radarr=ServiceConfigResponse(
                url=current.radarr_url,
                api_key_set=bool(current.radarr_api_key),
            ),
            sonarr=ServiceConfigResponse(
                url=current.sonarr_url,
                api_key_set=bool(current.sonarr_api_key),
            ),
        ),
        notifications=NotificationsResponse(
            email=EmailConfigResponse(
                enabled=current.email_enabled,
                smtp_host=current.smtp_host,
                smtp_port=current.smtp_port,
                smtp_username=current.smtp_username,
                smtp_password_set=bool(current.smtp_password),
                smtp_from_email=current.smtp_from_email,
                smtp_ssl_tls=current.smtp_ssl_tls,
                smtp_starttls=current.smtp_starttls,
            ),
        ),
    )


def _changes(body: SettingsUpdate) -> dict:
    """Flatten the nested payload into setting names."""
    changes = body.model_dump(
        include={"retention_days", "reminder_days", "extension_days", "app_base_url"}
    )
    if body.services is not None:
        for name, service in (
            ("seerr", body.services.overseerr),
            ("radarr", body.services.radarr),
            ("sonarr", body.services.sonarr),
        ):
            if service is not None:
                changes[f"{name}_url"] = service.url
                changes[f"{name}_api_key"] = service.api_key
    if body.notifications is not None and body.notifications.email is not None:
        email = body.notifications.email.model_dump()
        changes["email_enabled"] = email.pop("enabled")
        changes.update(email)
    return changes


# --- Routes ---


@router.get("", response_model=SettingsResponse)
async def get_settings(_user: AdminUser) -> SettingsResponse:
    """Get current admin settings. Admin only."""
    return await asyncio.to_thread(_build_settings_response)


@router.patch("", response_model=SettingsResponse)
async def update_admin_settings(
    body: SettingsUpdate,
    _user: AdminUser,
) -> SettingsResponse:
    """Update admin settings, all or nothing. Admin only."""
    try:
        await asyncio.to_thread(update_settings, **_changes(body))
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)
        ) from e
    invalidate_media_list_cache()
    return await asyncio.to_thread(_build_settings_response)


@router.post("/services/test/{service}")
async def test_service_connection(
    service: str,
    _user: AdminUser,
    container: ContainerDep,
) -> dict:
    """
    Test connection to Seerr, Radarr, or Sonarr.

    Service must be one of: overseerr, radarr, sonarr (kept as "overseerr" for
    frontend API compatibility).
    """
    service = service.lower()
    gateway: SeerrGateway | RadarrGateway | SonarrGateway
    if service == "overseerr":
        gateway = container.seerr_gateway
    elif service == "radarr":
        gateway = container.radarr_gateway
    elif service == "sonarr":
        gateway = container.sonarr_gateway
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown service: {service}. Use overseerr, radarr, or sonarr.",
        )

    ok = await gateway.status()
    return {
        "service": service,
        "status": "ok" if ok else "failed",
        "message": "Connection successful" if ok else "Connection failed",
    }
