"""Abstract interface for people who unsubscribed from the digest."""

from abc import ABC, abstractmethod


class DigestOptOutRepositoryInterface(ABC):
    """Abstract interface for people who unsubscribed from the digest."""

    @abstractmethod
    def opted_out(self) -> set[int]:
        """IDs of the users who unsubscribed."""
        pass

    @abstractmethod
    def set_subscribed(self, user_id: int, subscribed: bool) -> None:
        """Subscribe or unsubscribe a user. Repeating it changes nothing."""
        pass
