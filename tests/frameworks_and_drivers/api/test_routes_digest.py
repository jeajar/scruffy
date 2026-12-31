"""Tests for the digest routes."""

from unittest.mock import AsyncMock, Mock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel, create_engine

from scruffy.domain.value_objects.email_kind import EmailKind
from scruffy.frameworks_and_drivers.api.app import create_app
from scruffy.frameworks_and_drivers.api.auth import (
    SESSION_COOKIE_NAME,
    PlexUser,
    create_session_token,
    sign_pin,
)
from scruffy.frameworks_and_drivers.database.email_opt_out_store import EmailOptOutStore
from scruffy.frameworks_and_drivers.utils.signing import digest_token
from scruffy.interface_adapters.gateways.seerr_gateway import SeerrAccount

SUBSCRIPTION = "/api/digest/subscription"
PREFERENCES = "/api/email-preferences"


def _digest_off(container):
    return container.email_opt_outs.opted_out(EmailKind.DIGEST)


@pytest.fixture
def container():
    container = Mock()
    # One shared connection, because the routes read from other threads
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    SQLModel.metadata.create_all(engine)
    container.email_opt_outs = EmailOptOutStore(engine)
    container.seerr_gateway.find_account = AsyncMock(
        return_value=SeerrAccount(id=5, email="me@seerr.com", is_admin=True)
    )
    container.send_digest_use_case.preview = AsyncMock(return_value=True)
    return container


@pytest.fixture
def client(container):
    with (
        patch(
            "scruffy.frameworks_and_drivers.api.app.Container", return_value=container
        ),
        patch("scruffy.frameworks_and_drivers.api.app.configure_logging"),
    ):
        app = create_app()
        app.state.container = container
        yield TestClient(app)


@pytest.fixture
def signed_in(client):
    user = PlexUser(id=42, uuid="u", username="me", email="me@plex.com")
    client.cookies.set(SESSION_COOKIE_NAME, create_session_token(user))
    return client


def test_link_works_signed_out(client, container):
    params = {"token": digest_token(7)}
    assert client.get(SUBSCRIPTION, params=params).json() == {"subscribed": True}

    response = client.put(SUBSCRIPTION, params=params, json={"subscribed": False})

    assert response.json() == {"subscribed": False}
    assert _digest_off(container) == {7}
    assert client.get(SUBSCRIPTION, params=params).json() == {"subscribed": False}


def test_preferences_change_one_at_a_time(signed_in, container):
    """They are stored under the Seerr user, not the Plex one."""
    all_on = {"reminder": True, "deletion": True, "digest": True}
    assert signed_in.get(PREFERENCES).json() == all_on

    response = signed_in.patch(PREFERENCES, json={"reminder": False})

    assert response.json() == {**all_on, "reminder": False}
    assert signed_in.get(PREFERENCES).json() == {**all_on, "reminder": False}
    assert container.email_opt_outs.opted_out(EmailKind.REMINDER) == {5}


def test_a_digest_link_and_the_preferences_agree(signed_in):
    signed_in.post("/unsubscribe", params={"token": digest_token(5)})
    assert signed_in.get(PREFERENCES).json()["digest"] is False


def test_preferences_need_a_session(client):
    """A digest link cannot turn reminders off."""
    params = {"token": digest_token(5)}
    assert client.get(PREFERENCES, params=params).status_code == 401
    assert (
        client.patch(PREFERENCES, params=params, json={"reminder": False}).status_code
        == 401
    )
    assert client.get(SUBSCRIPTION).status_code == 422


@pytest.mark.parametrize(
    "token",
    [
        "",
        "7",
        "7.",
        "7.é",
        "8." + digest_token(7).split(".")[1],
        f"7.{sign_pin(7)}",
    ],
)
def test_forged_links_are_refused(signed_in, container, token):
    """Even with a session, so a bad link never acts on the wrong person."""
    params = {"token": token}
    refused = [
        signed_in.get(SUBSCRIPTION, params=params),
        signed_in.put(SUBSCRIPTION, params=params, json={"subscribed": False}),
        signed_in.post("/unsubscribe", params=params),
    ]
    assert [r.status_code for r in refused] == [400, 400, 400]
    assert _digest_off(container) == set()


def test_one_click_needs_the_post(client, container):
    """Mail scanners open links, so only a POST may unsubscribe."""
    params = {"token": digest_token(7)}

    client.get("/unsubscribe", params=params)
    assert _digest_off(container) == set()

    response = client.post(
        "/unsubscribe", params=params, data={"List-Unsubscribe": "One-Click"}
    )
    assert response.status_code == 200
    assert _digest_off(container) == {7}


def test_preview_goes_to_the_calling_admin(signed_in, container):
    response = signed_in.post("/api/admin/digest/preview")

    assert response.json() == {"sent": True, "email": "me@seerr.com"}
    assert container.send_digest_use_case.preview.call_args[0][0].id == 5


def test_preview_reports_why_it_failed(signed_in, container):
    container.send_digest_use_case.preview.side_effect = ValueError("no schedule")

    response = signed_in.post("/api/admin/digest/preview")

    assert response.status_code == 502
    assert "no schedule" in response.json()["detail"]


def test_preview_is_for_admins(signed_in, container):
    container.seerr_gateway.find_account.return_value = SeerrAccount(
        id=5, email=None, is_admin=False
    )
    assert signed_in.post("/api/admin/digest/preview").status_code == 403
