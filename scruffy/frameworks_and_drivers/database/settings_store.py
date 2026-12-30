"""Admin settings: database values with environment fallback."""

import logging
from dataclasses import dataclass, fields

from sqlmodel import Session, select

from scruffy.domain.value_objects.retention_policy import RetentionPolicy
from scruffy.frameworks_and_drivers.config.settings import settings
from scruffy.frameworks_and_drivers.database.database import get_engine
from scruffy.frameworks_and_drivers.database.settings_model import SettingsModel
from scruffy.interface_adapters.interfaces.settings_provider_interface import (
    EmailConfig,
)

logger = logging.getLogger(__name__)


@dataclass
class AppSettings:
    """Every admin-configurable setting. Names match the env settings."""

    retention_days: int
    reminder_days: int
    extension_days: int
    app_base_url: str
    seerr_url: str
    seerr_api_key: str | None
    radarr_url: str
    radarr_api_key: str | None
    sonarr_url: str
    sonarr_api_key: str | None
    email_enabled: bool
    smtp_host: str
    smtp_port: int
    smtp_username: str | None
    smtp_password: str | None
    smtp_from_email: str
    smtp_ssl_tls: bool
    smtp_starttls: bool


_DB_KEYS = {
    "retention_days": "retention.retention_days",
    "reminder_days": "retention.reminder_days",
    "extension_days": "extension_days",
    "app_base_url": "application.app_base_url",
    "seerr_url": "services.seerr_url",
    "seerr_api_key": "services.seerr_api_key",
    "radarr_url": "services.radarr_url",
    "radarr_api_key": "services.radarr_api_key",
    "sonarr_url": "services.sonarr_url",
    "sonarr_api_key": "services.sonarr_api_key",
    "email_enabled": "notifications.email.enabled",
    "smtp_host": "notifications.email.smtp_host",
    "smtp_port": "notifications.email.smtp_port",
    "smtp_username": "notifications.email.smtp_username",
    "smtp_password": "notifications.email.smtp_password",
    "smtp_from_email": "notifications.email.smtp_from_email",
    "smtp_ssl_tls": "notifications.email.smtp_ssl_tls",
    "smtp_starttls": "notifications.email.smtp_starttls",
}


def _resolve(name: str, stored: str | None):
    """Stored value if set and valid, else the env value."""
    default = getattr(settings, name)
    if default is not None and not isinstance(default, (bool, int, str)):
        default = str(default)  # e.g. HttpUrl
    if not stored:
        return default
    if isinstance(default, bool):
        return stored.lower() in ("true", "1", "yes")
    if isinstance(default, int):
        try:
            return int(stored)
        except ValueError:
            logger.warning(
                "Invalid setting in DB, using env default",
                extra={"setting": name, "value": stored},
            )
            return default
    return stored


def read_settings() -> AppSettings:
    """Read all settings in one query."""
    with Session(get_engine()) as session:
        rows = {r.key: r.value for r in session.exec(select(SettingsModel))}
    return AppSettings(
        **{
            f.name: _resolve(f.name, rows.get(_DB_KEYS[f.name]))
            for f in fields(AppSettings)
        }
    )


def update_settings(**changes: str | int | bool | None) -> None:
    """Store the given settings in one transaction. None means unchanged.

    Raises ValueError, storing nothing, if the reminder window would not be
    shorter than the retention period.
    """
    changes = {name: value for name, value in changes.items() if value is not None}
    if changes.keys() & {"retention_days", "reminder_days"}:
        current = read_settings()
        retention = int(changes.get("retention_days") or current.retention_days)
        reminder = int(changes.get("reminder_days") or current.reminder_days)
        if reminder >= retention:
            raise ValueError("Reminder days must be less than retention days")
    with Session(get_engine()) as session:
        for name, value in changes.items():
            text = str(value).lower() if isinstance(value, bool) else str(value)
            session.merge(SettingsModel(key=_DB_KEYS[name], value=text))
        session.commit()
    logger.info("Updated settings", extra={"settings": sorted(changes)})


def get_retention_policy() -> RetentionPolicy:
    """Current retention policy."""
    current = read_settings()
    return RetentionPolicy(
        retention_days=current.retention_days,
        reminder_days=current.reminder_days,
    )


class SettingsProvider:
    """ISettingsProvider for gateways and the email client. Reads live values."""

    def get_services_config(self) -> AppSettings:
        return read_settings()

    def get_email_config(self) -> EmailConfig:
        current = read_settings()
        return EmailConfig(
            enabled=current.email_enabled,
            smtp_host=current.smtp_host,
            smtp_port=current.smtp_port,
            smtp_username=current.smtp_username,
            smtp_password=current.smtp_password,
            smtp_from_email=current.smtp_from_email,
            smtp_ssl_tls=current.smtp_ssl_tls,
            smtp_starttls=current.smtp_starttls,
        )

    def get_app_base_url(self) -> str:
        return read_settings().app_base_url
