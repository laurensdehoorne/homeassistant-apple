"""Apple Music playlists, favorites and artist radio through Music Assistant.

Apple's public search knows no playlists. Music Assistant, when it is installed with
its Apple Music provider, searches the whole catalog, playlists included, and keeps
the playlists marked as favorite in its library. Finding them goes through Music
Assistant: the playlists play on Sonos like any other.

Sonos plays no Apple Music station from a link. Artist radio is made up instead: the
top songs of the artist, mixed with songs Music Assistant finds similar to them. Music
Assistant only names the songs: they are queued like any other, so the Sonos speaker
streams them from Apple Music itself, lossless included.
"""

from __future__ import annotations

import asyncio
import logging
import random
import re
from typing import TYPE_CHECKING, Any

from homeassistant.components.media_player import MediaPlayerEnqueue
from homeassistant.exceptions import HomeAssistantError

from . import sonos
from .api import AppleMusicCatalog, AppleMusicError, CatalogItem, resize_artwork
from .const import DOMAIN, REQUEST_TIMEOUT, Kind

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence

    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

MUSIC_ASSISTANT_DOMAIN = "music_assistant"
SERVICE_SEARCH = "search"
APPLE_MUSIC_PROVIDER = "apple_music"
# The most playlists Music Assistant returns at once: the favorites come in pages.
LIBRARY_PAGE = 500
# A station is this many songs: the artist's top songs, and songs similar to a few
# of them.
RADIO_SIZE = 50
RADIO_ARTIST_SONGS = 15
RADIO_SEEDS = 5
RADIO_SIMILAR_SONGS = 15

# Music Assistant names an Apple Music playlist after the provider instance, like
# apple_music--wHd9x2h6://playlist/pl.6a236667fbc046a49b48ea9cf4e8b639.
_PLAYLIST = re.compile(r"^apple_music(?:--[^:]+)?://playlist/(pl?\.[-a-zA-Z0-9]+)$")
# Playlists of the catalog have ids like pl.77f96ce5, those of a library p.0EMR6fVX.
_PLAYLIST_ID = re.compile(r"^pl?\.[-a-zA-Z0-9]+$")
# Songs and albums of the catalog have numeric ids, those of a library ids like
# i.EYVbPO4 and l.0EMR6fV.
_CATALOG_ID = re.compile(r"^\d+$")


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
    """Return every Apple Music playlist marked as favorite in Music Assistant."""
    if (mass := _client(hass)) is None:
        return []
    return await _async_favorites(
        mass, mass.music.get_library_playlists, Kind.PLAYLIST, _PLAYLIST_ID
    )


async def async_favorite_albums(hass: HomeAssistant) -> list[CatalogItem]:
    """Return every Apple Music album marked as favorite in Music Assistant."""
    if (mass := _client(hass)) is None:
        return []
    return await _async_favorites(
        mass, mass.music.get_library_albums, Kind.ALBUM, _CATALOG_ID
    )


async def async_favorite_songs(hass: HomeAssistant) -> list[CatalogItem]:
    """Return every Apple Music song marked as favorite in Music Assistant."""
    if (mass := _client(hass)) is None:
        return []
    return await _async_favorites(
        mass, mass.music.get_library_tracks, Kind.SONG, _CATALOG_ID
    )


async def _async_favorites(
    mass: Any,
    get_library: Callable[..., Awaitable[Sequence[Any]]],
    kind: Kind,
    ids: re.Pattern[str],
) -> list[CatalogItem]:
    """Return the favorites of one kind that are on Apple Music.

    Music Assistant's get_library action names library items library://album/12,
    without the Apple Music id, so the favorites come from its client, whose items
    keep the id of every provider they are on.
    """
    favorites: list[CatalogItem] = []
    seen: set[str] = set()
    offset = 0
    try:
        while True:
            async with asyncio.timeout(REQUEST_TIMEOUT):
                page = await get_library(
                    favorite=True,
                    limit=LIBRARY_PAGE,
                    offset=offset,
                    order_by="sort_name",
                )
            for media in page:
                if (item := _favorite(mass, media, kind, ids)) and item.id not in seen:
                    seen.add(item.id)
                    favorites.append(item)
            if len(page) < LIBRARY_PAGE:
                return favorites
            offset += LIBRARY_PAGE
    except Exception as err:  # noqa: BLE001 # pylint: disable=broad-exception-caught
        # The favorites are extra, and the client raises its own errors: the card
        # works without them.
        _LOGGER.debug("Music Assistant could not list the favorite %ss: %s", kind, err)
        return favorites


