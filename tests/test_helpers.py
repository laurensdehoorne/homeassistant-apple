"""Tests for the shared helpers."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from custom_components.apple_music.api import CatalogItem
from custom_components.apple_music.const import Kind
from custom_components.apple_music.helpers import async_playlists


def _playlist(item_id: str, name: str, art: str | None) -> CatalogItem:
    """Return a playlist with a name and artwork."""
    return CatalogItem(kind=Kind.PLAYLIST, id=item_id, name=name, artwork_url=art)


CATALOG = _playlist("pl.kerst", "Kerst essentials", "https://example.com/kerst.jpg")
COPY = _playlist("p.kerst", "Kerst Essentials", "https://example.com/kerst.jpg")
OWN = _playlist("p.eigen", "Kerst essentials", "https://example.com/eigen.jpg")
NO_ART = _playlist("p.zonderhoes", "Kerst essentials", None)


@pytest.mark.parametrize(
    ("in_sonos", "in_music_assistant", "expected"),
    [
        ([], [CATALOG, COPY], [CATALOG]),
        ([], [COPY, CATALOG], [CATALOG]),
        ([COPY], [CATALOG], [CATALOG]),
        ([CATALOG], [COPY], [CATALOG]),
        ([], [COPY], [COPY]),
        ([CATALOG], [OWN, NO_ART], [CATALOG, OWN, NO_ART]),
    ],
)
async def test_playlists_without_library_copies(
    in_sonos: list[CatalogItem],
    in_music_assistant: list[CatalogItem],
    expected: list[CatalogItem],
) -> None:
    """Test a catalog playlist that is also saved in the library shows once."""
    with (
        patch(
            "custom_components.apple_music.sonos.async_playlists",
            return_value=in_sonos,
        ),
        patch(
            "custom_components.apple_music.music_assistant.async_favorite_playlists",
            return_value=in_music_assistant,
        ),
    ):
        assert await async_playlists(MagicMock(), "media_player.keuken") == expected
