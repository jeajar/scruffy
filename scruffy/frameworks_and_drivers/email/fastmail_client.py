from datetime import date, timedelta
from pathlib import Path

from fastapi_mail import (
    ConnectionConfig,
    FastMail,
    MessageSchema,
    MessageType,
    MultipartSubtypeEnum,
)
from jinja2 import Environment, FileSystemLoader, select_autoescape
from pydantic import SecretStr

from scruffy.domain.value_objects import SCRUFFY_QUOTES
from scruffy.domain.value_objects.media_type import MediaType
from scruffy.frameworks_and_drivers.config.settings import settings
from scruffy.frameworks_and_drivers.utils.signing import digest_token
from scruffy.interface_adapters.interfaces.email_client_interface import IEmailClient
from scruffy.interface_adapters.interfaces.settings_provider_interface import (
    ISettingsProvider,
)
from scruffy.use_cases.dtos.digest_dto import DigestDTO, UserDTO
from scruffy.use_cases.dtos.media_info_dto import MediaInfoDTO

# Mail apps cut off long messages, which would hide the unsubscribe link
_DIGEST_ROWS = 25


def _day(value: date) -> str:
    return f"{value:%B} {value.day}"


def _season_label(seasons: list[int]) -> str:
    """Name the seasons the way the web UI does. Season 0 is the specials."""
    numbers = [str(season) for season in seasons if season != 0]
    parts = []
    if numbers:
        noun = "Season" if len(numbers) == 1 else "Seasons"
        parts.append(f"{noun} {', '.join(numbers)}")
    if 0 in seasons:
        parts.append("Specials")
    return " and ".join(parts)


def _full_title(media: MediaInfoDTO) -> str:
    label = _season_label(media.seasons)
    return f"{media.title} ({label})" if label else media.title


