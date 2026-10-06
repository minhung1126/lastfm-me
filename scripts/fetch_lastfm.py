#!/usr/bin/env python3
"""Fetch recent Last.fm scrobbles and store them as deduplicated JSONL."""

from __future__ import annotations

import argparse
import os
from datetime import UTC, datetime
from pathlib import Path

from lastfm_me.enrichment import (
    ALBUM_LOOKUP_NOT_FOUND_STATUS,
    enrich_missing_albums,
    enrich_missing_durations,
    fetch_track_album_info,
)
from lastfm_me.lastfm_client import (
    API_URL,
    DEFAULT_LIMIT,
    LASTFM_TRACK_NOT_FOUND_ERROR_CODE,
    LastfmApiError,
    fetch_recent_tracks,
    normalize_track,
    request_json,
)
from lastfm_me.scrobbles import ALBUM_LOOKUP_FAILURE_FIELDS, merge_record, stable_id
from lastfm_me.storage import read_existing, write_jsonl
from lastfm_me.sync import compute_fetch_window, merge_records


DEFAULT_DATA_PATH = Path("data/scrobbles.jsonl")
DEFAULT_BACKFILL_DAYS = 400
DEFAULT_MAX_PAGES = 100
DEFAULT_OVERLAP_HOURS = 72
DEFAULT_SLEEP_SECONDS = 0.25
DEFAULT_ALBUM_ENRICH_MAX = 200
DEFAULT_DURATION_ENRICH_MAX = 200


def env_int(name: str, default: int) -> int:
    value = os.environ.get(name)
    if value is None or value == "":
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise SystemExit(f"{name} must be an integer, got {value!r}") from exc


def env_float(name: str, default: float) -> float:
    value = os.environ.get(name)
    if value is None or value == "":
        return default
    try:
        return float(value)
    except ValueError as exc:
        raise SystemExit(f"{name} must be a number, got {value!r}") from exc


def env_bool(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None or value == "":
        return default
    normalized = value.strip().casefold()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise SystemExit(f"{name} must be a boolean-like value, got {value!r}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data",
        default=os.environ.get("LASTFM_DATA_PATH", str(DEFAULT_DATA_PATH)),
        help="JSONL data path. Defaults to data/scrobbles.jsonl.",
    )
    parser.add_argument(
        "--backfill-days",
        type=int,
        default=env_int("LASTFM_BACKFILL_DAYS", DEFAULT_BACKFILL_DAYS),
        help="Days to fetch on the first run. Defaults to 400.",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=env_int("LASTFM_FETCH_MAX_PAGES", DEFAULT_MAX_PAGES),
        help="Maximum Last.fm pages to request per run. Defaults to 100.",
    )
    parser.add_argument(
        "--overlap-hours",
        type=int,
        default=env_int("LASTFM_FETCH_OVERLAP_HOURS", DEFAULT_OVERLAP_HOURS),
        help="Refetch this overlap after the newest stored scrobble. Defaults to 72.",
    )
    parser.add_argument(
        "--sleep-seconds",
        type=float,
        default=env_float("LASTFM_REQUEST_SLEEP_SECONDS", DEFAULT_SLEEP_SECONDS),
        help="Delay between API pages. Defaults to 0.25.",
    )
    parser.add_argument(
        "--enrich-missing-albums",
        action=argparse.BooleanOptionalAction,
        default=env_bool("LASTFM_ENRICH_MISSING_ALBUMS", True),
        help="Use track.getInfo to fill missing album names. Defaults to enabled.",
    )
    parser.add_argument(
        "--album-enrich-max",
        type=int,
        default=env_int("LASTFM_ALBUM_ENRICH_MAX", DEFAULT_ALBUM_ENRICH_MAX),
        help="Maximum track.getInfo album lookups per run. Defaults to 200.",
    )
    parser.add_argument(
        "--enrich-missing-durations",
        action=argparse.BooleanOptionalAction,
        default=env_bool("LASTFM_ENRICH_MISSING_DURATIONS", True),
        help="Use track.getInfo to cache track lengths for estimated listening hours.",
    )
    parser.add_argument(
        "--duration-enrich-max",
        type=int,
        default=env_int("LASTFM_DURATION_ENRICH_MAX", DEFAULT_DURATION_ENRICH_MAX),
        help="Maximum additional duration lookups per run. Defaults to 200.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch and report counts without writing data.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    api_key = os.environ.get("LASTFM_API_KEY", "").strip()
    username = os.environ.get("LASTFM_USERNAME", "").strip()
    if not api_key:
        raise SystemExit("Missing LASTFM_API_KEY")
    if not username:
        raise SystemExit("Missing LASTFM_USERNAME")

    data_path = Path(args.data)
    existing = read_existing(data_path)

    now = datetime.now(UTC)
    from_ts, to_ts = compute_fetch_window(
        existing,
        now,
        overlap_hours=args.overlap_hours,
        backfill_days=args.backfill_days,
    )

    print(
        "Fetching Last.fm scrobbles "
        f"for {username!r} from {datetime.fromtimestamp(from_ts, UTC).isoformat()} "
        f"to {datetime.fromtimestamp(to_ts, UTC).isoformat()}"
    )
    fetched = fetch_recent_tracks(
        api_key=api_key,
        username=username,
        from_ts=from_ts,
        to_ts=to_ts,
        max_pages=args.max_pages,
        sleep_seconds=args.sleep_seconds,
    )

    merged, added = merge_records(existing, fetched)
    lookup_cache = {}
    if args.enrich_missing_albums:
        enrich_missing_albums(
            records=merged,
            api_key=api_key,
            max_lookups=args.album_enrich_max,
            sleep_seconds=args.sleep_seconds,
            lookup_cache=lookup_cache,
        )

    if args.enrich_missing_durations:
        enrich_missing_durations(
            records=merged,
            api_key=api_key,
            max_lookups=args.duration_enrich_max,
            sleep_seconds=args.sleep_seconds,
            lookup_cache=lookup_cache,
        )

    if args.dry_run:
        print(f"Dry run: would add {added} new records; total would be {len(merged)}.")
        return 0

    write_jsonl(data_path, merged)
    print(f"Wrote {len(merged)} records to {data_path} ({added} new).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
