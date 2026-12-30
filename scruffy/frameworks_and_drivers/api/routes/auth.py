"""Authentication routes for Plex OAuth."""

import logging

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from scruffy.frameworks_and_drivers.api.auth import (
    SESSION_COOKIE_NAME,
    SESSION_MAX_AGE,
    check_plex_pin,
    create_plex_pin,
    create_session_token,
    sign_pin,
    verify_pin,
    verify_session_token,
)
from scruffy.frameworks_and_drivers.api.dependencies import ContainerDep

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])


PIN_MAX_AGE = 30 * 60


def _cookie_secure(request: Request) -> bool:
    """Use Secure cookie only over HTTPS so dev (HTTP) works."""
    return request.url.scheme == "https"


def _pin_cookie(pin_id: int) -> str:
    # One per PIN, so sign-ins in several tabs don't replace each other
    return f"scruffy_pin_{pin_id}"


def _remember_pin(request: Request, response: Response, pin_id: int) -> None:
    """Let this browser, and no other, turn the PIN into a session."""
    response.set_cookie(
        key=_pin_cookie(pin_id),
        value=sign_pin(pin_id),
        max_age=PIN_MAX_AGE,
        path="/auth",
        httponly=True,
        samesite="lax",
        secure=_cookie_secure(request),
    )


def _started_here(request: Request, pin_id: int) -> bool:
    """PIN ids are guessable: without this, anyone could claim someone's sign-in."""
    return verify_pin(pin_id, request.cookies.get(_pin_cookie(pin_id)))


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    """
    Show the Plex login page.

    Creates a Plex PIN and shows a page with the auth link.
    """
    try:
        pin_data = await create_plex_pin()
    except Exception as e:
        logger.error("Failed to create Plex PIN", extra={"error": str(e)})
        raise HTTPException(status_code=502, detail="Failed to connect to Plex")

    templates = request.app.state.templates
    response = templates.TemplateResponse(
        request,
        "plex_login.html",
        {
            "pin_id": pin_data["id"],
            "pin_code": pin_data["code"],
            "auth_url": pin_data["auth_url"],
        },
    )
    _remember_pin(request, response, pin_data["id"])
    return response


@router.post("/pin")
async def create_pin(request: Request, response: Response):
    """
    Create a new Plex PIN for authentication (JSON API).

    Returns JSON with pin_id, code, and auth_url for the React frontend.
    """
    logger.info("POST /auth/pin received")
    try:
        pin_data = await create_plex_pin()
    except Exception as e:
        logger.error("Failed to create Plex PIN", extra={"error": str(e)})
        raise HTTPException(status_code=502, detail="Failed to connect to Plex")

    _remember_pin(request, response, pin_data["id"])
    return {
        "pin_id": pin_data["id"],
        "code": pin_data["code"],
        "auth_url": pin_data["auth_url"],
    }


@router.get("/callback")
async def auth_callback(request: Request, pin_id: int, container: ContainerDep):
    """
    Handle the auth callback after Plex authentication.

    Checks if the PIN has been claimed, then verifies the user is imported
    in Seerr (has access to our Plex server) before creating a session.
    """
    if not _started_here(request, pin_id):
        logger.warning("Callback for a PIN this browser did not start")
        return RedirectResponse(url="/login?error=not_claimed", status_code=302)

    try:
        user = await check_plex_pin(pin_id)
    except Exception as e:
        logger.error("Failed to check Plex PIN", extra={"error": str(e)})
        raise HTTPException(status_code=502, detail="Failed to verify with Plex")

    if not user:
        # PIN not yet claimed - redirect to SPA login with error
        logger.debug("PIN not yet claimed", extra={"pin_id": pin_id})
        return RedirectResponse(url="/login?error=not_claimed", status_code=302)

    # Ensure user is imported in Seerr (has access to our Plex server)
    try:
        imported = await container.seerr_gateway.user_imported_by_plex_id(user.id)
    except Exception as e:
        logger.error(
            "Failed to check Seerr for user",
            extra={"error": str(e), "user_id": user.id},
        )
        raise HTTPException(
            status_code=502,
            detail="Failed to verify server access",
        )
    if not imported:
        logger.warning(
            "Plex user not imported in Seerr - denying login",
            extra={"user_id": user.id, "username": user.username},
        )
        return RedirectResponse(
            url="/login?error=not_imported",
            status_code=302,
        )

    # Create session and redirect to SPA completion page (closes popup or redirects to app)
    session_token = create_session_token(user)

    response = RedirectResponse(url="/login/complete", status_code=302)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_token,
        max_age=SESSION_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=_cookie_secure(request),
    )

    logger.info(
        "User authenticated via Plex",
        extra={"user_id": user.id, "username": user.username},
    )

    return response