# Recently played items come as a reference to the item on its provider.
_RECENT = re.compile(r"^apple_music(?:--[^:]+)?://(?:track|album)/(\d+)$")
RECENT_LIMIT = 25


async def async_recently_played(hass: HomeAssistant) -> dict[str, list[CatalogItem]]:
    """Return the Apple Music songs and albums Music Assistant played last."""
    result: dict[str, list[CatalogItem]] = {"songs": [], "albums": []}
    if (mass := _client(hass)) is None:
        return result
    for group, kind, media_type in (
        ("songs", Kind.SONG, "track"),
        ("albums", Kind.ALBUM, "album"),
    ):
        try:
            async with asyncio.timeout(REQUEST_TIMEOUT):
                played = await mass.music.recently_played(
                    limit=RECENT_LIMIT, media_types=[media_type]
                )
        except Exception as err:  # noqa: BLE001 # pylint: disable=broad-exception-caught
            # The history is extra, and the client raises its own errors.
            _LOGGER.debug(
                "Music Assistant could not list the recent %ss: %s", kind, err
            )
            continue
        seen: set[str] = set()
        for media in played:
            if (item := _recent(mass, media, kind)) and item.id not in seen:
                seen.add(item.id)
                result[group].append(item)
    return result


async def async_is_favorite(hass: HomeAssistant, song_id: str) -> bool | None:
    """Return whether an Apple Music song is a favorite in Music Assistant.

    None when Music Assistant is not installed or cannot tell.
    """
    if (mass := _client(hass)) is None:
        return None
    track = await _async_track(mass, song_id)
    return None if track is None else bool(track.favorite)


async def async_set_favorite(
    hass: HomeAssistant,
    song_id: str,
    favorite: bool,  # noqa: FBT001
) -> None:
    """Make an Apple Music song a favorite in Music Assistant, or take it out."""
    if (mass := _client(hass)) is None:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="no_music_assistant"
        )
    try:
        async with asyncio.timeout(REQUEST_TIMEOUT):
            if favorite:
                await mass.music.add_item_to_favorites(
                    f"{APPLE_MUSIC_PROVIDER}://track/{song_id}"
                )
            elif (track := await _async_track(mass, song_id)) is not None:
                # Only a song of the library can be a favorite to take out.
                await mass.music.remove_item_from_favorites("track", track.item_id)
    except Exception as err:  # pylint: disable=broad-exception-caught
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="request_failed",
            translation_placeholders={"error": str(err)},
        ) from err


async def _async_track(mass: Any, song_id: str) -> Any:
    """Return the track of an Apple Music song as the library has it, if any."""
    try:
        async with asyncio.timeout(REQUEST_TIMEOUT):
            return await mass.music.get_track(song_id, APPLE_MUSIC_PROVIDER)
    except Exception as err:  # noqa: BLE001 # pylint: disable=broad-exception-caught
        # The heart is extra, and the client raises its own errors.
        _LOGGER.debug("Music Assistant has no track %s: %s", song_id, err)
        return None


def _recent(mass: Any, media: Any, kind: Kind) -> CatalogItem | None:
    """Return a recently played item as Apple Music item, if it is on it."""
    if getattr(media, "provider_mappings", None):
        item_id = _apple_music_id(media, _CATALOG_ID)
    else:
        match = _RECENT.match(getattr(media, "uri", None) or "")
        item_id = match.group(1) if match else None
    if item_id is None:
        return None
    image = mass.get_media_item_image_url(media)
    artists = getattr(media, "artists", None)
    album = getattr(media, "album", None)
    return CatalogItem(
        kind=kind,
        id=item_id,
        name=media.name or "",
        artist=artists[0].name if artists else None,
        album=album.name if album and kind is Kind.SONG else None,
        artwork_url=resize_artwork(image) if image else None,
    )


