#!/usr/bin/env python3
"""Fetch recent Last.fm scrobbles and store them as deduplicated JSONL."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any


API_URL = "https://ws.audioscrobbler.com/2.0/"
DEFAULT_DATA_PATH = Path("data/scrobbles.jsonl")
DEFAULT_BACKFILL_DAYS = 400
DEFAULT_LIMIT = 200
DEFAULT_MAX_PAGES = 100
DEFAULT_OVERLAP_HOURS = 12
DEFAULT_SLEEP_SECONDS = 0.25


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


def as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def text_field(value: Any) -> str:
    if isinstance(value, dict):
        for key in ("#text", "name", "title"):
            text = str(value.get(key) or "").strip()
            if text:
                return text
        return ""
    if value is None:
        return ""
    return str(value).strip()


def mbid_field(value: Any) -> str:
    if isinstance(value, dict):
        return str(value.get("mbid") or "").strip()
    return ""


def stable_id(record: dict[str, Any]) -> str:
    parts = [
        str(record.get("uts", "")),
        str(record.get("artist", "")).casefold(),
        str(record.get("album", "")).casefold(),
        str(record.get("track", "")).casefold(),
    ]
    digest = hashlib.sha1("\x1f".join(parts).encode("utf-8")).hexdigest()
    return digest[:20]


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
    image_items = []
    for image in as_list(track.get("image")):
        if isinstance(image, dict):
            image_items.append(
                {
                    "size": str(image.get("size") or ""),
                    "url": str(image.get("#text") or ""),
                }
            )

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
        "image": image_items,
        "source": "lastfm",
    }
    record["id"] = stable_id(record)

    if not record["artist"] or not record["track"]:
        return None
    return record


def read_existing(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []

    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise SystemExit(f"{path}:{line_number} is not valid JSONL") from exc
            if "id" not in record:
                record["id"] = stable_id(record)
            records.append(record)
    return records


def write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    records = sorted(
        records,
        key=lambda item: (
            int(item.get("uts") or 0),
            str(item.get("artist") or "").casefold(),
            str(item.get("track") or "").casefold(),
            str(item.get("album") or "").casefold(),
        ),
    )
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True))
            handle.write("\n")
    tmp_path.replace(path)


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
                raise RuntimeError(
                    f"Last.fm API error {data.get('error')}: {data.get('message')}"
                )
            return data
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
        help="Refetch this overlap after the newest stored scrobble. Defaults to 12.",
    )
    parser.add_argument(
        "--sleep-seconds",
        type=float,
        default=env_float("LASTFM_REQUEST_SLEEP_SECONDS", DEFAULT_SLEEP_SECONDS),
        help="Delay between API pages. Defaults to 0.25.",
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
    existing_by_id = {str(record["id"]): record for record in existing if record.get("id")}

    now = datetime.now(UTC)
    to_ts = int(now.timestamp())
    if existing:
        newest_ts = max(int(record.get("uts") or 0) for record in existing)
        from_ts = max(0, newest_ts - int(timedelta(hours=args.overlap_hours).total_seconds()))
    else:
        from_ts = max(0, int((now - timedelta(days=args.backfill_days)).timestamp()))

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

    added = 0
    for record in fetched:
        record_id = str(record["id"])
        if record_id not in existing_by_id:
            added += 1
        existing_by_id[record_id] = record

    merged = list(existing_by_id.values())
    if args.dry_run:
        print(f"Dry run: would add {added} new records; total would be {len(merged)}.")
        return 0

    write_jsonl(data_path, merged)
    print(f"Wrote {len(merged)} records to {data_path} ({added} new).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
