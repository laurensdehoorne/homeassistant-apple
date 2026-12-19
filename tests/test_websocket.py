"""Tests for the WebSocket commands of the Apple Music card."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError

from custom_components.apple_music.const import SEARCH_URL

from .conftest import ALBUM_ID, ARTIST_ID, OTHER_PLAYER, SONOS_PLAYER

if TYPE_CHECKING:
    from unittest.mock import MagicMock

    from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse
    from pytest_homeassistant_custom_component.common import MockConfigEntry
    from pytest_homeassistant_custom_component.test_util.aiohttp import (
        AiohttpClientMocker,
    )
    from pytest_homeassistant_custom_component.typing import WebSocketGenerator

pytestmark = pytest.mark.usefixtures("setup_integration")


async def _send(hass_ws_client: WebSocketGenerator, **message: Any) -> Any:
    """Send a command and return the response."""
    client = await hass_ws_client()
    await client.send_json_auto_id(message)
    return await client.receive_json()


def _names(items: list[dict[str, Any]]) -> list[str]:
    """Return the names of catalog items."""
    return [item["name"] for item in items]


async def test_charts(hass_ws_client: WebSocketGenerator) -> None:
    """Test the card gets the most played songs."""
    response = await _send(hass_ws_client, type="apple_music/charts", media_type="song")

    assert response["success"]
    assert response["result"]["items"][0] == {
        "media_type": "song",
        "id": "6822497774",
        "name": "Housewife",
        "artist": "Tate McRae",
        "album": None,
        "url": "https://music.apple.com/be/song/-/6822497774",
        "media_content_id": "media-source://apple_music/song/6822497774",
        "artwork_url": response["result"]["items"][0]["artwork_url"],
    }


async def test_charts_of_playlists(hass_ws_client: WebSocketGenerator) -> None:
    """Test there is no chart of playlists, Sonos plays those by link only."""
    response = await _send(
        hass_ws_client, type="apple_music/charts", media_type="playlist"
    )

    assert response["error"]["code"] == "invalid_format"


async def test_album(hass_ws_client: WebSocketGenerator) -> None:
    """Test the card gets the songs on an album."""
    response = await _send(hass_ws_client, type="apple_music/album", album_id=ALBUM_ID)

    assert _names(response["result"]["songs"]) == [
        "Don't Panic",
        "Shiver",
        "Spies",
        "Sparks",
    ]


async def test_artist(hass_ws_client: WebSocketGenerator) -> None:
    """Test the card gets the top songs and the albums of an artist."""
    response = await _send(
        hass_ws_client, type="apple_music/artist", artist_id=ARTIST_ID
    )

    assert _names(response["result"]["songs"])[0] == "Santé"
    assert _names(response["result"]["albums"]) == ["Racine carrée", "Cheese"]


async def test_search(hass_ws_client: WebSocketGenerator) -> None:
    """Test the card searches songs, albums and artists at once."""
    response = await _send(hass_ws_client, type="apple_music/search", query="x")

    assert {group: _names(items) for group, items in response["result"].items()} == {
        "songs": ["Yellow", "Yellow (Live)"],
        "albums": ["Parachutes"],
        "artists": ["Stromae"],
        "playlists": [],
    }


async def test_search_music_assistant(
    hass_ws_client: WebSocketGenerator, music_assistant: list[ServiceCall]
) -> None:
    """Test Music Assistant finds the Apple Music playlists of a search."""
    response = await _send(hass_ws_client, type="apple_music/search", query="dinner")

    assert music_assistant[0].data == {
        "config_entry_id": "mass",
        "name": "dinner",
        "media_type": ["playlist"],
        "limit": 12,
    }
    playlists = response["result"]["playlists"]
    assert _names(playlists) == ["Dinnerparty essentials", "Pianobar"]
    assert playlists[0] == {
        "media_type": "playlist",
        "id": "pl.6a236667fbc046a49b48ea9cf4e8b639",
        "name": "Dinnerparty essentials",
        "artist": None,
        "album": None,
        "url": "https://music.apple.com/be/playlist/-/pl.6a236667fbc046a49b48ea9cf4e8b639",
        "media_content_id": (
            "media-source://apple_music/playlist/pl.6a236667fbc046a49b48ea9cf4e8b639"
        ),
        "artwork_url": (
            "https://is1-ssl.mzstatic.com/image/thumb/Features/v4/b0/ae/09/"
            "ae4d8ced.png/600x600SC.DN02.jpg?l=nl-NL"
        ),
    }
    assert playlists[1]["artwork_url"] is None


async def test_search_music_assistant_failed(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    music_assistant: list[ServiceCall],  # noqa: ARG001 # pylint: disable=unused-argument
) -> None:
    """Test a search still finds songs when Music Assistant fails."""

    async def search(_call: ServiceCall) -> ServiceResponse:
        message = "Music Assistant is not connected"
        raise HomeAssistantError(message)

    hass.services.async_register(
        "music_assistant", "search", search, supports_response=SupportsResponse.ONLY
    )

    response = await _send(hass_ws_client, type="apple_music/search", query="x")

    assert response["result"]["playlists"] == []
    assert _names(response["result"]["songs"]) == ["Yellow", "Yellow (Live)"]


async def test_request_failed(
    hass_ws_client: WebSocketGenerator, mock_catalog: AiohttpClientMocker
) -> None:
    """Test an error is sent when Apple Music cannot be reached."""
    mock_catalog.clear_requests()
    mock_catalog.get(SEARCH_URL, status=503)

    response = await _send(hass_ws_client, type="apple_music/search", query="x")

    assert response["error"]["code"] == "request_failed"


async def test_not_loaded(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    setup_integration: MockConfigEntry,
) -> None:
    """Test an error is sent when Apple Music is not set up."""
    await hass.config_entries.async_unload(setup_integration.entry_id)

    response = await _send(hass_ws_client, type="apple_music/album", album_id="1")

    assert response["error"]["code"] == "not_loaded"


@pytest.mark.usefixtures("players")
async def test_playlists(hass_ws_client: WebSocketGenerator) -> None:
    """Test the card gets the Apple Music playlists in the Sonos favorites."""
    response = await _send(
        hass_ws_client, type="apple_music/playlists", entity_id=SONOS_PLAYER
    )

    assert _names(response["result"]["items"]) == [
        "Old account playlist",
        "Current account playlist",
        "Older account playlist",
    ]
    assert response["result"]["items"][1]["url"] == (
        "https://music.apple.com/be/playlist/-/pl.bbb"
    )


@pytest.mark.usefixtures("players")
async def test_playlists_music_assistant(
    hass_ws_client: WebSocketGenerator, music_assistant_favorites: MagicMock
) -> None:
    """Test the card gets all Apple Music favorites of Music Assistant too."""
    response = await _send(
        hass_ws_client, type="apple_music/playlists", entity_id=SONOS_PLAYER
    )

    items = response["result"]["items"]
    assert _names(items) == [
        "Old account playlist",
        "Current account playlist",
        "Older account playlist",
        "Zondagochtend",
        "Mijn mix",
        "Feest",
    ]
    assert items[4]["url"] == "https://music.apple.com/library/playlist/p.MijnMix1"
    assert items[3]["artwork_url"] == (
        "https://is1-ssl.mzstatic.com/image/thumb/Zondagochtend/600x600bb.jpg"
    )
    # Every page of favorites, two at a time.
    calls = music_assistant_favorites.music.get_library_playlists.call_args_list
    assert [call.kwargs["offset"] for call in calls] == [0, 2, 4, 6]
    assert all(call.kwargs["favorite"] for call in calls)


@pytest.mark.usefixtures("players")
async def test_playlists_music_assistant_failed(
    hass_ws_client: WebSocketGenerator, music_assistant_favorites: MagicMock
) -> None:
    """Test the Sonos favorites still show when Music Assistant fails."""
    music_assistant_favorites.music.get_library_playlists.side_effect = ConnectionError(
        "Music Assistant is not connected"
    )

    response = await _send(
        hass_ws_client, type="apple_music/playlists", entity_id=SONOS_PLAYER
    )

    assert len(response["result"]["items"]) == 3


@pytest.mark.usefixtures("players")
async def test_playlists_of_other_speaker(hass_ws_client: WebSocketGenerator) -> None:
    """Test only Sonos speakers have playlists."""
    response = await _send(
        hass_ws_client, type="apple_music/playlists", entity_id=OTHER_PLAYER
    )

    assert response["error"]["code"] == "not_sonos"


@pytest.mark.usefixtures("players")
async def test_playlists_sonos_error(
    hass_ws_client: WebSocketGenerator, soco: MagicMock
) -> None:
    """Test an error is sent when the Sonos speaker cannot be reached."""
    soco.contentDirectory.Browse.side_effect = OSError("No route to host")

    response = await _send(
        hass_ws_client, type="apple_music/playlists", entity_id=SONOS_PLAYER
    )

    assert response["error"]["code"] == "sonos_error"


async def test_favorite_albums(
    hass_ws_client: WebSocketGenerator, music_assistant_albums: MagicMock
) -> None:
    """Test the card gets the favorite albums of Music Assistant Sonos can play."""
    response = await _send(hass_ws_client, type="apple_music/favorite_albums")

    assert response["result"]["items"] == [
        {
            "media_type": "album",
            "id": "1122782080",
            "name": "Parachutes",
            "artist": "Coldplay",
            "album": None,
            "url": "https://music.apple.com/be/album/-/1122782080",
            "media_content_id": "media-source://apple_music/album/1122782080",
            "artwork_url": (
                "https://is1-ssl.mzstatic.com/image/thumb/Parachutes/600x600bb.jpg"
            ),
        }
    ]
    call = music_assistant_albums.music.get_library_albums.call_args
    assert call.kwargs["favorite"]


async def test_favorite_albums_without_music_assistant(
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Test there are no favorite albums without Music Assistant."""
    response = await _send(hass_ws_client, type="apple_music/favorite_albums")

    assert response["result"] == {"items": []}


