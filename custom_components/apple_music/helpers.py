"""Helpers shared by the Apple Music actions and media source."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from homeassistant.components.media_player import DOMAIN as MEDIA_PLAYER_DOMAIN
from homeassistant.helpers import entity_registry as er

from . import music_assistant, sonos
from .api import is_library_playlist
from .const import DOMAIN, SONOS_DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .api import AppleMusicCatalog, CatalogItem


def get_catalog(hass: HomeAssistant) -> AppleMusicCatalog | None:
    """Return the catalog of the loaded config entry, if any."""
    if not (entries := hass.config_entries.async_loaded_entries(DOMAIN)):
        return None
    catalog: AppleMusicCatalog = entries[0].runtime_data
    return catalog


def is_sonos_player(hass: HomeAssistant, entity_id: str) -> bool:
    """Return whether the entity is a Sonos speaker, which plays Apple Music links."""
    entry = er.async_get(hass).async_get(entity_id)
    return (
        entry is not None
        and entry.domain == MEDIA_PLAYER_DOMAIN
        and entry.platform == SONOS_DOMAIN
    )


async def async_playlists(hass: HomeAssistant, entity_id: str) -> list[CatalogItem]:
    """Return the Apple Music playlists of the user.

    Those in the Sonos favorites of the household of entity_id come first, then the
    favorite playlists in Music Assistant, if it is installed, that Sonos lacks. A
    playlist of the catalog that is also saved in the library shows once.
    """
    in_sonos, in_music_assistant = await asyncio.gather(
        sonos.async_playlists(hass, entity_id),
        music_assistant.async_favorite_playlists(hass),
    )
    ids = {item.id for item in in_sonos}
    return _without_library_copies(
        in_sonos + [item for item in in_music_assistant if item.id not in ids]
    )


def _without_library_copies(playlists: list[CatalogItem]) -> list[CatalogItem]:
    """Leave out the library copies of catalog playlists that are listed too.

    Adding a playlist of the catalog to the library gives it another id, with the
    same name and artwork. A playlist of your own has artwork of its own.
    """

    def look(item: CatalogItem) -> tuple[str, str] | None:
        return (item.name.casefold(), item.artwork_url) if item.artwork_url else None

    catalog = {look(item) for item in playlists if not is_library_playlist(item.id)}
    catalog.discard(None)
    return [
        item
        for item in playlists
        if not is_library_playlist(item.id) or look(item) not in catalog
    ]
