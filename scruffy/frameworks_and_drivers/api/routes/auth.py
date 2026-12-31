"""Authentication routes for Plex OAuth."""

import logging

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from scruffy.frameworks_and_drivers.api.auth import (
    SESSION_COOKIE_NAME,
    SESSION_MAX_AGE,
    PlexUser,
    SignInProblem,
    create_plex_pin,
    create_session_token,
    find_seerr_account,
    sign_in,
    sign_pin,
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


def _start_session(request: Request, response: Response, user: PlexUser) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=create_session_token(user),
        max_age=SESSION_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=_cookie_secure(request),
    )


def _public(user: PlexUser) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "thumb": user.thumb,
    }


# The login page translates "not_imported"
_PROBLEM_TEXT = {
    SignInProblem.OTHER_BROWSER: "This sign-in expired or was started in another browser. Please try again.",
    SignInProblem.NOT_IMPORTED: "not_imported",
    SignInProblem.PLEX_FAILED: "Failed to verify with Plex",
    SignInProblem.SEERR_FAILED: "Failed to verify server access",
}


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
    """Where Plex sends the browser after a sign-in."""
    proof = request.cookies.get(_pin_cookie(pin_id))
    outcome = await sign_in(pin_id, proof, container.seerr_gateway)
    match outcome:
        case SignInProblem.OTHER_BROWSER | SignInProblem.NOT_CLAIMED:
            return RedirectResponse("/login?error=not_claimed", status_code=302)
        case SignInProblem.NOT_IMPORTED:
            return RedirectResponse("/login?error=not_imported", status_code=302)
        case SignInProblem():
            raise HTTPException(status_code=502, detail=_PROBLEM_TEXT[outcome])

    # The SPA page closes the popup or goes on to the app
    response = RedirectResponse(url="/login/complete", status_code=302)
    _start_session(request, response, outcome)
    return response


@router.post("/check-pin")
async def check_pin(
    request: Request, response: Response, pin_id: int, container: ContainerDep
):
    """Polled by the login page. Starts the session once the PIN is claimed."""
    proof = request.cookies.get(_pin_cookie(pin_id))
    outcome = await sign_in(pin_id, proof, container.seerr_gateway)
    if outcome is SignInProblem.NOT_CLAIMED:
        return {"authenticated": False}
    if isinstance(outcome, SignInProblem):
        return {"authenticated": False, "error": _PROBLEM_TEXT[outcome]}

    _start_session(request, response, outcome)
    return {"authenticated": True, "user": _public(outcome)}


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
    response = JSONResponse(content={"success": True})
    response.delete_cookie(SESSION_COOKIE_NAME)
    logger.info("User logged out via API")
    return response


@router.get("/status")
async def auth_status(request: Request, container: ContainerDep):
    """Check current authentication status. Includes isAdmin from Seerr when authenticated."""
    session_token = request.cookies.get(SESSION_COOKIE_NAME)

    if not session_token:
        return {"authenticated": False}

    user = verify_session_token(session_token)
    if not user:
        return {"authenticated": False}

    try:
        account = await find_seerr_account(container, user.id)
    except HTTPException:
        account = None  # Still signed in while Seerr is down, but not as an admin

    return {
        "authenticated": True,
        "user": _public(user),
        "isAdmin": account is not None and account.is_admin,
    }
