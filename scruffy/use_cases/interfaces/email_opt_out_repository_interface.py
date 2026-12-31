"""Abstract interface for the emails people turned off."""

from abc import ABC, abstractmethod

from scruffy.domain.value_objects.email_kind import EmailKind


class EmailOptOutRepositoryInterface(ABC):
    """Abstract interface for the emails people turned off."""

    @abstractmethod
    def opted_out(self, kind: EmailKind) -> set[int]:
        """IDs of the users who turned this email off."""
        pass

    @abstractmethod
    def set_subscribed(self, user_id: int, kind: EmailKind, subscribed: bool) -> None:
        """Turn an email on or off. Repeating it changes nothing."""
        pass
