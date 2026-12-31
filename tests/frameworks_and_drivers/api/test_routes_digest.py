"""Tests for the digest routes."""

from unittest.mock import AsyncMock, Mock, patch

import pytest
from fastapi.testclient import TestClient

from scruffy.frameworks_and_drivers.api.app import create_app
from scruffy.frameworks_and_drivers.api.auth import (
    SESSION_COOKIE_NAME,
    PlexUser,
    create_session_token,
    sign_pin,
)
from scruffy.frameworks_and_drivers.database.digest_stores import DigestOptOutStore
from scruffy.frameworks_and_drivers.utils.signing import digest_token

SUBSCRIPTION = "/api/digest/subscription"


class MemoryOptOuts(DigestOptOutStore):
    def __init__(self):
        self.ids: set[int] = set()

    def opted_out(self):
        return self.ids

    def set_subscribed(self, user_id, subscribed):
        (self.ids.discard if subscribed else self.ids.add)(user_id)


@pytest.fixture
def container():
    container = Mock()
    container.digest_opt_outs = MemoryOptOuts()
    container.seerr_gateway.get_user_by_plex_id = AsyncMock(
        return_value={"id": 5, "email": "me@seerr.com", "permissions": 2}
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
    assert container.digest_opt_outs.ids == {7}
    assert client.get(SUBSCRIPTION, params=params).json() == {"subscribed": False}


def test_session_uses_the_seerr_user(signed_in, container):
    signed_in.put(SUBSCRIPTION, json={"subscribed": False})
    assert container.digest_opt_outs.ids == {5}

    signed_in.put(SUBSCRIPTION, json={"subscribed": True})
    assert container.digest_opt_outs.ids == set()


def test_needs_a_token_or_a_session(client):
    assert client.get(SUBSCRIPTION).status_code == 401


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
    assert container.digest_opt_outs.ids == set()


def test_one_click_needs_the_post(client, container):
    """Mail scanners open links, so only a POST may unsubscribe."""
    params = {"token": digest_token(7)}

    client.get("/unsubscribe", params=params)
    assert container.digest_opt_outs.ids == set()

    response = client.post(
        "/unsubscribe", params=params, data={"List-Unsubscribe": "One-Click"}
    )
    assert response.status_code == 200
    assert container.digest_opt_outs.ids == {7}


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
    container.seerr_gateway.get_user_by_plex_id.return_value = {
        "id": 5,
        "permissions": 0,
    }
    assert signed_in.post("/api/admin/digest/preview").status_code == 403
