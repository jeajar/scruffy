"""Abstract interface for the history of finished deletions."""

from abc import ABC, abstractmethod
from datetime import datetime

from scruffy.use_cases.dtos.digest_dto import LoggedDeletionDTO
from scruffy.use_cases.dtos.pending_deletion_dto import PendingDeletionDTO


class DeletionLogRepositoryInterface(ABC):
    """Abstract interface for the history of finished deletions."""

    @abstractmethod
    def add(self, deletion: PendingDeletionDTO) -> None:
        """Record a finished deletion, replacing any for the request."""
        pass

    @abstractmethod
    def list_between(self, start: datetime, end: datetime) -> list[LoggedDeletionDTO]:
        """Deletions from start up to, not including, end. Newest first."""
        pass
