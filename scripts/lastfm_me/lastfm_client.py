from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from typing import Any

from .scrobbles import as_list, image_items, mbid_field, stable_id, text_field


API_URL = "https://ws.audioscrobbler.com/2.0/"
DEFAULT_LIMIT = 200
LASTFM_TRACK_NOT_FOUND_ERROR_CODE = "6"


class LastfmApiError(RuntimeError):
    def __init__(self, code: Any, message: Any) -> None:
        self.code = str(code or "").strip()
        self.message = str(message or "").strip()
        super().__init__(f"Last.fm API error {self.code}: {self.message}")


def normalize_track(track: dict[str, Any]) -> dict[str, Any] | None:
    if track.get("@attr", {}).get("nowplaying") == "true":
        return None

    date_info = track.get("date") or {}
    uts_text = str(date_info.get("uts") or "").strip()
    if not uts_text:
        return None

    try:
        uts = int(uts_text)
    except ValueError:
        return None

    artist_raw = track.get("artist")
    album_raw = track.get("album")

    record: dict[str, Any] = {
        "uts": uts,
        "played_at": datetime.fromtimestamp(uts, UTC).isoformat(),
        "artist": text_field(artist_raw),
        "artist_mbid": mbid_field(artist_raw),
        "album": text_field(album_raw),
        "album_mbid": mbid_field(album_raw),
        "track": str(track.get("name") or "").strip(),
        "track_mbid": str(track.get("mbid") or "").strip(),
        "url": str(track.get("url") or "").strip(),
        "loved": str(track.get("loved") or "0") == "1",
        "image": image_items(track.get("image")),
        "source": "lastfm",
    }
    if record["album"]:
        record["album_source"] = "recenttracks"
    record["id"] = stable_id(record)

    if not record["artist"] or not record["track"]:
        return None
    return record


def request_json(params: dict[str, Any], retries: int = 3) -> dict[str, Any]:
    query = urllib.parse.urlencode(params)
    url = f"{API_URL}?{query}"
    last_error: Exception | None = None

    for attempt in range(1, retries + 1):
        try:
            request = urllib.request.Request(
                url,
                headers={
                    "Accept": "application/json",
                    "User-Agent": "lastfm-me/1.0 (+https://github.com)",
                },
            )
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = response.read().decode("utf-8")
            data = json.loads(payload)
            if isinstance(data, dict) and "error" in data:
                raise LastfmApiError(data.get("error"), data.get("message"))
            return data
        except LastfmApiError as exc:
            last_error = exc
            if exc.code == LASTFM_TRACK_NOT_FOUND_ERROR_CODE:
                raise
            if attempt == retries:
                break
            time.sleep(2**attempt)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, RuntimeError) as exc:
            last_error = exc
            if attempt == retries:
                break
            time.sleep(2**attempt)

    raise RuntimeError(f"Could not fetch Last.fm data: {last_error}")


def fetch_recent_tracks(
    api_key: str,
    username: str,
    from_ts: int,
    to_ts: int,
    max_pages: int,
    sleep_seconds: float,
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    page = 1
    total_pages = 1
    raw_count = 0
    skipped_count = 0

    while page <= min(total_pages, max_pages):
        params = {
            "method": "user.getrecenttracks",
            "user": username,
            "api_key": api_key,
            "format": "json",
            "limit": DEFAULT_LIMIT,
            "page": page,
            "from": from_ts,
            "to": to_ts,
            "extended": 1,
        }
        data = request_json(params)
        recent = data.get("recenttracks") or {}
        attr = recent.get("@attr") or {}
        try:
            total_pages = max(1, int(attr.get("totalPages") or 1))
        except ValueError:
            total_pages = 1

        page_tracks = as_list(recent.get("track"))
        raw_count += len(page_tracks)
        for raw_track in page_tracks:
            if isinstance(raw_track, dict):
                record = normalize_track(raw_track)
                if record is not None:
                    records.append(record)
                else:
                    skipped_count += 1
            else:
                skipped_count += 1

        print(
            f"Fetched page {page}/{total_pages} "
            f"({len(records)} kept, {skipped_count} skipped, {raw_count} raw)"
        )
        page += 1
        if page <= min(total_pages, max_pages):
            time.sleep(sleep_seconds)

    if total_pages > max_pages:
        print(
            f"Stopped at LASTFM_FETCH_MAX_PAGES={max_pages}; "
            f"Last.fm reported {total_pages} pages.",
            file=sys.stderr,
        )

    return records
