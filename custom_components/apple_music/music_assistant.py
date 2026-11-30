"""Apple Music playlists and artist radio through Music Assistant.

Apple's public search knows no playlists. Music Assistant, when it is installed with
its Apple Music provider, searches the whole catalog, playlists included, and keeps
the playlists marked as favorite in its library. Finding them goes through Music
Assistant: the playlists play on Sonos like any other.

Sonos plays no Apple Music station from a link. Music Assistant's radio mode does
play an endless station of an artist: songs of the artist and of artists like them,
streamed by Music Assistant to the Sonos speaker.
"""

from __future__ import annotations

import asyncio
import logging
import re
from typing import TYPE_CHECKING, Any

from homeassistant.components.media_player import DOMAIN as MEDIA_PLAYER_DOMAIN
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from .api import CatalogItem, resize_artwork
from .const import DOMAIN, REQUEST_TIMEOUT, Kind

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

MUSIC_ASSISTANT_DOMAIN = "music_assistant"
SERVICE_SEARCH = "search"
SERVICE_PLAY_MEDIA = "play_media"
APPLE_MUSIC_PROVIDER = "apple_music"
# The most playlists Music Assistant returns at once: the favorites come in pages.
LIBRARY_PAGE = 500

# Music Assistant names an Apple Music playlist after the provider instance, like
# apple_music--wHd9x2h6://playlist/pl.6a236667fbc046a49b48ea9cf4e8b639.
_PLAYLIST = re.compile(r"^apple_music(?:--[^:]+)?://playlist/(pl?\.[-a-zA-Z0-9]+)$")
# Playlists of the catalog have ids like pl.77f96ce5, those of a library p.0EMR6fVX.
_PLAYLIST_ID = re.compile(r"^pl?\.[-a-zA-Z0-9]+$")


async def async_search_playlists(
    hass: HomeAssistant, query: str, limit: int
) -> list[CatalogItem]:
    """Return the Apple Music playlists Music Assistant finds, if it is installed."""
    entries = hass.config_entries.async_loaded_entries(MUSIC_ASSISTANT_DOMAIN)
    if not entries or not hass.services.has_service(
        MUSIC_ASSISTANT_DOMAIN, SERVICE_SEARCH
    ):
        return []
    try:
        async with asyncio.timeout(REQUEST_TIMEOUT):
            response = await hass.services.async_call(
                MUSIC_ASSISTANT_DOMAIN,
                SERVICE_SEARCH,
                {
                    "config_entry_id": entries[0].entry_id,
                    "name": query,
                    "media_type": [Kind.PLAYLIST.value],
                    "limit": limit,
                },
                blocking=True,
                return_response=True,
            )
    except (HomeAssistantError, TimeoutError) as err:
        # The playlists are extra: the rest of a search works without them.
        _LOGGER.debug("Music Assistant could not search for %s: %s", query, err)
        return []
    found: Any = (response or {}).get("playlists") or []
    return [
        CatalogItem(
            kind=Kind.PLAYLIST,
            id=match.group(1),
            name=playlist.get("name") or "",
            artwork_url=resize_artwork(image)
            if (image := playlist.get("image"))
            else None,
        )
        for playlist in found
        if (match := _PLAYLIST.match(playlist.get("uri") or ""))
    ]


async def async_favorite_playlists(hass: HomeAssistant) -> list[CatalogItem]:
    """Return every Apple Music playlist marked as favorite in Music Assistant.

    Music Assistant's get_library action names library items library://playlist/12,
    without the Apple Music id, so the favorites come from its client, whose items
    keep the id of every provider they are on.
    """
    entries = hass.config_entries.async_loaded_entries(MUSIC_ASSISTANT_DOMAIN)
    if (
        not entries
        or (mass := getattr(getattr(entries[0], "runtime_data", None), "mass", None))
        is None
    ):
        return []
    playlists: list[CatalogItem] = []
    seen: set[str] = set()
    offset = 0
    try:
        while True:
            async with asyncio.timeout(REQUEST_TIMEOUT):
                page = await mass.music.get_library_playlists(
                    favorite=True,
                    limit=LIBRARY_PAGE,
                    offset=offset,
                    order_by="sort_name",
                )
            for playlist in page:
                if (item := _favorite(mass, playlist)) and item.id not in seen:
                    seen.add(item.id)
                    playlists.append(item)
            if len(page) < LIBRARY_PAGE:
                return playlists
            offset += LIBRARY_PAGE
    except Exception as err:  # noqa: BLE001 # pylint: disable=broad-exception-caught
        # The favorites are extra, and the client raises its own errors: the
        # playlists of the Sonos favorites show without them.
        _LOGGER.debug("Music Assistant could not list the favorites: %s", err)
        return playlists


def _favorite(mass: Any, playlist: Any) -> CatalogItem | None:
    """Return a Music Assistant playlist as Apple Music playlist, if it is on it."""
    item_id = next(
        (
            mapping.item_id
            for mapping in playlist.provider_mappings
            if mapping.provider_domain == APPLE_MUSIC_PROVIDER
            and mapping.available
            and _PLAYLIST_ID.match(mapping.item_id)
        ),
        None,
    )
    if item_id is None:
        return None
    image = mass.get_media_item_image_url(playlist)
    return CatalogItem(
        kind=Kind.PLAYLIST,
        id=item_id,
        name=playlist.name or "",
        artwork_url=resize_artwork(image) if image else None,
    )


def artist_uri(artist_id: str) -> str:
    """Return how Music Assistant names an artist of the Apple Music catalog."""
    return f"{APPLE_MUSIC_PROVIDER}://artist/{artist_id}"


def can_play_radio(hass: HomeAssistant) -> bool:
    """Return whether Music Assistant is installed to play artist radio with."""
    return bool(
        hass.config_entries.async_loaded_entries(MUSIC_ASSISTANT_DOMAIN)
    ) and hass.services.has_service(MUSIC_ASSISTANT_DOMAIN, SERVICE_PLAY_MEDIA)


def _player(hass: HomeAssistant, speaker_id: str) -> str:
    """Return the Music Assistant player of a Sonos speaker, by its RINCON id.

    Music Assistant and Sonos give the media player of a speaker the same unique id.
    """
    if entity_id := er.async_get(hass).async_get_entity_id(
        MEDIA_PLAYER_DOMAIN, MUSIC_ASSISTANT_DOMAIN, speaker_id
    ):
        return entity_id
    raise HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key="no_music_assistant_player",
        translation_placeholders={"speaker": speaker_id},
    )


async def async_play_artist_radio(
    hass: HomeAssistant, speaker_ids: list[str], artist_id: str
) -> None:
    """Play an endless station of an artist on Sonos speakers, by their RINCON ids."""
    if not can_play_radio(hass):
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="no_music_assistant"
        )
    players = [_player(hass, speaker_id) for speaker_id in speaker_ids]
    await hass.services.async_call(
        MUSIC_ASSISTANT_DOMAIN,
        SERVICE_PLAY_MEDIA,
        {
            ATTR_ENTITY_ID: players,
            "media_id": artist_uri(artist_id),
            "media_type": Kind.ARTIST.value,
            "radio_mode": True,
            "enqueue": "replace",
        },
        blocking=True,
    )
