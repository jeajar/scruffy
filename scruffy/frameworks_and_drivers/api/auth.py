"""Authentication module with Plex OAuth support."""

import base64
import json
import logging
import time
from dataclasses import asdict, dataclass
from enum import Enum, auto
from typing import Annotated
from urllib.parse import quote

import httpx
from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyCookie, APIKeyHeader

from scruffy.frameworks_and_drivers.api.dependencies import ContainerDep
from scruffy.frameworks_and_drivers.database.settings_store import read_settings
from scruffy.frameworks_and_drivers.di.container import Container
from scruffy.frameworks_and_drivers.utils.signing import (
    sign_data,
    verify_signature,
)
from scruffy.interface_adapters.gateways.seerr_gateway import (
    SeerrAccount,
    SeerrGateway,
)
from scruffy.interface_adapters.interfaces.http_client_interface import (
    HttpRequestError,
)

logger = logging.getLogger(__name__)

# Plex API configuration
PLEX_API_URL = "https://plex.tv/api/v2"
PLEX_APP_NAME = "Scruffy"
PLEX_CLIENT_ID = "scruffy-media-manager"

# Session configuration
SESSION_COOKIE_NAME = "scruffy_session"
SESSION_MAX_AGE = 7 * 24 * 60 * 60  # 7 days

# OpenAPI security schemes (used by Swagger UI for lock icons and Authorize)
session_cookie_scheme = APIKeyCookie(
    name=SESSION_COOKIE_NAME,
    auto_error=False,
    scheme_name="SessionCookie",
    description="Signed session token from Plex login. Set via cookie after /auth/check-pin or /auth/callback.",
)
api_key_scheme = APIKeyHeader(
    name="X-Api-Key",
    auto_error=False,
    scheme_name="ApiKeyAuth",
    description="Seerr API key for task endpoints (cron/automation). Same value as SEERR_API_KEY.",
)


def _get_plex_headers(client_id: str | None = None) -> dict:
    """Get standard Plex API headers."""
    return {
        "Accept": "application/json",
        "X-Plex-Product": PLEX_APP_NAME,
        "X-Plex-Client-Identifier": client_id or PLEX_CLIENT_ID,
        "X-Plex-Version": "1.0.0",
        "X-Plex-Platform": "Web",
        "X-Plex-Device": "Browser",
    }


@dataclass
class PlexUser:
    """Authenticated Plex user."""

    id: int
    uuid: str
    username: str
    email: str
    thumb: str | None = None

    @classmethod
    def from_plex_response(cls, data: dict) -> "PlexUser":
        """Create user from Plex API response."""
        return cls(
            id=data.get("id", 0),
            uuid=data.get("uuid", ""),
            username=data.get("username", data.get("title", "")),
            email=data.get("email", ""),
            thumb=data.get("thumb"),
        )

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "PlexUser":
        """Create from dictionary."""
        return cls(**data)


def create_session_token(user: PlexUser) -> str:
    """Create a signed session token."""
    session_data = {
        "user": user.to_dict(),
        "exp": int(time.time()) + SESSION_MAX_AGE,
    }
    data_json = json.dumps(session_data, separators=(",", ":"))
    encoded = base64.urlsafe_b64encode(data_json.encode()).decode()
    signature = sign_data(data_json)
    return f"{encoded}.{signature}"


def verify_session_token(token: str) -> PlexUser | None:
    """Verify and decode a session token."""
    try:
        parts = token.split(".")
        if len(parts) != 2:
            return None

        encoded, signature = parts
        data_json = base64.urlsafe_b64decode(encoded.encode()).decode()

        if not verify_signature(data_json, signature):
            logger.warning("Invalid session signature")
            return None

        session_data = json.loads(data_json)

        if session_data.get("exp", 0) < time.time():
            logger.debug("Session expired")
            return None

        return PlexUser.from_dict(session_data["user"])

    except Exception as e:
        logger.warning("Failed to verify session", extra={"error": str(e)})
        return None


def sign_pin(pin_id: int) -> str:
    """Proof, kept in a cookie, that this browser started the sign-in for a PIN."""
    return sign_data(f"pin:{pin_id}")


def verify_pin(pin_id: int, proof: str | None) -> bool:
    """Whether the proof was issued for this PIN."""
    return proof is not None and verify_signature(f"pin:{pin_id}", proof)


async def create_plex_pin() -> dict:
    """
    Create a Plex PIN for authentication.

    Returns dict with 'id', 'code', and 'auth_url'.
    """
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{PLEX_API_URL}/pins",
            headers=_get_plex_headers(),
            data={"strong": "true"},
            timeout=10.0,
        )
        response.raise_for_status()
        data = response.json()

        pin_id = data["id"]
        pin_code = data["code"]

        # Build the auth URL with forwardUrl so Plex redirects back after sign-in (standard OAuth flow)
        base_url = read_settings().app_base_url.rstrip("/")
        callback_url = f"{base_url}/auth/callback?pin_id={pin_id}"
        forward_url_encoded = quote(callback_url, safe="")
        auth_url = (
            f"https://app.plex.tv/auth#!?"
            f"clientID={PLEX_CLIENT_ID}&"
            f"code={pin_code}&"
            f"context%5Bdevice%5D%5Bproduct%5D={PLEX_APP_NAME}&"
            f"forwardUrl={forward_url_encoded}"
        )

        return {
            "id": pin_id,
            "code": pin_code,
            "auth_url": auth_url,
        }


