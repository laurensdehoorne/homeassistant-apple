"""Tests for the audio quality of what a Sonos speaker plays."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest

from .conftest import OTHER_PLAYER, SONOS_PLAYER

if TYPE_CHECKING:
    from collections.abc import Generator

    from pytest_homeassistant_custom_component.typing import WebSocketGenerator

pytestmark = pytest.mark.usefixtures("setup_integration", "players")

GROUPS = {
    "groups": [
        {"id": "other", "coordinatorId": "RINCON_9"},
        {"id": "keuken", "coordinatorId": "RINCON_1"},
    ]
}


@pytest.fixture
def speaker(soco: MagicMock) -> Generator[MagicMock]:
    """Return the session the speaker's websocket is opened with."""
    soco.ip_address = "192.0.2.10"
    session = MagicMock()
    ws = session.ws_connect.return_value.__aenter__.return_value
    ws.send_json = AsyncMock()
    ws.receive_json = AsyncMock()
    with patch(
        "custom_components.apple_music.quality.async_get_clientsession",
        return_value=session,
    ):
        yield session


def _plays(session: MagicMock, track: dict[str, Any]) -> MagicMock:
    """Let the speaker answer that it plays a track."""
    ws: MagicMock = session.ws_connect.return_value.__aenter__.return_value
    ws.receive_json.side_effect = [
        [{"householdId": "Sonos_1", "success": False}, {}],
        [{"success": True}, GROUPS],
        [{"success": True}, {"currentItem": {"track": track}}],
    ]
    return ws


async def _ask(
    hass_ws_client: WebSocketGenerator, entity_id: str = SONOS_PLAYER
) -> Any:
    """Ask for the quality of what a speaker plays."""
    client = await hass_ws_client()
    await client.send_json_auto_id(
        {"type": "apple_music/quality", "entity_id": entity_id}
    )
    return await client.receive_json()


@pytest.mark.parametrize(
    "quality",
    [
        {"bit_depth": 24, "sample_rate": 48000, "lossless": True, "immersive": False},
        {"bit_depth": 24, "sample_rate": 96000, "lossless": True, "immersive": False},
        {"bit_depth": 16, "sample_rate": 48000, "lossless": False, "immersive": True},
    ],
)
async def test_quality(
    hass_ws_client: WebSocketGenerator, speaker: MagicMock, quality: dict[str, Any]
) -> None:
    """Test the quality the coordinator tells for the track of its group."""
    ws = _plays(
        speaker,
        {
            "id": {"objectId": "song:1776300101"},
            "quality": {
                "bitDepth": quality["bit_depth"],
                "sampleRate": quality["sample_rate"],
                "lossless": quality["lossless"],
                "immersive": quality["immersive"],
            },
        },
    )

    response = await _ask(hass_ws_client)

    assert response["result"] == {
        "id": "song:1776300101",
        "quality": quality,
    }
    assert speaker.ws_connect.call_args.args[0] == "wss://192.0.2.10:1443/websocket/api"
    assert ws.send_json.call_args.args[0][0]["groupId"] == "keuken"


async def test_no_quality(
    hass_ws_client: WebSocketGenerator, speaker: MagicMock
) -> None:
    """Test a track the speaker tells no quality of."""
    _plays(speaker, {})

    response = await _ask(hass_ws_client)

    assert response["result"] == {"id": None, "quality": None}


async def test_speaker_does_not_answer(
    hass_ws_client: WebSocketGenerator, speaker: MagicMock
) -> None:
    """Test no quality shows when the speaker cannot be asked."""
    speaker.ws_connect.side_effect = aiohttp.ClientConnectionError

    response = await _ask(hass_ws_client)

    assert response["result"] == {"id": None, "quality": None}


async def test_not_sonos(hass_ws_client: WebSocketGenerator) -> None:
    """Test only Sonos speakers are asked."""
    response = await _ask(hass_ws_client, OTHER_PLAYER)

    assert response["error"]["code"] == "not_sonos"
