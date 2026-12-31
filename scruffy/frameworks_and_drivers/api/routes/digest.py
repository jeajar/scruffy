"""Routes for the links in digests and the admin preview."""

import asyncio
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from scruffy.domain.value_objects.email_kind import EmailKind
from scruffy.frameworks_and_drivers.api.auth import (
    AdminUser,
)
from scruffy.frameworks_and_drivers.api.dependencies import ContainerDep
from scruffy.frameworks_and_drivers.api.routes.email_preferences import (
    get_seerr_user,
)
from scruffy.frameworks_and_drivers.utils.signing import verify_digest_token
from scruffy.use_cases.dtos.digest_dto import UserDTO

logger = logging.getLogger(__name__)

router = APIRouter(tags=["digest"])


class Subscription(BaseModel):
    """Whether someone receives the digest."""

    subscribed: bool


def _subscriber_id(token: str) -> int:
    """Seerr user ID an email link was made for."""
    user_id = verify_digest_token(token)
    if user_id is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This link is not valid")
    return user_id


SubscriberId = Annotated[int, Depends(_subscriber_id)]


@router.get("/api/digest/subscription")
async def get_subscription(
    container: ContainerDep, user_id: SubscriberId
) -> Subscription:
    """Whether the user receives the digest."""
    opted_out = await asyncio.to_thread(
        container.email_opt_outs.opted_out, EmailKind.DIGEST
    )
    return Subscription(subscribed=user_id not in opted_out)


@router.put("/api/digest/subscription")
async def set_subscription(
    body: Subscription, container: ContainerDep, user_id: SubscriberId
) -> Subscription:
    """Subscribe or unsubscribe."""
    await asyncio.to_thread(
        container.email_opt_outs.set_subscribed,
        user_id,
        EmailKind.DIGEST,
        body.subscribed,
    )
    logger.info(
        "Digest subscription changed",
        extra={"user_id": user_id, "subscribed": body.subscribed},
    )
    return body


@router.post("/unsubscribe")
async def one_click_unsubscribe(
    container: ContainerDep, user_id: SubscriberId
) -> Subscription:
    """One-click unsubscribe (RFC 8058), called by mail apps.

    GET on the same path is the web page. It must not unsubscribe by itself,
    because mail scanners open every link.
    """
    return await set_subscription(Subscription(subscribed=False), container, user_id)


@router.post("/api/admin/digest/preview", tags=["admin"])
async def preview_digest(container: ContainerDep, user: AdminUser) -> dict:
    """Send the current digest to the calling admin only. Not recorded."""
    seerr_user = await get_seerr_user(container, user.id)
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
