"""SQLModels for the digest."""

from datetime import datetime

from sqlmodel import Field, SQLModel


class DeletionLogModel(SQLModel, table=True):
    """A finished deletion."""

    request_id: int = Field(primary_key=True)
    deleted_at: datetime = Field(index=True)  # UTC
    payload: str  # JSON of PendingDeletionDTO


class DigestOptOutModel(SQLModel, table=True):
    """Someone who unsubscribed from the digest."""

    user_id: int = Field(primary_key=True)  # Seerr user ID
