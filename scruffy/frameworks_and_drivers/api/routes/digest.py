"""Routes for digest subscriptions and the admin preview."""

import asyncio
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from scruffy.frameworks_and_drivers.api.auth import (
    AdminUser,
    get_current_user,
    session_cookie_scheme,
)
from scruffy.frameworks_and_drivers.api.dependencies import ContainerDep
from scruffy.frameworks_and_drivers.di.container import Container
from scruffy.frameworks_and_drivers.utils.signing import verify_digest_token
from scruffy.use_cases.dtos.digest_dto import UserDTO

logger = logging.getLogger(__name__)

router = APIRouter(tags=["digest"])


class Subscription(BaseModel):
    """Whether someone receives the digest."""

    subscribed: bool


def _token_user_id(token: str) -> int:
    user_id = verify_digest_token(token)
    if user_id is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This link is not valid")
    return user_id


async def _seerr_user(container: Container, plex_user_id: int) -> dict:
    user = await container.seerr_gateway.get_user_by_plex_id(plex_user_id)
    if user is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Could not find your Seerr account"
        )
    return user


async def _subscriber_id(
    container: ContainerDep,
    token: str | None = None,
    session_token: str | None = Depends(session_cookie_scheme),
) -> int:
    """Seerr user ID, from the token in an email link or else the session."""
    if token is not None:
        return _token_user_id(token)
    user = await get_current_user(session_token)
    return (await _seerr_user(container, user.id))["id"]


SubscriberId = Annotated[int, Depends(_subscriber_id)]


@router.get("/api/digest/subscription")
async def get_subscription(
    container: ContainerDep, user_id: SubscriberId
) -> Subscription:
    """Whether the user receives the digest. Needs an email token or a session."""
    opted_out = await asyncio.to_thread(container.digest_opt_outs.opted_out)
    return Subscription(subscribed=user_id not in opted_out)


@router.put("/api/digest/subscription")
async def set_subscription(
    body: Subscription, container: ContainerDep, user_id: SubscriberId
) -> Subscription:
    """Subscribe or unsubscribe. Needs an email token or a session."""
    await asyncio.to_thread(
        container.digest_opt_outs.set_subscribed, user_id, body.subscribed
    )
    logger.info(
        "Digest subscription changed",
        extra={"user_id": user_id, "subscribed": body.subscribed},
    )
    return body


@router.post("/unsubscribe")
async def one_click_unsubscribe(token: str, container: ContainerDep) -> Subscription:
    """One-click unsubscribe (RFC 8058), called by mail apps.

    GET on the same path is the web page. It must not unsubscribe by itself,
    because mail scanners open every link.
    """
    return await set_subscription(
        Subscription(subscribed=False), container, _token_user_id(token)
    )


@router.post("/api/admin/digest/preview", tags=["admin"])
async def preview_digest(container: ContainerDep, user: AdminUser) -> dict:
    """Send the current digest to the calling admin only. Not recorded."""
    seerr_user = await _seerr_user(container, user.id)
    email = seerr_user.get("email") or user.email
    try:
        sent = await container.send_digest_use_case.preview(
            UserDTO(id=seerr_user["id"], email=email)
        )
    except Exception as e:
        logger.warning("Digest preview failed", extra={"error": str(e)})
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, f"Preview not sent: {e}"
        ) from e
    return {"sent": sent, "email": email}
