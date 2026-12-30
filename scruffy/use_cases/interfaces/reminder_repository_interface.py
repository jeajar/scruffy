from abc import ABC, abstractmethod
from datetime import datetime


class ReminderRepositoryInterface(ABC):
    """Abstract interface for reminder persistence."""

    @abstractmethod
    def has_reminder(self, request_id: int) -> bool:
        """Check if a reminder has been sent for a request."""
        pass

    @abstractmethod
    def add_reminder(self, request_id: int, user_id: int) -> None:
        """Add a reminder record."""
        pass

    @abstractmethod
    def get_reminder_dates(self, request_ids: list[int]) -> dict[int, datetime]:
        """Return the date sent (UTC) for each request_id that has a reminder."""
        pass
