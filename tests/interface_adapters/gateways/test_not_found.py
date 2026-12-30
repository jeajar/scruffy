"""Missing media: reported on lookup, success on delete."""

from unittest.mock import AsyncMock, Mock

import pytest

from scruffy.domain.value_objects.media_type import MediaType
from scruffy.interface_adapters.gateways.radarr_gateway import RadarrGateway
from scruffy.interface_adapters.gateways.seerr_gateway import SeerrGateway
from scruffy.interface_adapters.gateways.sonarr_gateway import SonarrGateway
from scruffy.interface_adapters.interfaces.http_client_interface import (
    HttpRequestError,
)
from scruffy.use_cases.interfaces.media_repository_interface import (
    MediaNotFoundError,
)


def _gateway(cls, status):
    settings = Mock()
    settings.get_services_config.return_value = Mock(
        radarr_url="http://r", sonarr_url="http://s", seerr_url="http://o"
    )
    client = AsyncMock()
    error = HttpRequestError("nope", status)
    client.get.side_effect = client.delete.side_effect = error
    return cls(settings, client)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("cls", "media_type"),
    [(RadarrGateway, MediaType.MOVIE), (SonarrGateway, MediaType.TV)],
)
async def test_media_managers(cls, media_type):
    gateway = _gateway(cls, 404)

    with pytest.raises(MediaNotFoundError):
        await gateway.get_media(1, media_type, [1])
    await gateway.delete_media(1, media_type, [1])

    with pytest.raises(HttpRequestError):
        await _gateway(cls, 500).delete_media(1, media_type, [1])


@pytest.mark.asyncio
async def test_seerr():
    await _gateway(SeerrGateway, 404).delete_request(1)
    await _gateway(SeerrGateway, 404).delete_media(1)

    with pytest.raises(HttpRequestError):
        await _gateway(SeerrGateway, 500).delete_request(1)
