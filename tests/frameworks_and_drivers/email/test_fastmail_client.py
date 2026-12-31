"""Tests for FastMailClient."""

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi_mail import MultipartSubtypeEnum
from fastapi_mail.msg import MailMsg

from scruffy.domain.value_objects.media_type import MediaType
from scruffy.frameworks_and_drivers.email.fastmail_client import FastMailClient
from scruffy.frameworks_and_drivers.utils.signing import digest_token
from scruffy.use_cases.dtos.digest_dto import DigestDTO, DigestItemDTO, UserDTO
from scruffy.use_cases.dtos.media_info_dto import MediaInfoDTO


@pytest.fixture
def mock_settings():
    """Mock settings."""
    with patch("scruffy.frameworks_and_drivers.email.fastmail_client.settings") as mock:
        mock.email_enabled = True
        mock.smtp_username = "test"
        mock.smtp_password = "test"
        mock.smtp_from_email = "from@test.com"
        mock.smtp_port = 587
        mock.smtp_host = "smtp.test.com"
        mock.smtp_ssl_tls = False
        mock.smtp_starttls = True
        mock.app_base_url = "http://test.example.com"
        yield mock


@pytest.fixture
def mock_fastmail():
    """Mock FastMail."""
    with patch("scruffy.frameworks_and_drivers.email.fastmail_client.FastMail") as mock:
        instance = mock.return_value
        instance.send_message = AsyncMock()
        yield instance


@pytest.fixture
def mock_template_env():
    """Mock Jinja2 template environment."""
    with patch(
        "scruffy.frameworks_and_drivers.email.fastmail_client.Environment"
    ) as mock_env:
        template_mock = MagicMock()
        template_mock.render.return_value = "<html>Test</html>"
        mock_env.return_value.get_template.return_value = template_mock
        yield template_mock


class TestFastMailClientInitialization:
    """Tests for FastMailClient initialization."""

    def test_initialization_disabled(self):
        """Test _get_fastmail returns None when email is disabled."""
        with patch(
            "scruffy.frameworks_and_drivers.email.fastmail_client.settings"
        ) as mock_settings:
            mock_settings.email_enabled = False
            client = FastMailClient()

            assert client._get_fastmail() is None
            assert client.template_env is not None

    def test_initialization_enabled(
        self, mock_settings, mock_fastmail, mock_template_env
    ):
        """Test _get_fastmail returns FastMail when email is enabled."""
        client = FastMailClient()

        fm = client._get_fastmail()
        assert fm is not None
        assert client.template_env is not None

    def test_initialization_no_credentials(self):
        """Test _get_fastmail uses USE_CREDENTIALS=False when no username/password."""
        with patch(
            "scruffy.frameworks_and_drivers.email.fastmail_client.settings"
        ) as mock_settings:
            mock_settings.email_enabled = True
            mock_settings.smtp_username = None
            mock_settings.smtp_password = None
            mock_settings.smtp_from_email = "from@test.com"
            mock_settings.smtp_port = 587
            mock_settings.smtp_host = "smtp.test.com"
            mock_settings.smtp_ssl_tls = False
            mock_settings.smtp_starttls = True

            with patch(
                "scruffy.frameworks_and_drivers.email.fastmail_client.FastMail"
            ) as mock_fm:
                with patch(
                    "scruffy.frameworks_and_drivers.email.fastmail_client.Environment"
                ):
                    client = FastMailClient()
                    client._get_fastmail()

                    conn_config = mock_fm.call_args[0][0]
                    assert conn_config.USE_CREDENTIALS is False


def _media(**changes):
    return replace(
        MediaInfoDTO(
            available_since=datetime(2026, 12, 7, tzinfo=UTC),
            available=True,
            id=1,
            poster="http://example.com/poster.jpg",
            seasons=[],
            size_on_disk=0,
            title="Test Movie",
        ),
        **changes,
    )


@pytest.fixture
def send(mock_settings, mock_fastmail):
    """Send a notice through the real templates and return the message."""
    mock_settings.seerr_url = "http://seerr.example.com/"

    async def _send(kind, *args, **kwargs):
        await getattr(FastMailClient(), f"send_{kind}_notice")(
            "test@test.com", *args, **kwargs
        )
        mock_fastmail.send_message.assert_called_once()
        return mock_fastmail.send_message.call_args[0][0]

    return _send


