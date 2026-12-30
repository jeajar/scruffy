"""Abstract interface for unfinished deletions."""

from abc import ABC, abstractmethod

from scruffy.use_cases.dtos.pending_deletion_dto import PendingDeletionDTO


class PendingDeletionRepositoryInterface(ABC):
    """Abstract interface for unfinished deletions."""

    @abstractmethod
    def add(self, pending: PendingDeletionDTO) -> None:
        """Record a deletion about to start, replacing any for the request."""
        pass

    @abstractmethod
    def remove(self, request_id: int) -> None:
        """Forget a deletion. Unknown IDs are ignored."""
        pass

    @abstractmethod
    def list_all(self) -> list[PendingDeletionDTO]:
        """All unfinished deletions."""
        pass
