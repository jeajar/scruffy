"""Routes for the emails the signed-in user gets."""

import asyncio
import logging

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from scruffy.domain.value_objects.email_kind import EmailKind
from scruffy.frameworks_and_drivers.api.auth import (
    AuthenticatedUser,
    find_seerr_account,
)
from scruffy.frameworks_and_drivers.api.dependencies import ContainerDep
from scruffy.frameworks_and_drivers.api.routes.media import invalidate_media_list_cache
from scruffy.frameworks_and_drivers.di.container import Container
from scruffy.interface_adapters.gateways.seerr_gateway import SeerrAccount

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/email-preferences", tags=["email"])


class EmailPreferences(BaseModel):
    """Which emails someone gets."""

    reminder: bool
    deletion: bool
    digest: bool


class EmailPreferencesUpdate(BaseModel):
    """Emails to turn on or off. The others stay as they are."""

    reminder: bool | None = None
    deletion: bool | None = None
    digest: bool | None = None


async def get_seerr_account(container: Container, plex_user_id: int) -> SeerrAccount:
    """The Seerr account of a signed-in user, who must have one."""
    account = await find_seerr_account(container, plex_user_id)
    if account is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Could not find your Seerr account"
        )
    return account


def _read(container: Container, user_id: int) -> EmailPreferences:
    return EmailPreferences(
        **{
            kind.value: user_id not in container.email_opt_outs.opted_out(kind)
            for kind in EmailKind
        }
    )


@router.get("")
async def get_email_preferences(
    container: ContainerDep, user: AuthenticatedUser
) -> EmailPreferences:
    """Which emails the signed-in user gets."""
    user_id = (await get_seerr_account(container, user.id)).id
    return await asyncio.to_thread(_read, container, user_id)


@router.patch("")
async def update_email_preferences(
    body: EmailPreferencesUpdate, container: ContainerDep, user: AuthenticatedUser
) -> EmailPreferences:
    """Turn emails on or off for the signed-in user."""
    user_id = (await get_seerr_account(container, user.id)).id
    changes = body.model_dump(exclude_none=True)
    for kind, subscribed in changes.items():
        await asyncio.to_thread(
            container.email_opt_outs.set_subscribed,
            user_id,
            EmailKind(kind),
            subscribed,
        )
    # Reminders decide when media may be deleted
    invalidate_media_list_cache()
    logger.info("Email preferences changed", extra={"user_id": user_id, **changes})
    return await asyncio.to_thread(_read, container, user_id)
