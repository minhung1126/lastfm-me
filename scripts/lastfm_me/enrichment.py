from __future__ import annotations

import sys
import time
from typing import Any

from .lastfm_client import LastfmApiError, LASTFM_TRACK_NOT_FOUND_ERROR_CODE, request_json
from .scrobbles import clear_album_lookup_failure, image_items, mbid_field, text_field


ALBUM_LOOKUP_NOT_FOUND_STATUS = "track_not_found"


def album_info_from_track_info(data: dict[str, Any]) -> dict[str, Any] | None:
    track = data.get("track") or {}
    if not isinstance(track, dict):
        return None

    album = track.get("album") or {}
    if not isinstance(album, dict):
        return None

    title = text_field(album)
    if not title:
        return None

    return {
        "album": title,
        "album_mbid": mbid_field(album),
        "image": image_items(album.get("image")),
    }


def album_lookup_not_found_failure(exc: LastfmApiError) -> dict[str, str]:
    return {
        "album_lookup_status": ALBUM_LOOKUP_NOT_FOUND_STATUS,
        "album_lookup_error": str(exc),
    }


def fetch_track_album_info(
    api_key: str,
    record: dict[str, Any],
) -> tuple[dict[str, Any] | None, dict[str, str] | None]:
    attempts: list[dict[str, Any]] = []
    track_mbid = str(record.get("track_mbid") or "").strip()
    artist = str(record.get("artist") or "").strip()
    track = str(record.get("track") or "").strip()
    not_found_error: LastfmApiError | None = None
    had_successful_response = False
    had_other_error = False

    if track_mbid:
        attempts.append(
            {
                "method": "track.getInfo",
                "api_key": api_key,
                "format": "json",
                "mbid": track_mbid,
            }
        )

    if artist and track:
        attempts.append(
            {
                "method": "track.getInfo",
                "api_key": api_key,
                "format": "json",
                "artist": artist,
                "track": track,
                "autocorrect": 1,
            }
        )

    for params in attempts:
        try:
            data = request_json(params)
        except LastfmApiError as exc:
            print(
                f"Album lookup failed for {artist!r} - {track!r}: {exc}",
                file=sys.stderr,
            )
            if exc.code == LASTFM_TRACK_NOT_FOUND_ERROR_CODE:
                not_found_error = exc
            else:
                had_other_error = True
            continue
        except RuntimeError as exc:
            print(
                f"Album lookup failed for {artist!r} - {track!r}: {exc}",
                file=sys.stderr,
            )
            had_other_error = True
            continue

        had_successful_response = True
        album_info = album_info_from_track_info(data)
        if album_info is not None:
            return album_info, None

    if not_found_error is not None and not had_successful_response and not had_other_error:
        return None, album_lookup_not_found_failure(not_found_error)

    return None, None


def enrich_missing_albums(
    records: list[dict[str, Any]],
    api_key: str,
    max_lookups: int,
    sleep_seconds: float,
) -> int:
    if max_lookups <= 0:
        return 0

    cache: dict[str, tuple[dict[str, Any] | None, dict[str, str] | None]] = {}
    lookups = 0
    updated = 0
    skipped_by_limit = 0
    skipped_by_status = 0

    missing_records = sorted(
        (record for record in records if not record.get("album")),
        key=lambda item: int(item.get("uts") or 0),
        reverse=True,
    )

    for record in missing_records:
        if record.get("album_lookup_status") == ALBUM_LOOKUP_NOT_FOUND_STATUS:
            skipped_by_status += 1
            continue

        artist = str(record.get("artist") or "").strip()
        track = str(record.get("track") or "").strip()
        if not artist or not track:
            continue

        track_mbid = str(record.get("track_mbid") or "").strip()
        cache_key = track_mbid or f"{artist.casefold()}\x1f{track.casefold()}"
        if cache_key not in cache:
            if lookups >= max_lookups:
                skipped_by_limit += 1
                continue

            cache[cache_key] = fetch_track_album_info(api_key, record)
            lookups += 1
            if sleep_seconds > 0:
                time.sleep(sleep_seconds)

        album_info, album_lookup_failure = cache[cache_key]
        if album_lookup_failure is not None:
            record.update(album_lookup_failure)
            continue

        if album_info is None:
            continue

        clear_album_lookup_failure(record)
        record["album"] = album_info["album"]
        record["album_mbid"] = album_info["album_mbid"]
        record["album_source"] = "track.getInfo"
        if any(image.get("url") for image in album_info["image"]):
            record["image"] = album_info["image"]
        updated += 1

    print(
        f"Album enrichment updated {updated} records "
        f"with {lookups} lookups"
        + (f"; {skipped_by_limit} records skipped by limit" if skipped_by_limit else "")
        + (
            f"; {skipped_by_status} records skipped by previous track-not-found markers"
            if skipped_by_status
            else ""
        )
    )
    return updated
