"""SQLModel for unfinished deletions."""

from sqlmodel import Field, SQLModel


class PendingDeletionModel(SQLModel, table=True):
    """A deletion that started and has not finished."""

    request_id: int = Field(primary_key=True)
    payload: str  # JSON of PendingDeletionDTO
