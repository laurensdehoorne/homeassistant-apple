"""Tests for playing Apple Music on Sonos speakers by voice."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest
from homeassistant.components import conversation
from homeassistant.components.homeassistant.exposed_entities import (
    async_expose_entity,
)
from homeassistant.core import Context
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    async_fire_time_changed,
    async_mock_service,
)

from custom_components.apple_music.const import SEARCH_URL
from custom_components.apple_music.voice import async_get_targets

from .conftest import GROUPED_PLAYER, SONOS_PLAYER

if TYPE_CHECKING:
    from unittest.mock import MagicMock

    from homeassistant.core import HomeAssistant, ServiceCall
    from pytest_homeassistant_custom_component.common import MockConfigEntry
    from pytest_homeassistant_custom_component.test_util.aiohttp import (
        AiohttpClientMocker,
    )

SANTE = "x-sonos-http:song%3a1589216089.mp4?sid=204&flags=8232&sn=28"
YELLOW = "x-sonos-http:song%3a1122782283.mp4?sid=204&flags=8232&sn=28"
PARACHUTES = "x-rincon-cpcontainer:1004206calbum%3a1122782080?sid=204&flags=8300&sn=28"
CURRENT_PLAYLIST = (
    "x-rincon-cpcontainer:1006206cplaylist%3apl.bbb?sid=204&flags=8300&sn=28"
)
DINNERPARTY = (
    "x-rincon-cpcontainer:1006206cplaylist%3apl.6a236667fbc046a49b48ea9cf4e8b639"
    "?sid=204&flags=8300&sn=28"
)
PIANOBAR = (
    "x-rincon-cpcontainer:1006206cplaylist%3apl.fc0d9d21c13c46149110dfd8dd844896"
    "?sid=204&flags=8300&sn=28"
)


async def _settle(hass: HomeAssistant) -> None:
    """Let the voice commands follow a change of speakers or areas."""
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=2))
    await hass.async_block_till_done()


async def _say(hass: HomeAssistant, text: str, language: str = "nl") -> str:
    """Say a sentence to Assist and return its answer."""
    result = await conversation.async_converse(
        hass, text, None, Context(), language=language
    )
    speech: str = result.response.speech["plain"]["speech"]
    return speech


def _queued(soco: MagicMock) -> list[str]:
    """Return the URIs added to the Sonos queue."""
    return [
        dict(args[0])["EnqueuedURI"]
        for args, _ in soco.avTransport.AddURIToQueue.call_args_list
    ]


@pytest.mark.usefixtures("voice")
def test_targets(hass: HomeAssistant) -> None:
    """Test the speakers are called by their own names and their area's names."""
    targets = async_get_targets(hass, "conversation")

    assert [(t.name, t.area, t.entity_ids, t.names) for t in targets] == [
        ("Keuken", False, (SONOS_PLAYER,), ("Keuken",)),
        ("Leefruimte", True, (GROUPED_PLAYER,), ("Leefruimte", "Living")),
        ("Woonkamer", False, (GROUPED_PLAYER,), ("Woonkamer",)),
    ]


@pytest.mark.usefixtures("voice")
@pytest.mark.parametrize(
    ("sentence", "answer", "first"),
    [
        (
            "speel Stromae op de keuken",
            "Ik speel nummers van Stromae op Keuken.",
            SANTE,
        ),
        (
            "speel parachutes in de leefruimte",
            "Ik speel Parachutes van Coldplay in Leefruimte.",
            PARACHUTES,
        ),
        (
            "speel yellow van coldplay in living",
            "Ik speel Yellow van Coldplay in Leefruimte.",
            YELLOW,
        ),
        (
            "speel het nummer yellow af op keuken",
            "Ik speel Yellow van Coldplay op Keuken.",
            YELLOW,
        ),
        (
            "speel de afspeellijst current account op keuken",
            "Ik speel de afspeellijst Current account playlist op Keuken.",
            CURRENT_PLAYLIST,
        ),
        (
            "speel muziek van stromae in de leefruimte af",
            "Ik speel nummers van Stromae in Leefruimte.",
            SANTE,
        ),
    ],
)
async def test_play(
    hass: HomeAssistant, soco: MagicMock, sentence: str, answer: str, first: str
) -> None:
    """Test a sentence plays the best match, replacing the queue."""
    assert await _say(hass, sentence) == answer

    soco.clear_queue.assert_called_once()
    assert _queued(soco)[0] == first
    soco.play_from_queue.assert_called_once_with(0)


