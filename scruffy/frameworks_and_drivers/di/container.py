"""Dependency injection container for Scruffy application."""

import logging
from collections.abc import Callable
from functools import partial

from scruffy.frameworks_and_drivers.database.database import get_engine
from scruffy.frameworks_and_drivers.database.digest_stores import (
    DeletionLogStore,
)
from scruffy.frameworks_and_drivers.database.email_opt_out_store import EmailOptOutStore
from scruffy.frameworks_and_drivers.database.extension_store import ExtensionStore
from scruffy.frameworks_and_drivers.database.job_run_store import JobRunStore
from scruffy.frameworks_and_drivers.database.pending_deletion_store import (
    PendingDeletionStore,
)
from scruffy.frameworks_and_drivers.database.reminder_store import ReminderStore
from scruffy.frameworks_and_drivers.database.settings_store import (
    SettingsProvider,
    get_retention_policy,
    read_settings,
)
from scruffy.frameworks_and_drivers.email.fastmail_client import FastMailClient
from scruffy.frameworks_and_drivers.http.http_client import HttpClient
from scruffy.frameworks_and_drivers.scheduling.schedules import Schedules
from scruffy.interface_adapters.gateways.media_repository_composite import (
    MediaRepositoryComposite,
)
from scruffy.interface_adapters.gateways.radarr_gateway import RadarrGateway
from scruffy.interface_adapters.gateways.seerr_gateway import SeerrGateway
from scruffy.interface_adapters.gateways.sonarr_gateway import SonarrGateway
from scruffy.interface_adapters.notifications.email_notification_service import (
    EmailNotificationService,
)
from scruffy.use_cases.check_media_requests_use_case import CheckMediaRequestsUseCase
from scruffy.use_cases.delete_media_use_case import DeleteMediaUseCase
from scruffy.use_cases.interfaces.notification_service_interface import (
    NotificationServiceInterface,
)
from scruffy.use_cases.process_media_use_case import ProcessMediaUseCase
from scruffy.use_cases.request_extension_use_case import RequestExtensionUseCase
from scruffy.use_cases.run_job_use_case import RunJobUseCase
from scruffy.use_cases.send_digest_use_case import SendDigestUseCase
from scruffy.use_cases.send_reminder_use_case import SendReminderUseCase

logger = logging.getLogger(__name__)


class Container:
    """Dependency injection container."""

    def __init__(self, on_media_changed: Callable[[], None] | None = None):
        """Initialize container and wire up dependencies."""
        logger.info("Initializing dependency injection container")

        # Framework dependencies
        logger.debug("Creating framework dependencies")
        self._http_client = HttpClient()
        self._settings_provider = SettingsProvider()
        self._email_client = FastMailClient(self._settings_provider)
        self._database_engine = get_engine()

        # Gateways (interface adapters) - use SettingsProvider for DB-backed config
        logger.debug("Creating gateways")
        self._seerr_gateway = SeerrGateway(self._settings_provider, self._http_client)
        self._radarr_gateway = RadarrGateway(self._settings_provider, self._http_client)
        self._sonarr_gateway = SonarrGateway(self._settings_provider, self._http_client)
        self._media_repository = MediaRepositoryComposite(
            self._radarr_gateway, self._sonarr_gateway
        )
        self._reminder_store = ReminderStore(self._database_engine)
        self._extension_store = ExtensionStore(
            self._database_engine,
            extension_days_provider=lambda: read_settings().extension_days,
        )
        self._deletion_log = DeletionLogStore(self._database_engine)
        self._email_opt_outs = EmailOptOutStore(self._database_engine)
        self._job_run_store = JobRunStore(self._database_engine)
        self._notification_service = EmailNotificationService(self._email_client)

        # Use cases
        logger.debug("Creating use cases")
        self._check_use_case = CheckMediaRequestsUseCase(
            self._seerr_gateway,
            self._media_repository,
            self._extension_store,
            self._reminder_store,
            self._notification_service,
            self._email_opt_outs,
            get_retention_policy,
        )
        self._send_reminder_use_case = SendReminderUseCase(
            self._reminder_store, self._notification_service, self._email_opt_outs
        )
        self._delete_media_use_case = DeleteMediaUseCase(
            self._media_repository,
            self._seerr_gateway,
            self._notification_service,
            PendingDeletionStore(self._database_engine),
            self._deletion_log,
            self._email_opt_outs,
        )
        self._request_extension_use_case = RequestExtensionUseCase(
            self._extension_store,
            self._seerr_gateway,
        )

        self._process_use_case = ProcessMediaUseCase(
            self._check_use_case,
            self._send_reminder_use_case,
            self._delete_media_use_case,
        )

        self._schedules = Schedules(
            self._database_engine,
            # Looked up late: the digest job needs the schedules in turn
            lambda job_type: self._run_job_use_case.execute(job_type),
        )

        self._send_digest_use_case = SendDigestUseCase(
            self._check_use_case,
            self._seerr_gateway,
            self._email_opt_outs,
            self._deletion_log,
            self._job_run_store,
            self._notification_service,
            partial(self._schedules.next_times, "digest"),
        )

        self._run_job_use_case = RunJobUseCase(
            self._check_use_case,
            self._process_use_case,
            self._send_digest_use_case,
            self._job_run_store,
            on_media_changed,
        )

        logger.info(
            "Container initialized successfully",
            extra={
                "retention_days": get_retention_policy().retention_days,
                "reminder_days": get_retention_policy().reminder_days,
                "email_enabled": self._settings_provider.get_email_config()["enabled"],
            },
        )

    async def aclose(self) -> None:
        """Close shared resources (e.g. HTTP client). Call on application shutdown."""
        await self._http_client.aclose()
        logger.debug("Container closed")

    @property
    def check_media_requests_use_case(self) -> CheckMediaRequestsUseCase:
        """Get check media requests use case."""
        return self._check_use_case

    @property
    def process_media_use_case(self) -> ProcessMediaUseCase:
        """Get process media use case."""
        return self._process_use_case

    @property
    def run_job_use_case(self) -> RunJobUseCase:
        """Get run job use case."""
        return self._run_job_use_case

    @property
    def send_digest_use_case(self) -> SendDigestUseCase:
        """Get send digest use case."""
        return self._send_digest_use_case

    @property
    def email_opt_outs(self) -> EmailOptOutStore:
        """Get the store of people and the emails they turned off."""
        return self._email_opt_outs

    @property
    def seerr_gateway(self) -> SeerrGateway:
        """Get Seerr gateway."""
        return self._seerr_gateway

    @property
    def radarr_gateway(self) -> RadarrGateway:
        """Get Radarr gateway."""
        return self._radarr_gateway

    @property
    def sonarr_gateway(self) -> SonarrGateway:
        """Get Sonarr gateway."""
        return self._sonarr_gateway

    @property
    def schedules(self) -> Schedules:
        """Get the schedules."""
        return self._schedules

    @property
    def request_extension_use_case(self) -> RequestExtensionUseCase:
        """Get request extension use case."""
        return self._request_extension_use_case

    @property
    def notification_service(self) -> NotificationServiceInterface:
        """Get notification service (for admin/test use e.g. sending test reminder)."""
        return self._notification_service
