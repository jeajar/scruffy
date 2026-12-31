from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import Enum

from scruffy.domain.entities.media import Media
from scruffy.domain.value_objects.retention_policy import RetentionPolicy


class Verdict(Enum):
    """What should happen to a piece of media. Exactly one applies."""

    KEEP = "keep"
    REMIND = "remind"
    DELETE = "delete"


@dataclass(frozen=True)
class RetentionResult:
    """Result of retention policy evaluation."""

    verdict: Verdict
    days_left: int = 0
    notified: bool = False  # a reminder was sent for the current period

    @property
    def remind(self) -> bool:
        return self.verdict is Verdict.REMIND

    @property
    def delete(self) -> bool:
        return self.verdict is Verdict.DELETE


PolicyProvider = Callable[[], RetentionPolicy]


class RetentionCalculator:
    """Pure domain service for calculating retention decisions."""

    def __init__(
        self,
        policy_or_provider: RetentionPolicy | PolicyProvider,
    ):
        """
        Initialize with retention policy or policy provider.

        If policy_provider is a callable, it is invoked on each evaluate() to
        get the current policy (supports runtime config changes).
        """
        if callable(policy_or_provider) and not isinstance(
            policy_or_provider, RetentionPolicy
        ):
            self._policy_provider: PolicyProvider | None = policy_or_provider
            self._policy: RetentionPolicy | None = None
        else:
            self._policy_provider = None
            self._policy = policy_or_provider

    def _get_policy(self) -> RetentionPolicy:
        """Get current policy (from provider or fixed)."""
        if self._policy_provider is not None:
            return self._policy_provider()
        assert self._policy is not None
        return self._policy

    def evaluate(
        self,
        media: Media,
        extension_days: int = 0,
        *,
        extended_at: datetime | None = None,
        notice_required: bool = False,
        notice_waived: bool = False,
        notice_sent_at: datetime | None = None,
    ) -> RetentionResult:
        """
        Decide whether to keep, remind about, or delete media.

        extension_days pushes available_since forward. When notice_required,
        media is only deleted once a full reminder window has passed since
        notice_sent_at, however overdue it already is. An extension granted
        after the notice calls for a second one near the new date.

        When notice_waived instead, no reminder will be sent and media is
        deleted without one, but not before a date already promised by an
        earlier notice or an extension.
        """
        if not media.is_available() or media.available_since is None:
            return RetentionResult(Verdict.KEEP)

        policy = self._get_policy()
        expires = media.available_since + timedelta(days=policy.retention_days)
        window_opens = expires - timedelta(days=policy.reminder_days)
        # A reminder from before this window belongs to an earlier period,
        # e.g. the file was re-downloaded since.
        if notice_sent_at and notice_sent_at.date() < window_opens.date():
            notice_sent_at = None
        notified = notice_sent_at is not None

        extension_days = max(extension_days, 0)
        available_since = media.available_since + timedelta(days=extension_days)
        days_left = policy.days_remaining(available_since)

        if not policy.should_remind(available_since):
            return RetentionResult(Verdict.KEEP, days_left, notified)

        if notice_required or notice_waived:
            today = datetime.now(UTC).date()
            # Calendar days, so a run a few seconds early does not add a day.
            notice_ends = notice_sent_at.date() if notice_sent_at else today
            if notified or not notice_waived:
                notice_ends += timedelta(days=policy.reminder_days)
            # The shifted date above already counts an extension. It also has
            # to lengthen the notice window if it was granted after the
            # reminder, or once the media was already overdue.
            extended_since_notice = bool(
                extension_days
                and extended_at
                and notice_sent_at
                and extended_at.replace(tzinfo=None)
                > notice_sent_at.replace(tzinfo=None)
            )
            if extended_since_notice:
                notice_ends += timedelta(days=extension_days)
            elif extended_at and extended_at.date() > expires.date():
                notice_ends = max(
                    notice_ends,
                    extended_at.date()
                    + timedelta(days=policy.reminder_days + extension_days),
                )
            days_left = max(days_left, (notice_ends - today).days)

            # The extension made that reminder's date wrong, so a new one is
            # due, with its own full window.
            if (
                notice_required
                and extended_since_notice
                and days_left <= policy.reminder_days
            ):
                notified = False
                days_left = policy.reminder_days

        if days_left <= 0 and not (notice_required and not notified):
            return RetentionResult(Verdict.DELETE, days_left, notified)
        return RetentionResult(Verdict.REMIND, days_left, notified)

    @property
    def policy(self) -> RetentionPolicy:
        """Get current policy (for backward compatibility)."""
        return self._get_policy()