def _apple_music_id(media: Any, ids: re.Pattern[str]) -> str | None:
    """Return the Apple Music id of a Music Assistant item, if it has one like ids."""
    return next(
        (
            str(mapping.item_id)
            for mapping in media.provider_mappings
            if mapping.provider_domain == APPLE_MUSIC_PROVIDER
            and mapping.available
            and ids.match(mapping.item_id)
        ),
        None,
    )


def _favorite(
    mass: Any, media: Any, kind: Kind, ids: re.Pattern[str]
) -> CatalogItem | None:
    """Return a Music Assistant favorite as Apple Music item, if it is on it."""
    if (item_id := _apple_music_id(media, ids)) is None:
        return None
    image = mass.get_media_item_image_url(media)
    artists = getattr(media, "artists", None)
    album = getattr(media, "album", None)
    return CatalogItem(
        kind=kind,
        id=item_id,
        name=media.name or "",
        artist=artists[0].name if artists else None,
        album=album.name if album and kind is Kind.SONG else None,
        artwork_url=resize_artwork(image) if image else None,
    )


def _client(hass: HomeAssistant) -> Any:
    """Return the client of Music Assistant, if it is installed and loaded."""
    entries = hass.config_entries.async_loaded_entries(MUSIC_ASSISTANT_DOMAIN)
    if not entries:
        return None
    return getattr(getattr(entries[0], "runtime_data", None), "mass", None)


def can_play_radio(hass: HomeAssistant) -> bool:
    """Return whether Music Assistant is installed to make artist radio with."""
    return _client(hass) is not None


def _song(track: Any) -> CatalogItem | None:
    """Return a Music Assistant track as Apple Music song, if it is in the catalog."""
    if (item_id := _apple_music_id(track, _CATALOG_ID)) is None:
        return None
    artists = getattr(track, "artists", None)
    album = getattr(track, "album", None)
    return CatalogItem(
        kind=Kind.SONG,
        id=item_id,
        name=track.name or "",
        artist=artists[0].name if artists else None,
        album=album.name if album else None,
    )


async def _async_similar(mass: Any, song: CatalogItem) -> list[CatalogItem]:
    """Return the songs Music Assistant finds similar to a song."""
    try:
        async with asyncio.timeout(REQUEST_TIMEOUT):
            tracks = await mass.music.similar_tracks(
                song.id, APPLE_MUSIC_PROVIDER, limit=RADIO_SIMILAR_SONGS
            )
    except Exception as err:  # noqa: BLE001 # pylint: disable=broad-exception-caught
        # The client raises its own errors. A station of fewer songs still plays.
        _LOGGER.warning(
            "Music Assistant could not find songs similar to %s: %r", song.id, err
        )
        return []
    return [similar for track in tracks if (similar := _song(track))]


async def _async_station(mass: Any, songs: list[CatalogItem]) -> list[CatalogItem]:
    """Return a station of an artist's top songs and songs similar to them.

    It opens with the artist's most popular song, the rest is shuffled.
    """
    seeds = random.sample(songs, min(RADIO_SEEDS, len(songs)))
    similar = await asyncio.gather(*(_async_similar(mass, seed) for seed in seeds))
    first, *rest = songs
    mix: dict[str, CatalogItem] = {}
    for song in [*rest, *(song for found in similar for song in found)]:
        if song.id != first.id:
            mix.setdefault(song.id, song)
    others = list(mix.values())
    random.shuffle(others)
    return [first, *others[: RADIO_SIZE - 1]]


async def async_play_artist_radio(
    hass: HomeAssistant,
    catalog: AppleMusicCatalog,
    entity_ids: list[str],
    artist_id: str,
) -> None:
    """Play a station of an artist on Sonos speakers, streamed from Apple Music."""
    if (mass := _client(hass)) is None:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="no_music_assistant"
        )
    try:
        songs = await catalog.artist_songs(artist_id, RADIO_ARTIST_SONGS)
    except AppleMusicError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="request_failed",
            translation_placeholders={"error": str(err)},
        ) from err
    if not songs:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="no_results",
            translation_placeholders={"query": artist_id},
        )
    first, *rest = await _async_station(mass, songs)
    # The music starts with the first song, while the others are still queued.
    await sonos.async_play(hass, entity_ids, [first], MediaPlayerEnqueue.REPLACE)
    if rest:
        await sonos.async_play(hass, entity_ids, rest, MediaPlayerEnqueue.ADD)
