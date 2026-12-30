"""SQLModel-backed store for reminder persistence."""

import logging
from datetime import datetime
from typing import cast

from sqlalchemy import ColumnElement, Engine
from sqlmodel import Session, SQLModel, select

from scruffy.frameworks_and_drivers.database.database import get_engine
from scruffy.frameworks_and_drivers.database.reminder_model import ReminderModel
from scruffy.use_cases.interfaces.reminder_repository_interface import (
    ReminderRepositoryInterface,
)

logger = logging.getLogger(__name__)


class ReminderStore(ReminderRepositoryInterface):
    """Store for reminder persistence using SQLModel."""

    def __init__(self, engine: Engine | None = None):
        """Initialize reminder store with database engine."""
        self.engine = engine or get_engine()
        SQLModel.metadata.create_all(self.engine)
        logger.debug("Initialized ReminderStore")

    def has_reminder(self, request_id: int) -> bool:
        """Check if a reminder has been sent for a request."""
        with Session(self.engine) as session:
            statement = select(ReminderModel).where(
                ReminderModel.request_id == request_id
            )
            result = session.exec(statement).first()
            has_reminder = result is not None
            logger.debug(
                "Checked reminder status",
                extra={"request_id": request_id, "has_reminder": has_reminder},
            )
            return has_reminder

    def add_reminder(self, request_id: int, user_id: int) -> None:
        """Add a reminder record."""
        logger.info(
            "Adding reminder record",
            extra={"request_id": request_id, "user_id": user_id},
        )
        with Session(self.engine) as session:
            reminder = ReminderModel(request_id=request_id, user_id=user_id)
            session.merge(reminder)
            session.commit()
        logger.debug(
            "Reminder record added successfully",
            extra={"request_id": request_id, "user_id": user_id},
        )

    def get_reminder_dates(self, request_ids: list[int]) -> dict[int, datetime]:
        """Return the date sent (UTC) for each request_id that has a reminder."""
        if not request_ids:
            return {}
        with Session(self.engine) as session:
            # SQLModel types request_id as int; at runtime it's a column with .in_()
            request_id_col = cast(ColumnElement[int], ReminderModel.request_id)
            statement = select(ReminderModel).where(request_id_col.in_(request_ids))
            return {row.request_id: row.date_sent for row in session.exec(statement)}