@pytest.mark.usefixtures("voice", "music_assistant")
@pytest.mark.parametrize(
    ("sentence", "answer", "first"),
    [
        (
            "speel de afspeellijst pianobar op keuken",
            "Ik speel de afspeellijst Pianobar op Keuken.",
            PIANOBAR,
        ),
        (
            "speel de afspeellijst dinner op keuken",
            "Ik speel de afspeellijst Dinnerparty essentials op Keuken.",
            DINNERPARTY,
        ),
        # No name has it: Apple's best match plays.
        (
            "speel de afspeellijst etentje op keuken",
            "Ik speel de afspeellijst Dinnerparty essentials op Keuken.",
            DINNERPARTY,
        ),
    ],
)
async def test_play_playlist_music_assistant(
    hass: HomeAssistant, soco: MagicMock, sentence: str, answer: str, first: str
) -> None:
    """Test Music Assistant finds the playlists that are no Sonos favorite."""
    assert await _say(hass, sentence) == answer

    assert _queued(soco) == [first]


@pytest.mark.usefixtures("voice", "music_assistant_favorites")
@pytest.mark.parametrize(
    ("sentence", "answer", "first"),
    [
        (
            "speel de afspeellijst zondagochtend op keuken",
            "Ik speel de afspeellijst Zondagochtend op Keuken.",
            "x-rincon-cpcontainer:1006206cplaylist%3apl.zondag?sid=204&flags=8300&sn=28",
        ),
        (
            "speel mijn mix op keuken",
            "Ik speel de afspeellijst Mijn mix op Keuken.",
            (
                "x-rincon-cpcontainer:1006206clibraryplaylist%3ap.MijnMix1"
                "?sid=204&flags=8300&sn=28"
            ),
        ),
    ],
)
async def test_play_favorite_music_assistant(
    hass: HomeAssistant, soco: MagicMock, sentence: str, answer: str, first: str
) -> None:
    """Test the favorite playlists of Music Assistant play by name.

    Its search would find other playlists.
    """
    assert await _say(hass, sentence) == answer

    assert _queued(soco) == [first]


@pytest.mark.usefixtures("voice")
@pytest.mark.parametrize(
    "sentence",
    ["speel stromae op de keuken", "speel de afspeellijst current account op keuken"],
)
async def test_play_without_music_assistant(
    hass: HomeAssistant, music_assistant: list[ServiceCall], sentence: str
) -> None:
    """Test Music Assistant is only asked for a playlist that is no Sonos favorite."""
    assert (await _say(hass, sentence)).startswith("Ik speel")

    assert not music_assistant


@pytest.mark.usefixtures("voice")
@pytest.mark.parametrize(
    ("sentence", "answer"),
    [
        ("speel stromae radio op keuken", "Ik speel de radio van Stromae op Keuken."),
        (
            "speel de radio van stromae in de keuken af",
            "Ik speel de radio van Stromae op Keuken.",
        ),
    ],
)
async def test_play_artist_radio(
    hass: HomeAssistant,
    soco: MagicMock,
    music_assistant_radio: list[ServiceCall],
    sentence: str,
    answer: str,
) -> None:
    """Test asking for the radio of an artist plays its station in Music Assistant."""
    assert await _say(hass, sentence) == answer

    assert [call.data["entity_id"] for call in music_assistant_radio] == [
        ["media_player.keuken_ma"]
    ]
    assert music_assistant_radio[0].data["media_id"] == "apple_music://artist/270954369"
    soco.clear_queue.assert_not_called()


