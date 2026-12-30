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
        notice_required: bool = False,
        notice_sent_at: datetime | None = None,
    ) -> RetentionResult:
        """
        Decide whether to keep, remind about, or delete media.

        extension_days pushes available_since forward. When notice_required,
        media is only deleted once a full reminder window (plus any extension)
        has passed since notice_sent_at, however overdue it already is.
        """
        if not media.is_available() or media.available_since is None:
            return RetentionResult(Verdict.KEEP)

        policy = self._get_policy()
        available_since = media.available_since + timedelta(days=max(extension_days, 0))
        days_left = policy.days_remaining(available_since)

        if not policy.should_remind(available_since):
            return RetentionResult(Verdict.KEEP, days_left)

        if notice_required:
            # Calendar days, so a run a few seconds early does not add a day.
            waited = (
                (datetime.now(UTC).date() - notice_sent_at.date()).days
                if notice_sent_at
                else 0
            )
            days_left = max(days_left, policy.reminder_days + extension_days - waited)

        unnotified = notice_required and notice_sent_at is None
        if days_left <= 0 and not unnotified:
            return RetentionResult(Verdict.DELETE, days_left)
        return RetentionResult(Verdict.REMIND, days_left)

    @property
    def policy(self) -> RetentionPolicy:
        """Get current policy (for backward compatibility)."""
        return self._get_policy()