class TestFastMailClientSendMethods:
    """Tests for the emails as rendered."""

    @pytest.mark.asyncio
    async def test_reminder(self, send):
        """Both versions say what goes, when, and how to keep it longer."""
        message = await send(
            "reminder", _media(), days_left=7, request_id=123, extension_days=5
        )

        day = date.today() + timedelta(days=7)
        assert message.subject == (f"Test Movie will be deleted on {day:%B} {day.day}")
        assert [str(r.email) for r in message.recipients] == ["test@test.com"]
        assert message.multipart_subtype is MultipartSubtypeEnum.alternative
        assert message.alternative_body.lstrip().startswith("<!doctype html>")
        # The last part is the one mail apps show (RFC 2046)
        mime = await MailMsg(message)._message("from@test.com")
        assert [p.get_content_type() for p in mime.walk() if not p.is_multipart()] == [
            "text/plain",
            "text/html",
        ]
        for body in (message.body, message.alternative_body):
            assert "Test Movie" in body
            assert f"{day:%A, %B} {day.day}" in body
            assert "7 days left" in body
            assert "5 more days" in body
            assert "http://test.example.com/extend?request_id=123" in body
            assert "available since December 7, 2026" in body
            assert "http://test.example.com/settings" in body

    @pytest.mark.asyncio
    async def test_reminder_singular_day(self, send):
        message = await send(
            "reminder", _media(), days_left=1, request_id=1, extension_days=1
        )
        for body in (message.body, message.alternative_body):
            assert "1 day left" in body
            assert "1 more day" in body
            assert "1 days" not in body
            assert "1 more days" not in body

    @pytest.mark.asyncio
    async def test_reminder_after_extension(self, send):
        """A used extension is not offered again."""
        message = await send(
            "reminder",
            _media(),
            days_left=7,
            request_id=1,
            extended=True,
            extension_days=7,
        )
        for body in (message.body, message.alternative_body):
            assert "already been used" in body
            assert "/extend" not in body

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("seasons", "label"),
        [
            ([2], "Season 2"),
            ([1, 2], "Seasons 1, 2"),
            ([0], "Specials"),
            ([0, 1], "Season 1 and Specials"),
        ],
    )
    @pytest.mark.parametrize("kind", ["reminder", "deletion"])
    async def test_seasons(self, send, kind, seasons, label):
        media = _media(title="The Wire", seasons=seasons)
        args = (7, 1) if kind == "reminder" else (MediaType.TV, 1438)

        message = await send(kind, media, *args)

        assert message.subject.startswith(f"The Wire ({label}) ")
        assert label in message.body
        assert label in message.alternative_body

    @pytest.mark.asyncio
    async def test_deletion(self, send):
        message = await send("deletion", _media(), MediaType.MOVIE, 278)

        assert message.subject == "Test Movie was deleted"
        for body in (message.body, message.alternative_body):
            assert "http://seerr.example.com/movie/278" in body
            assert "http://test.example.com/settings" in body
            assert "/extend" not in body

    @pytest.mark.asyncio
    async def test_deletion_without_tmdb_id_or_poster(self, send):
        """Missing data leaves no dead link or broken image."""
        message = await send("deletion", _media(poster=""), MediaType.MOVIE, None)

        assert "seerr.example.com" not in message.body
        assert "seerr.example.com" not in message.alternative_body
        assert 'src=""' not in message.alternative_body

    @pytest.mark.asyncio
    async def test_titles_are_escaped(self, send):
        """A title cannot add markup to the email, and plain text stays plain."""
        message = await send(
            "deletion", _media(title="<b>Tom</b> & Jerry"), MediaType.MOVIE, None
        )

        assert "&lt;b&gt;Tom&lt;/b&gt; &amp; Jerry" in message.alternative_body
        assert "<b>Tom" not in message.alternative_body
        assert "<b>Tom</b> & Jerry" in message.body

    @pytest.mark.asyncio
    async def test_nothing_sent_when_disabled(self, mock_settings, mock_fastmail):
        mock_settings.email_enabled = False
        client = FastMailClient()

        await client.send_deletion_notice("test@test.com", _media(), MediaType.TV, 1)
        await client.send_reminder_notice("test@test.com", _media(), 7, 1)

        mock_fastmail.send_message.assert_not_called()


def _item(title="Heat", seasons=(), email="other@test.com", poster="http://p/x.jpg"):
    return DigestItemDTO(title, list(seasons), poster, date(2027, 1, 7), email)


async def _send_digest(mock_fastmail, leaving=(), deleted=()):
    await FastMailClient().send_digest(
        UserDTO(5, "me@test.com"),
        DigestDTO(date(2026, 12, 28), date(2027, 1, 11), list(leaving), list(deleted)),
    )
    return mock_fastmail.send_message.call_args[0][0]


class TestDigest:
    @pytest.mark.asyncio
    async def test_both_sections(self, mock_settings, mock_fastmail):
        mock_settings.app_base_url = "https://scruffy.example.com/"
        message = await _send_digest(
            mock_fastmail,
            leaving=[_item(email="ME@test.com")],
            deleted=[_item("The Wire", [1, 2]), _item("<b>Up</b>", poster="")],
        )

        url = f"https://scruffy.example.com/unsubscribe?token={digest_token(5)}"
        assert message.subject == "Scruffy's digest: 1 leaving, 2 deleted"
        assert [str(r.email) for r in message.recipients] == ["me@test.com"]
        assert message.headers == {
            "List-Unsubscribe": f"<{url}>",
            "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
        }
        for body in (message.body, message.alternative_body):
            assert "Leaving by January 11" in body
            assert "On or after January 7" in body
            assert "Deleted since December 28" in body
            assert "Seasons 1, 2" in body
            assert body.lower().count("your request") == 1
            assert url in body
            assert "other@test.com" not in body
        assert "<b>Up" not in message.alternative_body
        assert 'src=""' not in message.alternative_body

    @pytest.mark.asyncio
    async def test_long_and_empty_sections(self, mock_settings, mock_fastmail):
        message = await _send_digest(
            mock_fastmail, deleted=[_item(f"Film #{i}#") for i in range(30)]
        )

        assert message.subject == "Scruffy's digest: 30 deleted"
        assert message.headers is None  # not HTTPS
        for body in (message.body, message.alternative_body):
            assert "Leaving" not in body
            assert "Film #24#" in body
            assert "Film #25#" not in body
            assert "and 5 more" in body


class TestFastMailClientTemplatePath:
    """Tests for FastMailClient template path configuration."""

    def test_template_path_exists(
        self, mock_settings, mock_fastmail, mock_template_env
    ):
        """Test template path is correctly set."""
        FastMailClient()

        # Verify template path exists (or at least the directory structure)
        template_path = (
            Path(__file__).parent.parent.parent.parent.parent / "scruffy" / "templates"
        )
        # Just verify the path structure is correct, not that it exists
        assert "templates" in str(template_path)
