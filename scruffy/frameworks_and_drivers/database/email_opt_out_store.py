"""SQLModel-backed store for the emails people turned off."""

from sqlalchemy import Engine
from sqlmodel import Session, select

from scruffy.domain.value_objects.email_kind import EmailKind
from scruffy.frameworks_and_drivers.database.email_opt_out_model import (
    EmailOptOutModel,
)
from scruffy.use_cases.interfaces.email_opt_out_repository_interface import (
    EmailOptOutRepositoryInterface,
)


class EmailOptOutStore(EmailOptOutRepositoryInterface):
    """Store for the emails people turned off."""

    def __init__(self, engine: Engine):
        self.engine = engine

    def opted_out(self, kind: EmailKind) -> set[int]:
        query = select(EmailOptOutModel.user_id).where(EmailOptOutModel.kind == kind)
        with Session(self.engine) as session:
            return set(session.exec(query))

    def set_subscribed(self, user_id: int, kind: EmailKind, subscribed: bool) -> None:
        with Session(self.engine) as session:
            row = session.get(EmailOptOutModel, (user_id, kind.value))
            if subscribed and row is not None:
                session.delete(row)
            elif not subscribed and row is None:
                session.add(EmailOptOutModel(user_id=user_id, kind=kind.value))
            session.commit()
