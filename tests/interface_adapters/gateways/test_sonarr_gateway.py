"""Tests for SonarrGateway."""

from datetime import UTC, datetime
from types import SimpleNamespace

import httpx
import pytest
import respx

from scruffy.domain.value_objects.media_type import MediaType
from scruffy.frameworks_and_drivers.http.http_client import HttpClient
from scruffy.interface_adapters.gateways.sonarr_gateway import SonarrGateway


def _make_settings_provider(base_url: str, api_key: str):
    """Create mock SettingsProvider returning given url/api_key for Sonarr."""
    config = SimpleNamespace(
        seerr_url="http://test.com",
        seerr_api_key="test-key",
        radarr_url="http://test.com",
        radarr_api_key="test-key",
        sonarr_url=base_url,
        sonarr_api_key=api_key,
    )
    provider = SimpleNamespace()
    provider.get_services_config = lambda: config
    return provider


@pytest.fixture
def base_url():
    """Base URL for testing."""
    return "http://test.com"


@pytest.fixture
def api_key():
    """API key for testing."""
    return "test-api-key"


@pytest.fixture
def gateway(base_url, api_key):
    """Create SonarrGateway instance."""
    return SonarrGateway(_make_settings_provider(base_url, api_key), HttpClient())


@pytest.mark.asyncio
async def test_status_success(gateway, base_url):
    """Test status returns True on successful connection."""
    with respx.mock(base_url=base_url) as respx_mock:
        respx_mock.get("/api/v3/system/status").mock(
            return_value=httpx.Response(200, json={"version": "4.0.0"})
        )

        result = await gateway.status()

        assert result is True


@pytest.mark.asyncio
async def test_status_failure(gateway, base_url):
    """Test status returns False on connection failure."""
    with respx.mock(base_url=base_url) as respx_mock:
        respx_mock.get("/api/v3/system/status").mock(return_value=httpx.Response(500))

        result = await gateway.status()

        assert result is False


@pytest.fixture
def mock_series_response():
    """Mock series response."""
    return {
        "id": 1,
        "title": "Test Series",
        "images": [{"coverType": "poster", "remoteUrl": "http://test.com/poster.jpg"}],
        "seasons": [
            {"seasonNumber": 1, "monitored": True},
            {"seasonNumber": 2, "monitored": True},
        ],
    }


@pytest.fixture
def mock_episodes_response():
    """Mock episodes response."""
    return [
        {
            "seasonNumber": 1,
            "episodeNumber": 1,
            "hasFile": True,
            "episodeFileId": 101,
            "episodeFile": {
                "dateAdded": "2024-01-01T12:00:00Z",
                "size": 500000,
            },
        },
        {
            "seasonNumber": 1,
            "episodeNumber": 2,
            "hasFile": True,
            "episodeFileId": 102,
            "episodeFile": {
                "dateAdded": "2024-01-02T12:00:00Z",
                "size": 500000,
            },
        },
    ]


@pytest.mark.asyncio
async def test_get_media_complete(
    gateway, base_url, mock_series_response, mock_episodes_response
):
    """Test get_media returns complete MediaInfoDTO."""
    with respx.mock(base_url=base_url) as respx_mock:
        respx_mock.get("/api/v3/series/1").mock(
            return_value=httpx.Response(200, json=mock_series_response)
        )
        respx_mock.get("/api/v3/episode").mock(
            return_value=httpx.Response(200, json=mock_episodes_response)
        )

        result = await gateway.get_media(1, MediaType.TV, [1])

        assert result.title == "Test Series"
        assert result.available is True
        assert result.poster == "http://test.com/poster.jpg"
        assert result.size_on_disk == 1000000
        assert result.seasons == [1]


@pytest.mark.asyncio
async def test_get_media_unavailable(gateway, base_url, mock_series_response):
    """Test get_media handles unavailable episodes."""
    unavailable_episodes = [
        {
            "seasonNumber": 1,
            "episodeNumber": 1,
            "hasFile": False,
        }
    ]

    with respx.mock(base_url=base_url) as respx_mock:
        respx_mock.get("/api/v3/series/1").mock(
            return_value=httpx.Response(200, json=mock_series_response)
        )
        respx_mock.get("/api/v3/episode").mock(
            return_value=httpx.Response(200, json=unavailable_episodes)
        )

        result = await gateway.get_media(1, MediaType.TV, [1])

        assert result.available is False
        assert result.available_since is None


@pytest.mark.asyncio
async def test_get_media_raises_for_movie(gateway):
    """Test get_media raises ValueError for movie type."""
    with pytest.raises(ValueError, match="SonarrGateway only handles TV shows"):
        await gateway.get_media(1, MediaType.MOVIE, [])