class FastMailClient(IEmailClient):
    """FastMail wrapper for sending emails."""

    def __init__(self, settings_provider: "ISettingsProvider | None" = None):
        """Initialize email client. Uses settings_provider for DB-backed config, else env."""
        self._settings_provider = settings_provider
        templates_path = Path(__file__).parent.parent.parent / "templates"
        self.template_env = Environment(
            loader=FileSystemLoader(templates_path),
            autoescape=select_autoescape(["html", "html.j2"]),
            trim_blocks=True,
            lstrip_blocks=True,
        )

    def _get_config(self) -> dict:
        """Get email config from provider (DB + env) or fallback to env."""
        if self._settings_provider is not None:
            return dict(self._settings_provider.get_email_config())
        return {
            "enabled": settings.email_enabled,
            "smtp_host": settings.smtp_host,
            "smtp_port": settings.smtp_port,
            "smtp_username": settings.smtp_username,
            "smtp_password": settings.smtp_password,
            "smtp_from_email": str(settings.smtp_from_email),
            "smtp_ssl_tls": settings.smtp_ssl_tls,
            "smtp_starttls": settings.smtp_starttls,
        }

    def is_enabled(self) -> bool:
        """Whether emails are actually sent."""
        return bool(self._get_config().get("enabled", False))

    def _get_fastmail(self) -> FastMail | None:
        """Build FastMail from current config. Returns None if email disabled."""
        config = self._get_config()
        if not config.get("enabled", False):
            return None
        username = config.get("smtp_username") or ""
        password = config.get("smtp_password") or ""
        use_credentials = bool(username and password)
        conf = ConnectionConfig(
            MAIL_USERNAME=username,
            MAIL_PASSWORD=SecretStr(password),
            MAIL_FROM_NAME="Scruffy, the Janitor",
            MAIL_FROM=config.get("smtp_from_email", "scruffy@example.com"),
            MAIL_PORT=config.get("smtp_port", 25),
            MAIL_SERVER=config.get("smtp_host", "localhost"),
            MAIL_SSL_TLS=config.get("smtp_ssl_tls", True),
            MAIL_STARTTLS=config.get("smtp_starttls", False),
            USE_CREDENTIALS=use_credentials,
        )
        return FastMail(conf)

    def _app_url(self) -> str:
        return (
            self._settings_provider.get_app_base_url()
            if self._settings_provider
            else settings.app_base_url
        ).rstrip("/")

    async def _send(
        self,
        to_email: str,
        subject: str,
        context: dict,
        *,
        template: str = "base",
        headers: dict[str, str] | None = None,
    ) -> None:
        """Render both versions of the email and send them as one message."""
        fastmail = self._get_fastmail()
        if not fastmail:
            return
        context = {
            **context,
            "subject": subject,
            "quote": SCRUFFY_QUOTES.random(),
            "preferences_url": f"{self._app_url()}/settings",
        }
        await fastmail.send_message(
            MessageSchema(
                subject=subject,
                recipients=[to_email],  # type: ignore[list-item]
                # Mail apps show the last part they support, so the HTML goes last
                body=self.template_env.get_template(f"{template}.txt.j2").render(
                    context
                ),
                alternative_body=self.template_env.get_template(
                    f"{template}.html.j2"
                ).render(context),
                subtype=MessageType.plain,
                multipart_subtype=MultipartSubtypeEnum.alternative,
                headers=headers,
            )
        )

    async def send_deletion_notice(
        self,
        to_email: str,
        media: MediaInfoDTO,
        media_type: MediaType,
        tmdb_id: int | None,
    ) -> None:
        """Send deletion notice email."""
        seerr_url = str(
            self._settings_provider.get_services_config().seerr_url
            if self._settings_provider
            else settings.seerr_url
        ).rstrip("/")
        await self._send(
            to_email,
            f"{_full_title(media)} was deleted",
            {
                "media": media,
                "season_label": _season_label(media.seasons),
                "reminder": False,
                "seerr_url": f"{seerr_url}/{media_type.value}/{tmdb_id}"
                if seerr_url and tmdb_id
                else None,
            },
        )

    async def send_reminder_notice(
        self,
        to_email: str,
        media: MediaInfoDTO,
        days_left: int,
        request_id: int,
        *,
        extended: bool = False,
        extension_days: int = 0,
    ) -> None:
        """Send reminder notice email."""
        # Same local calendar as the web UI's deletion date
        deletion_date = date.today() + timedelta(days=max(days_left, 0))
        await self._send(
            to_email,
            f"{_full_title(media)} will be deleted on {_day(deletion_date)}",
            {
                "media": media,
                "season_label": _season_label(media.seasons),
                "reminder": True,
                "days_left": max(days_left, 0),
                "deletion_date": f"{deletion_date:%A, %B} {deletion_date.day}",
                "available_since": f"{media.available_since:%B} "
                f"{media.available_since.day}, {media.available_since.year}"
                if media.available_since
                else None,
                "extended": extended,
                "extension_days": extension_days,
                "extend_url": f"{self._app_url()}/extend?request_id={request_id}",
            },
        )

    async def send_digest(self, user: UserDTO, digest: DigestDTO) -> None:
        """Send the digest, with a link to unsubscribe."""
        app_url = self._app_url()
        unsubscribe_url = f"{app_url}/unsubscribe?token={digest_token(user.id)}"
        sections = [
            {
                "heading": heading,
                "rows": [
                    {
                        "title": item.title,
                        "season_label": _season_label(item.seasons),
                        "poster": item.poster,
                        "when": f"{when} {_day(item.date)}",
                        "mine": item.requested_by(user.email),
                    }
                    for item in items[:_DIGEST_ROWS]
                ],
                "more": max(len(items) - _DIGEST_ROWS, 0),
            }
            for heading, when, items in (
                (
                    f"Leaving by {_day(digest.until)}",
                    "On or after",
                    digest.leaving,
                ),
                (
                    f"Deleted since {_day(digest.since)}",
                    "Deleted",
                    digest.deleted,
                ),
            )
            if items
        ]
        counts = ", ".join(
            f"{len(items)} {kind}"
            for kind, items in (
                ("leaving", digest.leaving),
                ("deleted", digest.deleted),
            )
            if items
        )
        await self._send(
            user.email,
            f"Scruffy's digest: {counts}",
            {
                "sections": sections,
                "app_url": app_url,
                "unsubscribe_url": unsubscribe_url,
            },
            template="digest",
            # Mail apps only act on these over HTTPS (RFC 8058)
            headers={
                "List-Unsubscribe": f"<{unsubscribe_url}>",
                "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
            }
            if unsubscribe_url.startswith("https://")
            else None,
        )