async def check_plex_pin(pin_id: int) -> PlexUser | None:
    """
    Check if a Plex PIN has been claimed.

    Returns PlexUser if authenticated, None if still pending.
    """
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{PLEX_API_URL}/pins/{pin_id}",
            headers=_get_plex_headers(),
            timeout=10.0,
        )
        response.raise_for_status()
        data = response.json()

        auth_token = data.get("authToken")
        if not auth_token:
            return None

        # Get user info with the token
        user_response = await client.get(
            f"{PLEX_API_URL}/user",
            headers={
                **_get_plex_headers(),
                "X-Plex-Token": auth_token,
            },
            timeout=10.0,
        )
        user_response.raise_for_status()
        user_data = user_response.json()

        return PlexUser.from_plex_response(user_data)


class SignInProblem(Enum):
    """Why a PIN did not sign anyone in."""

    OTHER_BROWSER = auto()  # or the sign-in expired
    NOT_CLAIMED = auto()
    NOT_IMPORTED = auto()
    PLEX_FAILED = auto()
    SEERR_FAILED = auto()


async def sign_in(
    pin_id: int, proof: str | None, seerr: SeerrGateway
) -> PlexUser | SignInProblem:
    """Turn a claimed PIN into the user to start a session for.

    The only way to a session. PIN ids are guessable, so the proof comes first:
    without it, anyone could claim someone else's sign-in.
    """
    if not verify_pin(pin_id, proof):
        logger.warning("Sign-in for a PIN this browser did not start")
        return SignInProblem.OTHER_BROWSER

    try:
        user = await check_plex_pin(pin_id)
    except Exception as e:
        logger.error("Failed to check Plex PIN", extra={"error": str(e)})
        return SignInProblem.PLEX_FAILED
    if user is None:
        return SignInProblem.NOT_CLAIMED

    who = {"user_id": user.id, "username": user.username}
    try:
        account = await seerr.find_account(user.id)
    except Exception as e:
        logger.error("Failed to check Seerr for user", extra={**who, "error": str(e)})
        return SignInProblem.SEERR_FAILED
    if account is None:
        logger.warning("Plex user not imported in Seerr - denying login", extra=who)
        return SignInProblem.NOT_IMPORTED

    logger.info("User authenticated via Plex", extra=who)
    return user


async def get_current_user(
    session_token: str | None = Depends(session_cookie_scheme),
) -> PlexUser:
    """
    Get the current authenticated user from session cookie.

    Uses OpenAPI security scheme so Swagger UI shows a lock and allows
    entering the session cookie value for testing.

    Raises HTTPException if not authenticated.
    """
    if not session_token:
        logger.debug("No session cookie")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )

    user = verify_session_token(session_token)
    if not user:
        logger.debug("Invalid or expired session")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired",
        )

    return user


# Keep the old function name for compatibility
async def verify_seerr_session(
    session_token: str | None = Depends(session_cookie_scheme),
) -> PlexUser:
    """Verify user session (alias for get_current_user)."""
    return await get_current_user(session_token)


def _validate_api_key(api_key: str | None, expected: str | None) -> None:
    """
    Validate API key and raise HTTPException on failure.

    Extracted for testability; used by verify_api_key dependency.
    """
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key required",
        )
    if not expected:
        logger.warning("API key authentication not configured (SEERR_API_KEY)")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="API key authentication not configured",
        )
    if api_key != expected:
        logger.warning("Invalid API key provided")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
        )


async def verify_api_key(
    api_key: str | None = Depends(api_key_scheme),
) -> bool:
    """
    Verify API key for internal/automated requests.

    Checks X-Api-Key header (via OpenAPI scheme) against Seerr API key.
    Resolution: DB first, else env (SEERR_API_KEY). Used by task endpoints.
    """
    _validate_api_key(api_key, read_settings().seerr_api_key)
    logger.debug("Request authenticated via API key")
    return True


async def find_seerr_account(
    container: Container, plex_user_id: int
) -> SeerrAccount | None:
    """The Seerr account of a signed-in user. HTTP 503 if Seerr cannot answer."""
    try:
        return await container.seerr_gateway.find_account(plex_user_id)
    except HttpRequestError as e:
        logger.warning(
            "Seerr unreachable when resolving user by Plex ID",
            extra={"plex_user_id": plex_user_id, "error": str(e)},
        )
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Could not reach Seerr"
        ) from e


async def require_admin(
    container: ContainerDep,
    user: PlexUser = Depends(get_current_user),
) -> PlexUser:
    """Require the current user to be an admin in Seerr. HTTP 403 otherwise."""
    account = await find_seerr_account(container, user.id)
    if account is None or not account.is_admin:
        logger.warning(
            "Non-admin user attempted admin action",
            extra={"user_id": user.id, "username": user.username},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )
    return user


# Type aliases for dependency injection (OpenAPI security appears on routes using these)
AuthenticatedUser = Annotated[PlexUser, Depends(get_current_user)]
AdminUser = Annotated[PlexUser, Depends(require_admin)]
ApiKeyAuth = Annotated[bool, Depends(verify_api_key)]