@router.post("/check-pin")
async def check_pin(request: Request, pin_id: int, container: ContainerDep):
    """
    API endpoint to check if a PIN has been claimed.

    Used by the login page to poll for authentication status.
    Only authorizes if the Plex user is imported in Seerr (server access).
    """
    if not _started_here(request, pin_id):
        logger.warning("Check of a PIN this browser did not start")
        return {
            "authenticated": False,
            "error": "This sign-in expired or was started in another browser. Please try again.",
        }

    try:
        user = await check_plex_pin(pin_id)
    except Exception as e:
        logger.error("Failed to check Plex PIN", extra={"error": str(e)})
        return {"authenticated": False, "error": "Failed to verify with Plex"}

    if not user:
        return {"authenticated": False}

    # Ensure user is imported in Seerr (has access to our Plex server)
    try:
        imported = await container.seerr_gateway.user_imported_by_plex_id(user.id)
    except Exception as e:
        logger.error(
            "Failed to check Seerr for user",
            extra={"error": str(e), "user_id": user.id},
        )
        return {"authenticated": False, "error": "Failed to verify server access"}
    if not imported:
        logger.warning(
            "Plex user not imported in Seerr - denying login",
            extra={"user_id": user.id, "username": user.username},
        )
        return {"authenticated": False, "error": "not_imported"}

    # Create session token and set cookie so session is established by server (works across origins)
    session_token = create_session_token(user)

    content = {
        "authenticated": True,
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "thumb": user.thumb,
        },
    }
    response = JSONResponse(content=content)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_token,
        max_age=SESSION_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=_cookie_secure(request),
    )
    return response


@router.get("/close")
async def auth_close():
    """
    Legacy redirect: send to SPA login-complete page so the React app handles close/redirect.
    """
    return RedirectResponse(url="/login/complete", status_code=302)


@router.get("/logout")
async def logout():
    """Log out and clear the session (HTML redirect)."""
    response = RedirectResponse(url="/", status_code=302)
    response.delete_cookie(SESSION_COOKIE_NAME)
    logger.info("User logged out")
    return response


@router.post("/logout")
async def logout_api():
    """Log out and clear the session (JSON API)."""
    from fastapi.responses import JSONResponse

    response = JSONResponse(content={"success": True})
    response.delete_cookie(SESSION_COOKIE_NAME)
    logger.info("User logged out via API")
    return response


@router.get("/status")
async def auth_status(request: Request, container: ContainerDep):
    """Check current authentication status. Includes isAdmin from Seerr when authenticated."""
    from scruffy.interface_adapters.gateways.seerr_gateway import SeerrGateway

    session_token = request.cookies.get(SESSION_COOKIE_NAME)

    if not session_token:
        return {"authenticated": False}

    user = verify_session_token(session_token)
    if not user:
        return {"authenticated": False}

    seerr_user = await container.seerr_gateway.get_user_by_plex_id(user.id)
    is_admin = SeerrGateway.is_seerr_admin(seerr_user)

    return {
        "authenticated": True,
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "thumb": user.thumb,
        },
        "isAdmin": is_admin,
    }