@pytest.mark.asyncio
async def test_delete_media(gateway, base_url, mock_series_response):
    """Test delete_media deletes seasons."""
    mock_episodes = [
        {
            "seasonNumber": 1,
            "episodeNumber": 1,
            "hasFile": True,
            "episodeFileId": 101,
        }
    ]

    with respx.mock(base_url=base_url) as respx_mock:
        respx_mock.get("/api/v3/series/1").mock(
            return_value=httpx.Response(200, json=mock_series_response)
        )
        respx_mock.put("/api/v3/series/1").mock(
            return_value=httpx.Response(200, json=mock_series_response)
        )
        respx_mock.get("/api/v3/episode").mock(
            return_value=httpx.Response(200, json=mock_episodes)
        )
        respx_mock.delete("/api/v3/episodefile/101").mock(
            return_value=httpx.Response(200)
        )

        await gateway.delete_media(1, MediaType.TV, [1])

        # Verify monitoring was updated and files deleted
        assert any(call.request.method == "PUT" for call in respx_mock.calls)
        assert any(
            call.request.url.path == "/api/v3/episodefile/101"
            for call in respx_mock.calls
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(("files_left", "series_deleted"), [(10, False), (0, True)])
async def test_delete_media_removes_series_only_when_no_files_are_left(
    gateway, base_url, files_left, series_deleted
):
    """Another season's files keep the series, even if nothing is monitored."""
    series = {
        "id": 1,
        "title": "Test Series",
        "seasons": [
            {"seasonNumber": 1, "monitored": False},
            {"seasonNumber": 2, "monitored": False},
        ],
        "statistics": {"episodeFileCount": files_left},
    }

    with respx.mock(base_url=base_url, assert_all_called=False) as respx_mock:
        respx_mock.get("/api/v3/series/1").mock(
            return_value=httpx.Response(200, json=series)
        )
        respx_mock.put("/api/v3/series/1").mock(
            return_value=httpx.Response(200, json=series)
        )
        respx_mock.get("/api/v3/episode").mock(
            return_value=httpx.Response(200, json=[])
        )
        delete_series = respx_mock.delete("/api/v3/series/1").mock(
            return_value=httpx.Response(200)
        )

        await gateway.delete_media(1, MediaType.TV, [1])

    assert delete_series.called is series_deleted


@pytest.mark.asyncio
async def test_delete_media_raises_for_movie(gateway):
    """Test delete_media raises ValueError for movie type."""
    with pytest.raises(ValueError, match="SonarrGateway only handles TV shows"):
        await gateway.delete_media(1, MediaType.MOVIE, [])


@pytest.mark.asyncio
async def test_get_series(gateway, base_url, mock_series_response):
    """Test get_series retrieves series information."""
    with respx.mock(base_url=base_url) as respx_mock:
        respx_mock.get("/api/v3/series/1").mock(
            return_value=httpx.Response(200, json=mock_series_response)
        )

        result = await gateway.get_series(1)

        assert result == mock_series_response


@pytest.mark.asyncio
async def test_get_episodes(gateway, base_url, mock_episodes_response):
    """Test get_episodes retrieves episodes for season."""
    with respx.mock(base_url=base_url) as respx_mock:
        respx_mock.get("/api/v3/episode").mock(
            return_value=httpx.Response(200, json=mock_episodes_response)
        )

        result = await gateway.get_episodes(1, 1)

        assert result == mock_episodes_response
        # Verify query parameters
        params = dict(respx_mock.calls.last.request.url.params)
        assert params["seriesId"] == "1"
        assert params["seasonNumber"] == "1"


@pytest.mark.asyncio
async def test_delete_season_files(gateway, base_url, mock_episodes_response):
    """Test delete_season_files deletes episode files."""
    with respx.mock(base_url=base_url) as respx_mock:
        respx_mock.get("/api/v3/episode").mock(
            return_value=httpx.Response(200, json=mock_episodes_response)
        )
        respx_mock.delete("/api/v3/episodefile/101").mock(
            return_value=httpx.Response(200)
        )
        respx_mock.delete("/api/v3/episodefile/102").mock(
            return_value=httpx.Response(200)
        )

        await gateway.delete_season_files(1, [1])

        # Verify both episode files were deleted
        delete_calls = [
            call for call in respx_mock.calls if call.request.method == "DELETE"
        ]
        assert len(delete_calls) == 2


@pytest.mark.asyncio
async def test_update_season_monitoring(gateway, base_url, mock_series_response):
    """Test update_season_monitoring updates monitoring status."""
    with respx.mock(base_url=base_url) as respx_mock:
        respx_mock.get("/api/v3/series/1").mock(
            return_value=httpx.Response(200, json=mock_series_response)
        )
        respx_mock.put("/api/v3/series/1").mock(
            return_value=httpx.Response(200, json=mock_series_response)
        )

        await gateway.update_season_monitoring(1, [1])

        # Verify PUT was called
        put_call = next(
            call for call in respx_mock.calls if call.request.method == "PUT"
        )
        assert put_call is not None


@pytest.mark.asyncio
async def test_delete_empty_series(gateway, base_url):
    """Test _delete_empty_series deletes series when all seasons unmonitored."""
    series_with_unmonitored = {
        "id": 1,
        "title": "Test Series",
        "seasons": [
            {"seasonNumber": 1, "monitored": False},
            {"seasonNumber": 2, "monitored": False},
        ],
    }

    with respx.mock(base_url=base_url) as respx_mock:
        respx_mock.get("/api/v3/series/1").mock(
            return_value=httpx.Response(200, json=series_with_unmonitored)
        )
        respx_mock.delete("/api/v3/series/1").mock(return_value=httpx.Response(204))

        await gateway._delete_empty_series(1)

        assert any(
            call.request.url.path == "/api/v3/series/1"
            for call in respx_mock.calls
            if call.request.method == "DELETE"
        )


def test_get_series_poster():
    """Test _get_series_poster extracts poster URL."""
    gateway = SonarrGateway(
        _make_settings_provider("http://test.com", "test-key"),
        HttpClient(),
    )
    images = [
        {"coverType": "poster", "remoteUrl": "http://test.com/poster.jpg"},
        {"coverType": "fanart", "remoteUrl": "http://test.com/fanart.jpg"},
    ]

    poster = gateway._get_series_poster(images)

    assert poster == "http://test.com/poster.jpg"


def test_get_series_poster_no_poster():
    """Test _get_series_poster returns None when no poster."""
    gateway = SonarrGateway(
        _make_settings_provider("http://test.com", "test-key"),
        HttpClient(),
    )
    images = [{"coverType": "fanart", "remoteUrl": "http://test.com/fanart.jpg"}]

    poster = gateway._get_series_poster(images)

    assert poster is None


def test_gateway_initialization(base_url, api_key):
    """Test gateway initialization with settings provider."""
    provider = _make_settings_provider(base_url, api_key)
    http_client = HttpClient()
    gateway = SonarrGateway(provider, http_client)

    assert gateway._settings_provider is provider
    assert gateway.http_client is http_client


@pytest.mark.asyncio
async def test_get_media_counts_episodes_across_partial_seasons(
    gateway, base_url, mock_series_response, mock_episodes_response
):
    """A missing episode in one season does not hide the others' progress."""
    missing = [{"seasonNumber": 1, "episodeNumber": 1, "hasFile": False}]
    with respx.mock(base_url=base_url) as respx_mock:
        respx_mock.get("/api/v3/series/1").mock(
            return_value=httpx.Response(200, json=mock_series_response)
        )
        respx_mock.get("/api/v3/episode").mock(
            side_effect=[
                httpx.Response(200, json=missing),
                httpx.Response(200, json=mock_episodes_response),
            ]
        )

        result = await gateway.get_media(1, MediaType.TV, [1, 2])

    assert result.available is False
    assert result.available_since is None
    assert (result.episodes_available, result.episodes_total) == (2, 3)


def _episode(has_file: bool, added: str = "2024-01-02T12:00:00Z") -> dict:
    file = {"episodeFile": {"dateAdded": added, "size": 100}} if has_file else {}
    return {"hasFile": has_file, **file}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("episodes", "available_since", "size", "progress"),
    [
        pytest.param(
            {0: [_episode(False)], 1: [_episode(True)]},
            datetime(2024, 1, 2, 12, tzinfo=UTC),
            100,
            (1, 1),
            id="missing specials are ignored",
        ),
        pytest.param(
            {0: [_episode(True, "2024-06-01T12:00:00Z")], 1: [_episode(True)]},
            datetime(2024, 1, 2, 12, tzinfo=UTC),
            200,
            (1, 1),
            id="late specials do not restart the period but use space",
        ),
        pytest.param(
            {0: [_episode(True)], 1: [_episode(False)]},
            None,
            100,
            (0, 1),
            id="a missing regular episode still counts",
        ),
        pytest.param(
            {0: [_episode(True)], 1: []},
            None,
            100,
            (0, 0),
            id="specials do not stand in for a season without episodes",
        ),
        pytest.param(
            {0: [_episode(True), _episode(False)]},
            None,
            100,
            (1, 2),
            id="specials alone must be complete",
        ),
        pytest.param(
            {0: [_episode(True)]},
            datetime(2024, 1, 2, 12, tzinfo=UTC),
            100,
            (1, 1),
            id="complete specials alone are available",
        ),
    ],
)
async def test_get_media_specials(
    gateway, base_url, mock_series_response, episodes, available_since, size, progress
):
    """Specials only decide availability when nothing else was requested."""
    with respx.mock(base_url=base_url) as respx_mock:
        respx_mock.get("/api/v3/series/1").mock(
            return_value=httpx.Response(200, json=mock_series_response)
        )
        for season, listed in episodes.items():
            respx_mock.get("/api/v3/episode", params={"seasonNumber": season}).mock(
                return_value=httpx.Response(200, json=listed)
            )

        result = await gateway.get_media(1, MediaType.TV, list(episodes))

    assert result.available_since == available_since
    assert result.size_on_disk == size
    assert (result.episodes_available, result.episodes_total) == progress
