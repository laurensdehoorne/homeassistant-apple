"""Fixtures for the Apple Music integration tests."""

from __future__ import annotations

import importlib
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.components.homeassistant.exposed_entities import (
    async_expose_entity,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import SupportsResponse
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.apple_music.const import (
    CHARTS_URL,
    CONF_STOREFRONT,
    DOMAIN,
    LOOKUP_URL,
    SEARCH_URL,
)

from . import load_json, load_text

if TYPE_CHECKING:
    from collections.abc import Generator

    from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse
    from pytest_homeassistant_custom_component.test_util.aiohttp import (
        AiohttpClientMocker,
    )

# Import the integration before pytest-homeassistant-custom-component imports
# its own custom_components package, so Home Assistant can find it.
importlib.import_module("custom_components.apple_music")

SONOS_PLAYER = "media_player.keuken"
GROUPED_PLAYER = "media_player.woonkamer"
OTHER_PLAYER = "media_player.google_home"

ALBUM_ID = "1122782080"
ARTIST_ID = "270954369"
SONG_ID = "1122782283"

QUEUE_LENGTH = 5
CURRENT_TRACK = 3


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(
    enable_custom_integrations: None,  # pylint: disable=unused-argument
) -> None:
    """Enable custom integrations."""


@pytest.fixture(autouse=True)
async def setup_core(hass: HomeAssistant) -> None:
    """Set up Home Assistant's core integration, which Assist needs."""
    assert await async_setup_component(hass, "homeassistant", {})


@pytest.fixture
def mock_catalog(aioclient_mock: AiohttpClientMocker) -> AiohttpClientMocker:
    """Answer catalog requests with recorded Apple Music responses."""
    for entity, fixture in (
        ("song", "search_song.json"),
        ("album", "search_album.json"),
        ("musicArtist", "search_artist.json"),
    ):
        aioclient_mock.get(f"{SEARCH_URL}?entity={entity}", json=load_json(fixture))
    for item_id, entity, fixture in (
        (ALBUM_ID, "song", "album_songs.json"),
        (ARTIST_ID, "song", "artist_songs.json"),
        (ARTIST_ID, "album", "artist_albums.json"),
    ):
        aioclient_mock.get(
            f"{LOOKUP_URL}?id={item_id}&entity={entity}", json=load_json(fixture)
        )
    aioclient_mock.get(f"{LOOKUP_URL}?id={SONG_ID}", json=load_json("search_song.json"))
    aioclient_mock.get(
        CHARTS_URL.format(storefront="be", limit=50, feed="songs"),
        json=load_json("chart_songs.json"),
    )
    aioclient_mock.get(
        CHARTS_URL.format(storefront="be", limit=50, feed="albums"), status=502
    )
    return aioclient_mock


@pytest.fixture
def config_entry() -> MockConfigEntry:
    """Return an Apple Music config entry for Belgium."""
    return MockConfigEntry(
        domain=DOMAIN, title="Apple Music (BE)", data={CONF_STOREFRONT: "be"}
    )


@pytest.fixture
async def setup_integration(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_catalog: AiohttpClientMocker,  # noqa: ARG001 # pylint: disable=unused-argument
) -> MockConfigEntry:
    """Set up the Apple Music integration."""
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return config_entry


@pytest.fixture
def soco() -> MagicMock:
    """Return the SoCo instance of the Sonos speaker, with a queue of 5 tracks."""
    soco = MagicMock()
    soco.uid = "RINCON_1"
    soco.contentDirectory.Browse.return_value = {
        "Result": load_text("sonos_favorites.xml")
    }
    soco.get_current_track_info.return_value = {"playlist_position": str(CURRENT_TRACK)}
    queue_length = QUEUE_LENGTH

    def add_uri_to_queue(args: list[tuple[str, Any]]) -> dict[str, str]:
        """Add a song, or ten tracks for an album or playlist."""
        nonlocal queue_length
        request = dict(args)
        added = 1 if "song%3a" in request["EnqueuedURI"] else 10
        first = request["DesiredFirstTrackNumberEnqueued"] or queue_length + 1
        queue_length += added
        return {
            "FirstTrackNumberEnqueued": str(first),
            "NumTracksAdded": str(added),
            "NewQueueLength": str(queue_length),
        }

    soco.avTransport.AddURIToQueue.side_effect = add_uri_to_queue
    return soco


@pytest.fixture
def players(hass: HomeAssistant, soco: MagicMock) -> Generator[None]:
    """Set up two grouped Sonos speakers and a speaker of another brand."""
    registry = er.async_get(hass)
    for unique_id, object_id in (("RINCON_1", "keuken"), ("RINCON_2", "woonkamer")):
        registry.async_get_or_create(
            "media_player",
            "sonos",
            unique_id,
            suggested_object_id=object_id,
            original_name=object_id.capitalize(),
        )
    registry.async_get_or_create(
        "media_player", "cast", "cast-1", suggested_object_id="google_home"
    )

    # The Sonos integration maps its entities to speakers in its runtime data.
    keuken = SimpleNamespace(soco=soco, coordinator=None)
    woonkamer = SimpleNamespace(soco=MagicMock(), coordinator=keuken)
    sonos_entry = MockConfigEntry(domain="sonos", state=ConfigEntryState.LOADED)
    sonos_entry.add_to_hass(hass)
    sonos_entry.runtime_data = SimpleNamespace(
        unique_id_speaker_mappings={"RINCON_1": keuken, "RINCON_2": woonkamer}
    )
    yield
    # Keep Home Assistant from unloading it with the real Sonos integration.
    sonos_entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


@pytest.fixture
async def voice(
    hass: HomeAssistant,
    players: None,  # noqa: ARG001 # pylint: disable=unused-argument
    config_entry: MockConfigEntry,
    mock_catalog: AiohttpClientMocker,  # noqa: ARG001 # pylint: disable=unused-argument
) -> ar.AreaEntry:
    """Expose the Sonos speakers to Assist and set up Apple Music.

    The woonkamer speaker stands in the area Leefruimte, also called Living.
    """
    area = ar.async_get(hass).async_create("Leefruimte", aliases={"Living"})
    er.async_get(hass).async_update_entity(GROUPED_PLAYER, area_id=area.id)
    for entity_id in (SONOS_PLAYER, GROUPED_PLAYER):
        async_expose_entity(hass, "conversation", entity_id, should_expose=True)
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return area


@pytest.fixture
def music_assistant(hass: HomeAssistant) -> Generator[list[ServiceCall]]:
    """Set up Music Assistant, whose search finds Apple Music and Spotify playlists.

    Return the searches it gets.
    """
    entry = MockConfigEntry(
        domain="music_assistant", entry_id="mass", state=ConfigEntryState.LOADED
    )
    entry.add_to_hass(hass)
    searches: list[ServiceCall] = []

    async def search(call: ServiceCall) -> ServiceResponse:
        searches.append(call)
        response: ServiceResponse = load_json("music_assistant_search.json")
        return response

    hass.services.async_register(
        "music_assistant", "search", search, supports_response=SupportsResponse.ONLY
    )
    yield searches
    # Keep Home Assistant from unloading it with the real Music Assistant integration.
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


def _mass_track(
    name: str, item_id: str, domain: str = "apple_music"
) -> SimpleNamespace:
    """Return a track like the Music Assistant client returns it."""
    return SimpleNamespace(
        name=name,
        artists=[SimpleNamespace(name="Angèle")],
        album=SimpleNamespace(name="Brol"),
        provider_mappings=[
            SimpleNamespace(provider_domain=domain, item_id=item_id, available=True)
        ],
    )


MASS_SIMILAR = [
    _mass_track("Balance ton quoi", "1438000001"),
    _mass_track("In a library only", "i.EYVbPO4"),
    _mass_track("Spotify only", "1438000002", domain="spotify"),
]


@pytest.fixture
def music_assistant_radio(
    hass: HomeAssistant,
    music_assistant: list[ServiceCall],  # noqa: ARG001 # pylint: disable=unused-argument
) -> MagicMock:
    """Give Music Assistant songs that are similar to any other.

    Return its client.
    """
    mass = MagicMock()
    mass.music.similar_tracks = AsyncMock(return_value=MASS_SIMILAR)
    entry = hass.config_entries.async_get_entry("mass")
    assert entry is not None
    entry.runtime_data = SimpleNamespace(mass=mass)
    return mass


def _mass_playlist(
    name: str, *mappings: tuple[str, str], available: bool = True
) -> SimpleNamespace:
    """Return a playlist like the Music Assistant client returns it."""
    return SimpleNamespace(
        name=name,
        image=f"https://is1-ssl.mzstatic.com/image/thumb/{name}/300x300bb.jpg",
        provider_mappings=[
            SimpleNamespace(
                provider_domain=domain, item_id=item_id, available=available
            )
            for domain, item_id in mappings
        ],
    )


MASS_FAVORITES = [
    # Also a Sonos favorite: it shows once.
    _mass_playlist("Current account playlist", ("apple_music", "pl.bbb")),
    _mass_playlist("Zondagochtend", ("apple_music", "pl.zondag")),
    _mass_playlist("Spotify only", ("spotify", "37i9dQZF1DX0XUsuxWHRQd")),
    _mass_playlist("Mijn mix", ("spotify", "abc"), ("apple_music", "p.MijnMix1")),
    _mass_playlist("Gone", ("apple_music", "pl.gone"), available=False),
    _mass_playlist("Feest", ("apple_music", "pl.feest")),
]


@pytest.fixture
def music_assistant_favorites(
    hass: HomeAssistant,
    music_assistant: list[ServiceCall],  # noqa: ARG001 # pylint: disable=unused-argument
) -> Generator[MagicMock]:
    """Give Music Assistant favorite playlists, two at a time.

    Return its client.
    """
    mass = MagicMock()

    async def get_library_playlists(**kwargs: Any) -> list[SimpleNamespace]:
        offset = kwargs["offset"]
        return MASS_FAVORITES[offset : offset + kwargs["limit"]]

    mass.music.get_library_playlists = AsyncMock(side_effect=get_library_playlists)
    mass.get_media_item_image_url.side_effect = lambda item: item.image
    entry = hass.config_entries.async_get_entry("mass")
    assert entry is not None
    entry.runtime_data = SimpleNamespace(mass=mass)
    with patch("custom_components.apple_music.music_assistant.LIBRARY_PAGE", 2):
        yield mass


def _mass_album(name: str, *mappings: tuple[str, str]) -> SimpleNamespace:
    """Return an album like the Music Assistant client returns it."""
    album = _mass_playlist(name, *mappings)
    album.artists = [SimpleNamespace(name="Coldplay")]
    return album


MASS_FAVORITE_ALBUMS = [
    _mass_album("Parachutes", ("apple_music", "1122782080")),
    _mass_album("Spotify only", ("spotify", "6ZG5lRT77aJ3btmArcykra")),
    _mass_album("In a library only", ("apple_music", "l.0EMR6fV")),
]


@pytest.fixture
def music_assistant_albums(
    hass: HomeAssistant,
    music_assistant: list[ServiceCall],  # noqa: ARG001 # pylint: disable=unused-argument
) -> MagicMock:
    """Give Music Assistant favorite albums.

    Return its client.
    """
    mass = MagicMock()
    mass.music.get_library_albums = AsyncMock(return_value=MASS_FAVORITE_ALBUMS)
    mass.get_media_item_image_url.side_effect = lambda item: item.image
    entry = hass.config_entries.async_get_entry("mass")
    assert entry is not None
    entry.runtime_data = SimpleNamespace(mass=mass)
    return mass


def _mass_song(name: str, *mappings: tuple[str, str]) -> SimpleNamespace:
    """Return a track like the Music Assistant client returns it."""
    song = _mass_album(name, *mappings)
    song.album = SimpleNamespace(name="Parachutes")
    return song


MASS_FAVORITE_SONGS = [
    _mass_song("Yellow", ("apple_music", "1122782084")),
    _mass_song("Spotify only", ("spotify", "6ZG5lRT77aJ3btmArcykra")),
]


@pytest.fixture
def music_assistant_songs(
    hass: HomeAssistant,
    music_assistant: list[ServiceCall],  # noqa: ARG001 # pylint: disable=unused-argument
) -> MagicMock:
    """Give Music Assistant favorite songs.

    Return its client.
    """
    mass = MagicMock()
    mass.music.get_library_tracks = AsyncMock(return_value=MASS_FAVORITE_SONGS)
    mass.get_media_item_image_url.side_effect = lambda item: item.image
    entry = hass.config_entries.async_get_entry("mass")
    assert entry is not None
    entry.runtime_data = SimpleNamespace(mass=mass)
    return mass


@pytest.fixture
def music_assistant_recent(
    hass: HomeAssistant,
    music_assistant: list[ServiceCall],  # noqa: ARG001 # pylint: disable=unused-argument
) -> MagicMock:
    """Give Music Assistant a play history of references to provider items.

    Return its client.
    """
    mass = MagicMock()
    songs = [
        SimpleNamespace(
            name="Yellow",
            uri="apple_music--wHd9x2h6://track/1122782084",
            image=None,
            artists=[SimpleNamespace(name="Coldplay")],
            album=SimpleNamespace(name="Parachutes"),
        ),
        SimpleNamespace(
            name="Not on Apple Music",
            uri="spotify://track/6ZG5lRT77aJ3btmArcykra",
            image=None,
        ),
    ]
    albums = [
        SimpleNamespace(
            name="Parachutes",
            uri="apple_music--wHd9x2h6://album/1122782080",
            image="https://is1-ssl.mzstatic.com/image/thumb/Parachutes/600x600bb.jpg",
        ),
        SimpleNamespace(name="Duplicate", uri="apple_music://album/1122782080"),
    ]

    async def recently_played(**kwargs: Any) -> list[SimpleNamespace]:
        return songs if kwargs["media_types"] == ["track"] else albums

    mass.music.recently_played = AsyncMock(side_effect=recently_played)
    mass.get_media_item_image_url.side_effect = lambda item: getattr(
        item, "image", None
    )
    entry = hass.config_entries.async_get_entry("mass")
    assert entry is not None
    entry.runtime_data = SimpleNamespace(mass=mass)
    return mass


@pytest.fixture
def music_assistant_track(
    hass: HomeAssistant,
    music_assistant: list[ServiceCall],  # noqa: ARG001 # pylint: disable=unused-argument
) -> MagicMock:
    """Give Music Assistant a track that is a favorite in its library.

    Return its client.
    """
    mass = MagicMock()
    mass.music.get_track = AsyncMock(
        return_value=SimpleNamespace(item_id="42", favorite=True)
    )
    mass.music.add_item_to_favorites = AsyncMock()
    mass.music.remove_item_from_favorites = AsyncMock()
    entry = hass.config_entries.async_get_entry("mass")
    assert entry is not None
    entry.runtime_data = SimpleNamespace(mass=mass)
    return mass
