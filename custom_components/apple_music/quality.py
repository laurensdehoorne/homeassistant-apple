"""The audio quality of what a Sonos speaker plays.

Sonos tells the bit depth and sample rate of a track through the control API of the
speaker itself, the websocket Home Assistant's Sonos integration plays announcements
with. It is asked for one answer at a time, nothing keeps listening.
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.helpers.aiohttp_client import async_get_clientsession

from . import sonos

if TYPE_CHECKING:
    import aiohttp
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

TIMEOUT = 5
_HEADERS = {
    # The key every client of the local API of a Sonos speaker uses.
    "X-Sonos-Api-Key": "123e4567-e89b-12d3-a456-426655440000",
    "Sec-WebSocket-Protocol": "v1.api.smartspeaker.audio",
}


async def _async_ask(
    ws: aiohttp.ClientWebSocketResponse, command: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Send a command and return the header and the body of the answer."""
    await ws.send_json([command, {}])
    header, body = await ws.receive_json()
    return header, body


async def _async_track(
    session: aiohttp.ClientSession, host: str, coordinator_id: str
) -> dict[str, Any]:
    """Return the track the group of a coordinator plays, as the speaker tells it."""
    async with session.ws_connect(
        f"wss://{host}:1443/websocket/api", headers=_HEADERS, ssl=False
    ) as ws:
        # An empty command fails, but the answer names the household.
        header, _ = await _async_ask(ws, {})
        household = header["householdId"]
        _, groups = await _async_ask(
            ws,
            {
                "namespace": "groups:1",
                "command": "getGroups",
                "householdId": household,
            },
        )
        group = next(
            group["id"]
            for group in groups["groups"]
            if group["coordinatorId"] == coordinator_id
        )
        _, status = await _async_ask(
            ws,
            {
                "namespace": "playbackMetadata:1",
                "command": "getMetadataStatus",
                "householdId": household,
                "groupId": group,
            },
        )
    track: dict[str, Any] = status.get("currentItem", {}).get("track", {})
    return track


async def async_quality(hass: HomeAssistant, entity_id: str) -> dict[str, Any]:
    """Return the quality of the track a Sonos speaker plays, and the id of the track.

    The quality is None when the speaker does not tell it, the id when the track has
    none.
    """
    host, coordinator_id = await sonos.async_coordinator_address(hass, entity_id)
    session = async_get_clientsession(hass, verify_ssl=False)
    try:
        async with asyncio.timeout(TIMEOUT):
            track = await _async_track(session, host, coordinator_id)
    except Exception as err:  # noqa: BLE001 # pylint: disable=broad-exception-caught
        # The quality is extra, and this API can change: the card shows none then.
        _LOGGER.debug("No audio quality from %s: %r", host, err)
        return {"id": None, "quality": None}
    quality = track.get("quality")
    return {
        "id": (track.get("id") or {}).get("objectId"),
        "quality": {
            "bit_depth": quality.get("bitDepth"),
            "sample_rate": quality.get("sampleRate"),
            "lossless": bool(quality.get("lossless")),
            "immersive": bool(quality.get("immersive")),
        }
        if quality
        else None,
    }
