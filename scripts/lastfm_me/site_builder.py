from __future__ import annotations

import json
import shutil
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from .manifests import build_site_manifest, write_manifest_json
from .periods import local_datetime
from .scrobbles import album_key, artist_key, as_list, normalize_name, positive_duration_ms, stable_id, track_key


LASTFM_PLACEHOLDER_HASH = "2a96cbd8b46e442fc41c2b86b821562f"
IMAGE_SIZE_PRIORITY = ("extralarge", "large", "medium", "small")
ROLLING_WINDOWS = (
    (7, "7d", "近 7 天"),
    (30, "30d", "近 30 天"),
    (90, "90d", "近 90 天"),
    (365, "365d", "近 365 天"),
)
MILESTONE_THRESHOLDS = (
    100,
    500,
    1000,
    2000,
    5000,
    10000,
    20000,
    50000,
    100000,
)


def safe_http_url(value: Any) -> str:
    text = str(value or "").strip()
    lower = text.lower()
    if lower.startswith("https://") or lower.startswith("http://"):
        return text
    return ""


def best_image_url(images: Any) -> str:
    by_size: dict[str, str] = {}
    fallback = ""
    for item in as_list(images):
        if not isinstance(item, dict):
            continue
        url = safe_http_url(item.get("url") or item.get("#text"))
        if not url or LASTFM_PLACEHOLDER_HASH in url:
            continue
        size = str(item.get("size") or "").strip().lower()
        if size and size not in by_size:
            by_size[size] = url
        elif not fallback:
            fallback = url
    for size in IMAGE_SIZE_PRIORITY:
        if size in by_size:
            return by_size[size]
    return fallback


def _month_end(year: int, month: int) -> date:
    if month == 12:
        return date(year, 12, 31)
    return date(year, month + 1, 1) - timedelta(days=1)


def _quarter_bounds(year: int, quarter: int) -> tuple[date, date]:
    start_month = (quarter - 1) * 3 + 1
    end_month = start_month + 2
    return date(year, start_month, 1), _month_end(year, end_month)


def _sunday_week_start(day: date) -> date:
    # Python weekday(): Mon=0 .. Sat=5, Sun=6
    return day - timedelta(days=(day.weekday() + 1) % 7)


def _format_week_label(start: date, end: date) -> str:
    if start.year == end.year:
        return f"{start:%Y/%m/%d} – {end:%m/%d}"
    return f"{start:%Y/%m/%d} – {end:%Y/%m/%d}"


def _build_chapter_summary(
    *,
    chapter_id: str,
    label: str,
    start: date,
    calendar_end: date,
    effective_end: date,
    complete: bool,
    event_indices: list[int],
    events: list[list[int]],
    day_dates: list[date],
    tracks: list[dict[str, Any]],
    albums: list[dict[str, Any]],
    artists: list[dict[str, Any]],
) -> dict[str, Any]:
    artist_counts: Counter[int] = Counter()
    track_counts: Counter[int] = Counter()
    album_counts: Counter[int] = Counter()
    active_days: set[int] = set()
    daily_counts: Counter[int] = Counter()
    total_ms = 0
    covered = 0

    for idx in event_indices:
        ev = events[idx]
        day_offset = ev[1]
        track_id = ev[5]
        active_days.add(day_offset)
        daily_counts[day_offset] += 1
        if track_id >= 0:
            track = tracks[track_id]
            track_counts[track_id] += 1
            artist_counts[track["artist_id"]] += 1
            if track["album_id"] >= 0:
                album_counts[track["album_id"]] += 1
            if track["duration_ms"] > 0:
                total_ms += track["duration_ms"]
                covered += 1

    scrobbles = len(event_indices)
    top_artist_id = (
        min(artist_counts, key=lambda aid: (-artist_counts[aid], artists[aid]["key"]))
        if artist_counts
        else None
    )
    top_track_id = (
        min(track_counts, key=lambda tid: (-track_counts[tid], tracks[tid]["key"]))
        if track_counts
        else None
    )
    top_album_id = (
        min(album_counts, key=lambda alid: (-album_counts[alid], albums[alid]["key"]))
        if album_counts
        else None
    )

    cover_image = ""
    if top_track_id is not None and tracks[top_track_id]["image"]:
        cover_image = tracks[top_track_id]["image"]
    elif top_album_id is not None and albums[top_album_id]["image"]:
        cover_image = albums[top_album_id]["image"]
    elif top_artist_id is not None and artists[top_artist_id]["image"]:
        cover_image = artists[top_artist_id]["image"]

    first_day = day_dates[0]
    sparkline_days = (effective_end - start).days + 1
    sparkline = [
        daily_counts[(start + timedelta(days=offset) - first_day).days]
        for offset in range(max(0, sparkline_days))
    ]

    return {
        "id": chapter_id,
        "label": label,
        "start_date": start.isoformat(),
        "end_date": effective_end.isoformat(),
        "calendar_end_date": calendar_end.isoformat(),
        "complete": complete,
        "scrobbles": scrobbles,
        "hours": round(total_ms / 3_600_000, 1),
        "duration_coverage_pct": round(covered * 100 / scrobbles, 1) if scrobbles else 0.0,
        "active_days": len(active_days),
        "unique_artists": len(artist_counts),
        "unique_tracks": len(track_counts),
        "top_artist_id": top_artist_id,
        "top_track_id": top_track_id,
        "top_album_id": top_album_id,
        "cover_image": cover_image,
        "daily_sparkline": sparkline,
    }


