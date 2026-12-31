"""SQLModel for the emails people turned off."""

from sqlmodel import Field, SQLModel


class EmailOptOutModel(SQLModel, table=True):
    """An email someone turned off. No row means it is on."""

    user_id: int = Field(primary_key=True)  # Seerr user ID
    kind: str = Field(primary_key=True)  # EmailKind
