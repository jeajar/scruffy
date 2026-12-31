"""Abstract interface for people with access to the library."""

from abc import ABC, abstractmethod

from scruffy.use_cases.dtos.digest_dto import UserDTO


class UserRepositoryInterface(ABC):
    """Abstract interface for people with access to the library."""

    @abstractmethod
    async def list_users(self) -> list[UserDTO]:
        """Everyone who can be emailed. Raises if addresses cannot be read."""
        pass