def _compute_milestones(
    *,
    events: list[list[int]],
    day_dates: list[date],
    tracks: list[dict[str, Any]],
    artists: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    if not events:
        return []

    milestones: list[dict[str, Any]] = []

    first_ev = events[0]
    first_tid = first_ev[5]
    first_track = tracks[first_tid] if first_tid >= 0 else None
    first_artist = artists[first_track["artist_id"]] if first_track else None
    milestones.append(
        {
            "kind": "first_scrobble",
            "date": day_dates[first_ev[1]].isoformat(),
            "uts": first_ev[0],
            "track_id": first_tid if first_tid >= 0 else None,
            "artist_id": first_track["artist_id"] if first_track else None,
            "value": 1,
            "title": "資料庫歷史起點",
            "detail": (
                f"從《{first_track['name']}》— {first_artist['name']} 開始記錄"
                if first_track and first_artist
                else "第一筆保存的播放紀錄"
            ),
        }
    )

    threshold_set = set(MILESTONE_THRESHOLDS)
    for index, ev in enumerate(events, start=1):
        if index in threshold_set:
            tid = ev[5]
            tr = tracks[tid] if tid >= 0 else None
            ar = artists[tr["artist_id"]] if tr else None
            milestones.append(
                {
                    "kind": "scrobble_count",
                    "threshold": index,
                    "date": day_dates[ev[1]].isoformat(),
                    "uts": ev[0],
                    "track_id": tid if tid >= 0 else None,
                    "artist_id": tr["artist_id"] if tr else None,
                    "value": index,
                    "title": f"第 {index:,} 次播放",
                    "detail": (
                        f"這刻正在聽《{tr['name']}》— {ar['name']}"
                        if tr and ar
                        else f"累積第 {index:,} 筆 scrobble"
                    ),
                }
            )

    day_events: dict[int, list[list[int]]] = defaultdict(list)
    first_artist_day: dict[int, int] = {}
    for ev in events:
        day_offset = ev[1]
        day_events[day_offset].append(ev)
        tid = ev[5]
        if tid >= 0:
            aid = tracks[tid]["artist_id"]
            if aid not in first_artist_day:
                first_artist_day[aid] = day_offset

    peak_offset = max(day_events, key=lambda d: (len(day_events[d]), -d))
    peak_count = len(day_events[peak_offset])
    peak_track_counts: Counter[int] = Counter(ev[5] for ev in day_events[peak_offset] if ev[5] >= 0)
    peak_tid = (
        min(peak_track_counts, key=lambda tid: (-peak_track_counts[tid], tracks[tid]["key"]))
        if peak_track_counts
        else None
    )
    milestones.append(
        {
            "kind": "peak_day",
            "date": day_dates[peak_offset].isoformat(),
            "uts": day_events[peak_offset][0][0],
            "track_id": peak_tid,
            "artist_id": tracks[peak_tid]["artist_id"] if peak_tid is not None else None,
            "value": peak_count,
            "title": f"單日巔峰 {peak_count} 次播放",
            "detail": (
                f"當天最常重播《{tracks[peak_tid]['name']}》"
                if peak_tid is not None
                else "累積紀錄中播放量最高的一天"
            ),
        }
    )

    sorted_days = sorted(day_events)
    best_len = 0
    best_start = sorted_days[0]
    best_end = sorted_days[0]
    cur_len = 0
    cur_start = sorted_days[0]
    prev_day: int | None = None
    for d in sorted_days:
        if prev_day is not None and d == prev_day + 1:
            cur_len += 1
        else:
            cur_len = 1
            cur_start = d
        if cur_len > best_len:
            best_len = cur_len
            best_start = cur_start
            best_end = d
        prev_day = d

    if best_len >= 2:
        milestones.append(
            {
                "kind": "longest_streak",
                "date": day_dates[best_end].isoformat(),
                "start_date": day_dates[best_start].isoformat(),
                "end_date": day_dates[best_end].isoformat(),
                "uts": day_events[best_end][-1][0],
                "track_id": None,
                "artist_id": None,
                "value": best_len,
                "title": f"最長連續聽歌 {best_len} 天",
                "detail": f"從 {day_dates[best_start].isoformat()} 到 {day_dates[best_end].isoformat()} 每日不間斷",
            }
        )

    discovery_by_day: Counter[int] = Counter()
    for _, first_day in first_artist_day.items():
        discovery_by_day[first_day] += 1
    if discovery_by_day:
        disc_offset = max(discovery_by_day, key=lambda d: (discovery_by_day[d], -d))
        disc_count = discovery_by_day[disc_offset]
        if disc_count >= 2:
            milestones.append(
                {
                    "kind": "biggest_discovery_day",
                    "date": day_dates[disc_offset].isoformat(),
                    "uts": day_events[disc_offset][0][0],
                    "track_id": None,
                    "artist_id": None,
                    "value": disc_count,
                    "title": f"單日遇見 {disc_count} 位新歌手",
                    "detail": "保存紀錄中音樂探索最活躍的一天",
                }
            )

    kind_order = {
        "first_scrobble": 0,
        "scrobble_count": 1,
        "peak_day": 2,
        "biggest_discovery_day": 3,
        "longest_streak": 4,
    }
    milestones.sort(key=lambda item: (item["date"], item.get("uts", 0), kind_order.get(item["kind"], 9)))
    return milestones


def compile_history_payload(
    *,
    records: list[dict[str, Any]],
    timezone_name: str,
    username: str = "",
    source_commit: str = "",
    now_override: datetime | None = None,
    today_override: date | None = None,
    include_today: bool = False,
) -> dict[str, Any]:
    timezone = ZoneInfo(timezone_name)
    now_local = (now_override.astimezone(timezone) if now_override else datetime.now(timezone)).replace(microsecond=0)
    today = today_override or now_local.date()
    completed_through = today if include_today else (today - timedelta(days=1))

    sorted_raw = sorted(
        records,
        key=lambda r: (
            int(r.get("uts") or 0),
            stable_id(r),
            str(r.get("artist") or "").casefold(),
            str(r.get("track") or "").casefold(),
        ),
    )

    track_duration_by_key: dict[str, int] = {}
    for record in sorted_raw:
        t_item = track_key(record)
        dur = positive_duration_ms(record.get("duration_ms"))
        if t_item and dur > 0:
            track_duration_by_key[t_item[0]] = dur

    included: list[tuple[dict[str, Any], datetime, date]] = []
    excluded_today_count = 0
    for record in sorted_raw:
        dt = local_datetime(record, timezone)
        day = dt.date()
        if not include_today and day >= today:
            excluded_today_count += 1
            continue
        included.append((record, dt, day))

    if not included:
        rolling = [
            {
                "id": slug,
                "label": label,
                "days": days,
                "start_date": (today - timedelta(days=days)).isoformat(),
                "end_date": (today - timedelta(days=1)).isoformat(),
                "scrobbles": 0,
            }
            for days, slug, label in ROLLING_WINDOWS
        ]
        return {
            "version": 1,
            "meta": {
                "generated_at": now_local.isoformat(),
                "timezone": timezone_name,
                "source_commit": source_commit.strip() or "unknown",
                "username": username.strip(),
                "today": today.isoformat(),
                "completed_through": completed_through.isoformat(),
                "raw_record_count": len(records),
                "excluded_today_count": excluded_today_count,
                "total_scrobbles": 0,
                "first_date": None,
                "last_date": None,
                "active_days": 0,
                "unique_artists": 0,
                "unique_albums": 0,
                "unique_tracks": 0,
                "duration_covered": 0,
                "duration_coverage_pct": 0.0,
                "total_hours": 0.0,
            },
            "artists": [],
            "albums": [],
            "tracks": [],
            "events": [],
            "chapters": {
                "rolling": rolling,
                "years": [],
                "quarters": [],
                "months": [],
                "weeks": [],
            },
            "milestones": [],
        }

    first_date = min(day for _, _, day in included)
    last_date = max(day for _, _, day in included)
    total_span_days = (last_date - first_date).days + 1
    day_dates = [first_date + timedelta(days=offset) for offset in range(total_span_days)]

    artist_stats: dict[str, dict[str, Any]] = {}
    album_stats: dict[str, dict[str, Any]] = {}
    track_stats: dict[str, dict[str, Any]] = {}
    duration_covered = 0
    total_ms = 0
    all_active_days: set[date] = set()

    for record, dt, day in included:
        all_active_days.add(day)
        day_iso = day.isoformat()
        img = best_image_url(record.get("image"))
        a_item = artist_key(record)
        al_item = album_key(record)
        t_item = track_key(record)

        if a_item:
            a_key, a_name = a_item
            a_entry = artist_stats.get(a_key)
            if a_entry is None:
                a_entry = {
                    "key": a_key,
                    "name": a_name,
                    "plays": 0,
                    "days": set(),
                    "tracks": set(),
                    "albums": set(),
                    "first_date": day_iso,
                    "last_date": day_iso,
                }
                artist_stats[a_key] = a_entry
            a_entry["name"] = a_name
            a_entry["plays"] += 1
            a_entry["days"].add(day_iso)
            a_entry["last_date"] = day_iso
            if t_item:
                a_entry["tracks"].add(t_item[0])
            if al_item:
                a_entry["albums"].add(al_item[0])

        if al_item and a_item:
            al_key, _ = al_item
            al_name = normalize_name(record.get("album"))
            al_entry = album_stats.get(al_key)
            if al_entry is None:
                al_entry = {
                    "key": al_key,
                    "name": al_name,
                    "artist_key": a_item[0],
                    "image": "",
                    "plays": 0,
                    "days": set(),
                    "tracks": set(),
                    "first_date": day_iso,
                    "last_date": day_iso,
                }
                album_stats[al_key] = al_entry
            al_entry["name"] = al_name
            al_entry["plays"] += 1
            al_entry["days"].add(day_iso)
            al_entry["last_date"] = day_iso
            if img:
                al_entry["image"] = img
            if t_item:
                al_entry["tracks"].add(t_item[0])

        if t_item and a_item:
            t_key, _ = t_item
            t_name = normalize_name(record.get("track"))
            dur = positive_duration_ms(record.get("duration_ms")) or track_duration_by_key.get(t_key, 0)
            if dur > 0:
                total_ms += dur
                duration_covered += 1

            t_entry = track_stats.get(t_key)
            if t_entry is None:
                t_entry = {
                    "key": t_key,
                    "name": t_name,
                    "artist_key": a_item[0],
                    "album_counts": Counter(),
                    "latest_album_key": "",
                    "duration_ms": dur,
                    "image": "",
                    "url": "",
                    "loved": False,
                    "plays": 0,
                    "days": set(),
                    "first_date": day_iso,
                    "last_date": day_iso,
                }
                track_stats[t_key] = t_entry
            t_entry["name"] = t_name
            t_entry["plays"] += 1
            t_entry["days"].add(day_iso)
            t_entry["last_date"] = day_iso
            t_entry["loved"] = bool(record.get("loved"))
            if dur > 0:
                t_entry["duration_ms"] = dur
            if img:
                t_entry["image"] = img
            if rec_url := safe_http_url(record.get("url")):
                t_entry["url"] = rec_url
            if al_item:
                t_entry["album_counts"][al_item[0]] += 1
                t_entry["latest_album_key"] = al_item[0]

    ordered_artists = sorted(artist_stats.values(), key=lambda x: (-x["plays"], x["key"]))
    artist_id_by_key = {entry["key"]: idx for idx, entry in enumerate(ordered_artists)}

    ordered_albums = sorted(album_stats.values(), key=lambda x: (-x["plays"], x["key"]))
    album_id_by_key = {entry["key"]: idx for idx, entry in enumerate(ordered_albums)}

    ordered_tracks = sorted(track_stats.values(), key=lambda x: (-x["plays"], x["key"]))
    track_id_by_key = {entry["key"]: idx for idx, entry in enumerate(ordered_tracks)}

    # Backfill track image from its primary album if track lacked direct image
    tracks_payload: list[dict[str, Any]] = []
    artist_best_image: dict[str, tuple[int, str]] = {}
    for tid, entry in enumerate(ordered_tracks):
        primary_album_key = ""
        if entry["album_counts"]:
            primary_album_key = max(
                entry["album_counts"],
                key=lambda k: (entry["album_counts"][k], k == entry["latest_album_key"], k),
            )
        album_id = album_id_by_key.get(primary_album_key, -1)
        track_image = entry["image"]
        if not track_image and album_id >= 0:
            track_image = album_stats[primary_album_key]["image"]

        a_key = entry["artist_key"]
        if track_image and a_key not in artist_best_image:
            artist_best_image[a_key] = (entry["plays"], track_image)

        tracks_payload.append(
            {
                "id": tid,
                "key": entry["key"],
                "name": entry["name"],
                "artist_id": artist_id_by_key[a_key],
                "album_id": album_id,
                "duration_ms": entry["duration_ms"],
                "image": track_image,
                "url": entry["url"],
                "loved": entry["loved"],
                "plays": entry["plays"],
                "active_days": len(entry["days"]),
                "first_date": entry["first_date"],
                "last_date": entry["last_date"],
            }
        )

    # Also backfill artist image from top album if no track had direct image
    for al_entry in ordered_albums:
        a_key = al_entry["artist_key"]
        if al_entry["image"] and a_key not in artist_best_image:
            artist_best_image[a_key] = (al_entry["plays"], al_entry["image"])

    albums_payload: list[dict[str, Any]] = [
        {
            "id": al_id,
            "key": entry["key"],
            "name": entry["name"],
            "artist_id": artist_id_by_key[entry["artist_key"]],
            "image": entry["image"],
            "plays": entry["plays"],
            "active_days": len(entry["days"]),
            "track_count": len(entry["tracks"]),
            "first_date": entry["first_date"],
            "last_date": entry["last_date"],
        }
        for al_id, entry in enumerate(ordered_albums)
    ]

    artists_payload: list[dict[str, Any]] = [
        {
            "id": a_id,
            "key": entry["key"],
            "name": entry["name"],
            "image": artist_best_image.get(entry["key"], (0, ""))[1],
            "plays": entry["plays"],
            "active_days": len(entry["days"]),
            "track_count": len(entry["tracks"]),
            "album_count": len(entry["albums"]),
            "first_date": entry["first_date"],
            "last_date": entry["last_date"],
        }
        for a_id, entry in enumerate(ordered_artists)
    ]

    events: list[list[int]] = []
    year_buckets: dict[int, list[int]] = defaultdict(list)
    quarter_buckets: dict[tuple[int, int], list[int]] = defaultdict(list)
    month_buckets: dict[tuple[int, int], list[int]] = defaultdict(list)
    week_buckets: dict[date, list[int]] = defaultdict(list)

    for ev_idx, (record, dt, day) in enumerate(included):
        t_item = track_key(record)
        tid = track_id_by_key.get(t_item[0], -1) if t_item else -1
        day_offset = (day - first_date).days
        events.append(
            [
                int(record.get("uts") or 0),
                day_offset,
                dt.hour,
                dt.minute,
                dt.weekday(),
                tid,
            ]
        )
        year_buckets[day.year].append(ev_idx)
        quarter = (day.month - 1) // 3 + 1
        quarter_buckets[(day.year, quarter)].append(ev_idx)
        month_buckets[(day.year, day.month)].append(ev_idx)
        week_buckets[_sunday_week_start(day)].append(ev_idx)

    rolling_chapters = []
    for days, slug, label in ROLLING_WINDOWS:
        r_start = today - timedelta(days=days)
        r_end = today - timedelta(days=1)
        count = sum(1 for _, _, d in included if r_start <= d <= r_end)
        rolling_chapters.append(
            {
                "id": slug,
                "label": label,
                "days": days,
                "start_date": r_start.isoformat(),
                "end_date": r_end.isoformat(),
                "scrobbles": count,
            }
        )

    years_chapters = []
    for year in sorted(year_buckets, reverse=True):
        c_start = date(year, 1, 1)
        c_end = date(year, 12, 31)
        years_chapters.append(
            _build_chapter_summary(
                chapter_id=str(year),
                label=f"{year} 年",
                start=c_start,
                calendar_end=c_end,
                effective_end=min(c_end, completed_through),
                complete=c_end < today,
                event_indices=year_buckets[year],
                events=events,
                day_dates=day_dates,
                tracks=tracks_payload,
                albums=albums_payload,
                artists=artists_payload,
            )
        )

    quarters_chapters = []
    for year, quarter in sorted(quarter_buckets, reverse=True):
        c_start, c_end = _quarter_bounds(year, quarter)
        quarters_chapters.append(
            _build_chapter_summary(
                chapter_id=f"{year}-Q{quarter}",
                label=f"{year} Q{quarter}",
                start=c_start,
                calendar_end=c_end,
                effective_end=min(c_end, completed_through),
                complete=c_end < today,
                event_indices=quarter_buckets[(year, quarter)],
                events=events,
                day_dates=day_dates,
                tracks=tracks_payload,
                albums=albums_payload,
                artists=artists_payload,
            )
        )

    months_chapters = []
    for year, month in sorted(month_buckets, reverse=True):
        c_start = date(year, month, 1)
        c_end = _month_end(year, month)
        months_chapters.append(
            _build_chapter_summary(
                chapter_id=f"{year}-{month:02d}",
                label=f"{year} 年 {month} 月",
                start=c_start,
                calendar_end=c_end,
                effective_end=min(c_end, completed_through),
                complete=c_end < today,
                event_indices=month_buckets[(year, month)],
                events=events,
                day_dates=day_dates,
                tracks=tracks_payload,
                albums=albums_payload,
                artists=artists_payload,
            )
        )

    weeks_chapters = []
    for w_start in sorted(week_buckets, reverse=True):
        w_end = w_start + timedelta(days=6)
        weeks_chapters.append(
            _build_chapter_summary(
                chapter_id=f"{w_start.isoformat()}--{w_end.isoformat()}",
                label=_format_week_label(w_start, w_end),
                start=w_start,
                calendar_end=w_end,
                effective_end=min(w_end, completed_through),
                complete=w_end < today,
                event_indices=week_buckets[w_start],
                events=events,
                day_dates=day_dates,
                tracks=tracks_payload,
                albums=albums_payload,
                artists=artists_payload,
            )
        )

    milestones = _compute_milestones(
        events=events,
        day_dates=day_dates,
        tracks=tracks_payload,
        artists=artists_payload,
    )

    return {
        "version": 1,
        "meta": {
            "generated_at": now_local.isoformat(),
            "timezone": timezone_name,
            "source_commit": source_commit.strip() or "unknown",
            "username": username.strip(),
            "today": today.isoformat(),
            "completed_through": completed_through.isoformat(),
            "raw_record_count": len(records),
            "excluded_today_count": excluded_today_count,
            "total_scrobbles": len(included),
            "first_date": first_date.isoformat(),
            "last_date": last_date.isoformat(),
            "active_days": len(all_active_days),
            "unique_artists": len(artists_payload),
            "unique_albums": len(albums_payload),
            "unique_tracks": len(tracks_payload),
            "duration_covered": duration_covered,
            "duration_coverage_pct": round(duration_covered * 100 / len(included), 1),
            "total_hours": round(total_ms / 3_600_000, 1),
        },
        "artists": artists_payload,
        "albums": albums_payload,
        "tracks": tracks_payload,
        "events": events,
        "chapters": {
            "rolling": rolling_chapters,
            "years": years_chapters,
            "quarters": quarters_chapters,
            "months": months_chapters,
            "weeks": weeks_chapters,
        },
        "milestones": milestones,
    }


def _clean_stale_outputs(output_dir: Path, keep_relative_paths: set[str]) -> None:
    if not output_dir.exists():
        return
    for item in sorted(output_dir.rglob("*"), reverse=True):
        rel = item.relative_to(output_dir).as_posix()
        if rel == ".git" or rel.startswith(".git/"):
            continue
        if item.is_file() or item.is_symlink():
            if rel not in keep_relative_paths:
                item.unlink()
        elif item.is_dir():
            if not any(item.iterdir()):
                item.rmdir()


def build_site(
    *,
    data_path: Path,
    output_dir: Path,
    web_dir: Path,
    timezone_name: str = "Asia/Taipei",
    username: str = "",
    source_commit: str = "",
    now_override: datetime | None = None,
    today_override: date | None = None,
    include_today: bool = False,
) -> tuple[dict[str, Any], dict[str, Any]]:
    from .storage import read_scrobbles

    if not web_dir.exists():
        raise FileNotFoundError(f"Static web directory does not exist: {web_dir}")

    records = read_scrobbles(data_path)
    payload = compile_history_payload(
        records=records,
        timezone_name=timezone_name,
        username=username,
        source_commit=source_commit,
        now_override=now_override,
        today_override=today_override,
        include_today=include_today,
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    written_files: set[str] = set()

    for src in sorted(web_dir.rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(web_dir)
        dest = output_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        written_files.add(rel.as_posix())

    history_path = output_dir / "data" / "history.json"
    history_path.parent.mkdir(parents=True, exist_ok=True)
    history_path.write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    written_files.add("data/history.json")

    nojekyll_path = output_dir / ".nojekyll"
    nojekyll_path.write_text("", encoding="utf-8", newline="\n")
    written_files.add(".nojekyll")

    written_files.add("manifest.json")
    chapters = payload["chapters"]
    meta = payload["meta"]
    manifest = build_site_manifest(
        generated_at=datetime.fromisoformat(meta["generated_at"]),
        timezone_name=timezone_name,
        record_count=meta["raw_record_count"],
        included_count=meta["total_scrobbles"],
        source_commit=source_commit,
        first_date=meta["first_date"],
        last_date=meta["last_date"],
        chapter_counts={
            "rolling": len(chapters["rolling"]),
            "years": len(chapters["years"]),
            "quarters": len(chapters["quarters"]),
            "months": len(chapters["months"]),
            "weeks": len(chapters["weeks"]),
        },
        files=sorted(written_files),
    )
    write_manifest_json(output_dir / "manifest.json", manifest)

    _clean_stale_outputs(output_dir, written_files)
    return payload, manifest
