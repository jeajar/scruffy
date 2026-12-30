from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class ReminderModel(SQLModel, table=True):
    """
    SQLModel table definition for reminders.
    Takes the Request ID and store the reminder status
    whether it was sent to the user or not.
    """

    # Not "remindermodel": earlier versions recorded reminders there even when
    # email was disabled, so those rows cannot be trusted to permit deletion.
    __tablename__ = "sentreminder"  # type: ignore[assignment]  # ty: ignore[invalid-assignment]

    request_id: int = Field(primary_key=True)
    user_id: int
    date_sent: datetime = Field(default_factory=lambda: datetime.now(UTC))
