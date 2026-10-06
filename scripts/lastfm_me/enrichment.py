from __future__ import annotations

import sys
import time
from datetime import UTC, datetime, timedelta
from typing import Any

from .lastfm_client import LastfmApiError, LASTFM_TRACK_NOT_FOUND_ERROR_CODE, request_json
from .scrobbles import clear_album_lookup_failure, image_items, mbid_field, text_field, positive_duration_ms, track_key


ALBUM_LOOKUP_NOT_FOUND_STATUS = "track_not_found"
MetadataCache = dict[str, tuple[dict[str, Any] | None, dict[str, str] | None]]


def track_cache_key(record: dict[str, Any]) -> str:
    item = track_key(record)
    return str(record.get("track_mbid") or "").strip() or (item[0] if item else "")


def duration_metadata(data: dict[str, Any]) -> dict[str, Any]:
    track = data.get("track")
    if not isinstance(track, dict) or not track:
        return {}
    duration = positive_duration_ms(track.get("duration"))
    if duration:
        return {"duration_ms": duration, "duration_lookup_status": "ok"}
    return {"duration_lookup_status": "unavailable"}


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
    best_metadata: dict[str, Any] = {}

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
                f"Track metadata lookup failed for {artist!r} - {track!r}: {exc}",
                file=sys.stderr,
            )
            if exc.code == LASTFM_TRACK_NOT_FOUND_ERROR_CODE:
                not_found_error = exc
            else:
                had_other_error = True
            continue
        except RuntimeError as exc:
            print(
                f"Track metadata lookup failed for {artist!r} - {track!r}: {exc}",
                file=sys.stderr,
            )
            had_other_error = True
            continue

        had_successful_response = True
        album_info = album_info_from_track_info(data)
        duration_info = duration_metadata(data)
        if not positive_duration_ms(best_metadata.get("duration_ms")):
            best_metadata.update(duration_info)
        if album_info is not None:
            best_metadata.update(album_info)
            return best_metadata, None

    if best_metadata:
        return best_metadata, None

    if not_found_error is not None and not had_successful_response and not had_other_error:
        return None, album_lookup_not_found_failure(not_found_error)

    return None, None


def enrich_missing_albums(
    records: list[dict[str, Any]],
    api_key: str,
    max_lookups: int,
    sleep_seconds: float,
    lookup_cache: MetadataCache | None = None,
) -> int:
    if max_lookups <= 0:
        return 0

    cache = lookup_cache if lookup_cache is not None else {}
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

        cache_key = track_cache_key(record)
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

        apply_duration_metadata(record, album_info, datetime.now(UTC))
        if not album_info.get("album"):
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


def apply_duration_metadata(record: dict[str, Any], metadata: dict[str, Any], now: datetime) -> None:
    if positive_duration_ms(record.get("duration_ms")):
        return
    if duration := positive_duration_ms(metadata.get("duration_ms")):
        record["duration_ms"] = duration
        record["duration_source"] = "track.getInfo"
        record["duration_lookup_status"] = "ok"
    elif metadata.get("duration_lookup_status") in {"unavailable", "track_not_found"}:
        record["duration_lookup_status"] = metadata["duration_lookup_status"]
    else:
        return
    record["duration_lookup_at"] = metadata.get("duration_lookup_at") or now.isoformat()


def enrich_missing_durations(
    records: list[dict[str, Any]],
    api_key: str,
    max_lookups: int,
    sleep_seconds: float,
    lookup_cache: MetadataCache | None = None,
    *,
    now: datetime | None = None,
) -> int:
    """Persist per-track metadata in JSONL; retry unavailable lengths after 30 days."""
    now = now or datetime.now(UTC)
    cache = lookup_cache if lookup_cache is not None else {}
    for record in records:
        key = track_cache_key(record)
        if not key:
            continue
        if duration := positive_duration_ms(record.get("duration_ms")):
            cache[key] = ({"duration_ms": duration, "duration_lookup_at": record.get("duration_lookup_at")}, None)
        elif record.get("duration_lookup_status") in {"unavailable", "track_not_found"}:
            try:
                checked = datetime.fromisoformat(str(record.get("duration_lookup_at")))
                fresh = timedelta(0) <= now - checked < timedelta(days=30)
            except (ValueError, TypeError):
                fresh = False
            if fresh and key not in cache:
                cache[key] = ({"duration_lookup_status": record["duration_lookup_status"],
                               "duration_lookup_at": record["duration_lookup_at"]}, None)

    lookups = updated = 0
    for record in sorted(records, key=lambda item: int(item.get("uts") or 0), reverse=True):
        if positive_duration_ms(record.get("duration_ms")):
            continue
        key = track_cache_key(record)
        if not key:
            continue
        if key not in cache:
            if lookups >= max_lookups:
                continue
            cache[key] = fetch_track_album_info(api_key, record)
            lookups += 1
            if sleep_seconds > 0:
                time.sleep(sleep_seconds)
        metadata, failure = cache[key]
        if failure is not None:
            metadata = {"duration_lookup_status": "track_not_found"}
        if metadata is None:
            continue  # Transient errors must not become persistent negative cache entries.
        apply_duration_metadata(record, metadata, now)
        if positive_duration_ms(record.get("duration_ms")):
            updated += 1
    print(f"Duration enrichment updated {updated} records with {lookups} lookups")
    return updated
