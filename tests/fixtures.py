from __future__ import annotations

from datetime import UTC, datetime
from typing import Any


def recent_track(
    uts: int,
    artist: str = "Artist A",
    track: str = "Song A",
    album: str = "Album A",
    *,
    loved: str = "0",
    image_url: str = "https://example.invalid/cover.jpg",
    nowplaying: bool = False,
    track_mbid: str = "",
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "artist": {"#text": artist, "mbid": "artist-mbid"},
        "album": {"#text": album, "mbid": "album-mbid" if album else ""},
        "name": track,
        "mbid": track_mbid,
        "url": f"https://example.invalid/{uts}",
        "loved": loved,
        "image": [{"size": "large", "#text": image_url}],
        "date": {"uts": str(uts)},
    }
    if nowplaying:
        payload["@attr"] = {"nowplaying": "true"}
    return payload


def scrobble(
    uts: int,
    artist: str = "Artist A",
    track: str = "Song A",
    album: str = "Album A",
    **extra: Any,
) -> dict[str, Any]:
    record: dict[str, Any] = {
        "uts": uts,
        "artist": artist,
        "track": track,
        "album": album,
    }
    record.update(extra)
    return record


def scrobble_at(
    played_at: str,
    artist: str,
    track: str,
    album: str = "Album",
) -> dict[str, object]:
    timestamp = int(datetime.fromisoformat(played_at).replace(tzinfo=UTC).timestamp())
    return {
        "uts": timestamp,
        "played_at": datetime.fromtimestamp(timestamp, UTC).isoformat(),
        "artist": artist,
        "track": track,
        "album": album,
    }