@pytest.mark.usefixtures("voice")
async def test_play_artist_radio_in_english(
    hass: HomeAssistant, music_assistant_radio: list[ServiceCall]
) -> None:
    """Test the English sentence and answer for the radio of an artist."""
    answer = await _say(hass, "play stromae radio on keuken", language="en")

    assert answer == "Playing Stromae radio on Keuken."
    assert len(music_assistant_radio) == 1


@pytest.mark.usefixtures("voice")
async def test_radio_without_music_assistant(
    hass: HomeAssistant, soco: MagicMock
) -> None:
    """Test without Music Assistant "Stromae radio" plays like before."""
    assert (await _say(hass, "speel stromae radio op keuken")).startswith("Ik speel")

    soco.clear_queue.assert_called_once()


@pytest.mark.usefixtures("voice", "music_assistant_radio")
async def test_radio_playlist_wins(hass: HomeAssistant, soco: MagicMock) -> None:
    """Test a playlist with the name of a station plays the playlist."""
    soco.contentDirectory.Browse.return_value = {
        "Result": soco.contentDirectory.Browse.return_value["Result"].replace(
            "Current account playlist", "Current account radio"
        )
    }

    answer = await _say(hass, "speel current account radio op keuken")

    assert answer == "Ik speel de afspeellijst Current account radio op Keuken."
    assert _queued(soco) == [CURRENT_PLAYLIST]


@pytest.mark.usefixtures("voice")
async def test_play_in_english(hass: HomeAssistant, soco: MagicMock) -> None:
    """Test the English sentences and answers."""
    answer = await _say(hass, "play stromae on the keuken", language="en")

    assert answer == "Playing songs by Stromae on Keuken."
    assert _queued(soco)[0] == SANTE


@pytest.mark.usefixtures("voice")
async def test_nothing_found(
    hass: HomeAssistant, soco: MagicMock, mock_catalog: AiohttpClientMocker
) -> None:
    """Test Assist says so when Apple Music has nothing."""
    mock_catalog.clear_requests()
    mock_catalog.get(SEARCH_URL, json={"resultCount": 0, "results": []})

    answer = await _say(hass, "speel qwxz in de keuken")

    assert answer == "Ik vond niets op Apple Music voor qwxz."
    soco.clear_queue.assert_not_called()


@pytest.mark.usefixtures("voice")
async def test_sonos_error(hass: HomeAssistant, soco: MagicMock) -> None:
    """Test Assist says so when the speaker cannot play."""
    soco.avTransport.AddURIToQueue.side_effect = OSError("UPnP Error 800")

    answer = await _say(hass, "speel stromae in de keuken")

    assert answer.startswith("Dat lukte niet: ")


@pytest.mark.usefixtures("voice")
async def test_hidden_speaker(hass: HomeAssistant, soco: MagicMock) -> None:
    """Test speakers hidden from Assist are left to Home Assistant's sentences."""
    async_expose_entity(hass, "conversation", SONOS_PLAYER, should_expose=False)
    await _settle(hass)

    answer = await _say(hass, "speel stromae op de keuken")

    assert not answer.startswith("Ik speel")
    soco.clear_queue.assert_not_called()


async def test_area_plays_together(
    hass: HomeAssistant, soco: MagicMock, voice: ar.AreaEntry
) -> None:
    """Test the speakers of an area are grouped before they play."""
    calls = async_mock_service(hass, "media_player", "join")
    er.async_get(hass).async_update_entity(SONOS_PLAYER, area_id=voice.id)
    await _settle(hass)

    answer = await _say(hass, "speel stromae in de leefruimte")

    assert answer == "Ik speel nummers van Stromae in Leefruimte."
    assert calls[0].data == {
        "entity_id": SONOS_PLAYER,
        "group_members": [GROUPED_PLAYER],
    }
    assert _queued(soco)[0] == SANTE


async def test_unload(
    hass: HomeAssistant,
    soco: MagicMock,
    voice: ar.AreaEntry,
    config_entry: MockConfigEntry,
) -> None:
    """Test the sentences stop working when Apple Music is unloaded."""
    assert voice
    await hass.config_entries.async_unload(config_entry.entry_id)

    await _say(hass, "speel stromae op de keuken")

    soco.clear_queue.assert_not_called()