async def test_favorite_albums_not_loaded(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    setup_integration: MockConfigEntry,
) -> None:
    """Test an error is sent when Apple Music is not set up."""
    await hass.config_entries.async_unload(setup_integration.entry_id)

    response = await _send(hass_ws_client, type="apple_music/favorite_albums")

    assert not response["success"]


async def test_favorite_songs(
    hass_ws_client: WebSocketGenerator, music_assistant_songs: MagicMock
) -> None:
    """Test the card gets the favorite songs of Music Assistant Sonos can play."""
    response = await _send(hass_ws_client, type="apple_music/favorite_songs")

    assert response["result"]["items"] == [
        {
            "media_type": "song",
            "id": "1122782084",
            "name": "Yellow",
            "artist": "Coldplay",
            "album": "Parachutes",
            "url": "https://music.apple.com/be/song/-/1122782084",
            "media_content_id": "media-source://apple_music/song/1122782084",
            "artwork_url": (
                "https://is1-ssl.mzstatic.com/image/thumb/Yellow/600x600bb.jpg"
            ),
        }
    ]
    call = music_assistant_songs.music.get_library_tracks.call_args
    assert call.kwargs["favorite"]


async def test_favorite_songs_without_music_assistant(
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Test there are no favorite songs without Music Assistant."""
    response = await _send(hass_ws_client, type="apple_music/favorite_songs")

    assert response["result"] == {"items": []}


async def test_recent(
    hass_ws_client: WebSocketGenerator, music_assistant_recent: MagicMock
) -> None:
    """Test the card gets the Apple Music songs and albums played last."""
    response = await _send(hass_ws_client, type="apple_music/recent")

    songs = response["result"]["songs"]
    assert [(song["id"], song["name"], song["album"]) for song in songs] == [
        ("1122782084", "Yellow", "Parachutes")
    ]
    albums = response["result"]["albums"]
    assert [(album["id"], album["artist"]) for album in albums] == [
        ("1122782080", None)
    ]
    assert albums[0]["artwork_url"].endswith("/600x600bb.jpg")
    assert music_assistant_recent.music.recently_played.call_count == 2


async def test_recent_without_music_assistant(
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Test there is no history without Music Assistant."""
    response = await _send(hass_ws_client, type="apple_music/recent")

    assert response["result"] == {"songs": [], "albums": []}


async def test_recent_music_assistant_fails(
    hass_ws_client: WebSocketGenerator, music_assistant_recent: MagicMock
) -> None:
    """Test the card works when Music Assistant cannot give its history."""
    music_assistant_recent.music.recently_played.side_effect = ConnectionError(
        "Music Assistant is not connected"
    )

    response = await _send(hass_ws_client, type="apple_music/recent")

    assert response["result"] == {"songs": [], "albums": []}


async def test_is_favorite(
    hass_ws_client: WebSocketGenerator, music_assistant_track: MagicMock
) -> None:
    """Test the card learns a song is a favorite in Music Assistant."""
    response = await _send(
        hass_ws_client, type="apple_music/is_favorite", song_id="1122782084"
    )

    assert response["result"] == {"favorite": True}
    music_assistant_track.music.get_track.assert_awaited_once_with(
        "1122782084", "apple_music"
    )


async def test_is_favorite_unknown(
    hass_ws_client: WebSocketGenerator, music_assistant_track: MagicMock
) -> None:
    """Test there is no answer when Music Assistant cannot find the song."""
    music_assistant_track.music.get_track.side_effect = ConnectionError("Gone")

    response = await _send(
        hass_ws_client, type="apple_music/is_favorite", song_id="1122782084"
    )

    assert response["result"] == {"favorite": None}


async def test_is_favorite_without_music_assistant(
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Test there is no heart without Music Assistant."""
    response = await _send(
        hass_ws_client, type="apple_music/is_favorite", song_id="1122782084"
    )

    assert response["result"] == {"favorite": None}


async def test_set_favorite(
    hass_ws_client: WebSocketGenerator, music_assistant_track: MagicMock
) -> None:
    """Test a song becomes a favorite in Music Assistant."""
    response = await _send(
        hass_ws_client,
        type="apple_music/set_favorite",
        song_id="1122782084",
        favorite=True,
    )

    assert response["result"] == {"favorite": True}
    music_assistant_track.music.add_item_to_favorites.assert_awaited_once_with(
        "apple_music://track/1122782084"
    )


async def test_unset_favorite(
    hass_ws_client: WebSocketGenerator, music_assistant_track: MagicMock
) -> None:
    """Test a song is taken out of the favorites by its id in the library."""
    response = await _send(
        hass_ws_client,
        type="apple_music/set_favorite",
        song_id="1122782084",
        favorite=False,
    )

    assert response["result"] == {"favorite": False}
    music_assistant_track.music.remove_item_from_favorites.assert_awaited_once_with(
        "track", "42"
    )


async def test_set_favorite_fails(
    hass_ws_client: WebSocketGenerator, music_assistant_track: MagicMock
) -> None:
    """Test the card gets an error when Music Assistant refuses the favorite."""
    music_assistant_track.music.add_item_to_favorites.side_effect = ConnectionError(
        "Gone"
    )

    response = await _send(
        hass_ws_client,
        type="apple_music/set_favorite",
        song_id="1122782084",
        favorite=True,
    )

    assert response["error"]["code"] == "music_assistant_error"


async def test_set_favorite_without_music_assistant(
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Test a favorite cannot be set without Music Assistant."""
    response = await _send(
        hass_ws_client,
        type="apple_music/set_favorite",
        song_id="1122782084",
        favorite=True,
    )

    assert response["error"]["code"] == "music_assistant_error"
