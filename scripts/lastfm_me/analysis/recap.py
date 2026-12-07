from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from ..periods import local_date, period_records
from ..scrobbles import album_key, artist_key, normalize_name, track_key


def _truncate(value: str, max_chars: int) -> str:
    value = normalize_name(value)
    if len(value) <= max_chars:
        return value
    return value[: max(1, max_chars - 1)].rstrip() + "…"


def period_bins(start: date, end_exclusive: date) -> tuple[list[tuple[date, date]], str]:
    days = (end_exclusive - start).days
    if days <= 14:
        step = 1
        label = "每日"
    elif days <= 120:
        step = 7
        label = "每 7 天"
    else:
        bins: list[tuple[date, date]] = []
        cursor = start
        while cursor < end_exclusive:
            if cursor.month == 12:
                next_month = date(cursor.year + 1, 1, 1)
            else:
                next_month = date(cursor.year, cursor.month + 1, 1)
            bin_end = min(end_exclusive, next_month)
            bins.append((cursor, bin_end))
            cursor = bin_end
        return bins, "每月"

    bins = []
    cursor = start
    while cursor < end_exclusive:
        bin_end = min(end_exclusive, cursor + timedelta(days=step))
        bins.append((cursor, bin_end))
        cursor = bin_end
    return bins, label


def find_bin(day: date, bins: list[tuple[date, date]]) -> int | None:
    for index, (bin_start, bin_end) in enumerate(bins):
        if bin_start <= day < bin_end:
            return index
    return None


def longest_active_streak(active_days: set[date]) -> int:
    longest = 0
    current = 0
    previous: date | None = None
    for day in sorted(active_days):
        current = current + 1 if previous is not None and day == previous + timedelta(days=1) else 1
        longest = max(longest, current)
        previous = day
    return longest


def replay_rate(records: list[dict[str, Any]]) -> int:
    keys = [key for record in records if (item := track_key(record)) for key in [item[0]]]
    if not keys:
        return 0
    return round((len(keys) - len(set(keys))) * 100 / len(keys))


def recap_metrics(records: list[dict[str, Any]], timezone: ZoneInfo) -> dict[str, int]:
    artists = {item[0] for record in records if (item := artist_key(record))}
    albums = {item[0] for record in records if (item := album_key(record))}
    tracks = {item[0] for record in records if (item := track_key(record))}
    active_days = {local_date(record, timezone) for record in records}
    return {
        "scrobbles": len(records),
        "active_days": len(active_days),
        "artists": len(artists),
        "albums": len(albums),
        "tracks": len(tracks),
        "replay_rate": replay_rate(records),
    }


def memorable_day_rows(
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    start: date,
    end_exclusive: date,
) -> list[tuple[str, date, str, str]]:
    selected = period_records(records, timezone, start, end_exclusive)
    if not selected:
        return []
    by_day: dict[date, list[dict[str, Any]]] = defaultdict(list)
    for record in selected:
        by_day[local_date(record, timezone)].append(record)

    first_artist_day: dict[str, date] = {}
    previous_track_day: dict[str, date] = {}
    comeback_by_day: dict[date, int] = defaultdict(int)
    for record in sorted(records, key=lambda item: int(item.get("uts") or 0)):
        day = local_date(record, timezone)
        artist = artist_key(record)
        track = track_key(record)
        if artist and artist[0] not in first_artist_day:
            first_artist_day[artist[0]] = day
        if track:
            previous = previous_track_day.get(track[0])
            if previous and start <= day < end_exclusive:
                comeback_by_day[day] = max(comeback_by_day[day], (day - previous).days)
            previous_track_day[track[0]] = day

    total_day = max(by_day, key=lambda day: (len(by_day[day]), -day.toordinal()))
    focus_scores: dict[date, tuple[float, str, int]] = {}
    discovery_scores: dict[date, int] = {}
    immersion_scores: dict[date, tuple[int, str]] = {}
    for day, day_records in by_day.items():
        track_counts: Counter[str] = Counter()
        track_labels: dict[str, str] = {}
        for record in day_records:
            item = track_key(record)
            if item:
                track_counts[item[0]] += 1
                track_labels[item[0]] = item[1]
        if track_counts:
            top_track, count = track_counts.most_common(1)[0]
            focus_scores[day] = (count / len(day_records), track_labels[top_track], count)
        discovery_scores[day] = len(
            {
                item[0]
                for record in day_records
                if (item := artist_key(record)) and first_artist_day.get(item[0]) == day
            }
        )
        best_streak = 0
        best_album = ""
        current_key = ""
        current_count = 0
        for record in day_records:
            item = album_key(record)
            key = item[0] if item else ""
            if key and key == current_key:
                current_count += 1
            elif key:
                current_key = key
                current_count = 1
            else:
                current_key = ""
                current_count = 0
            if current_count > best_streak and item:
                best_streak = current_count
                best_album = item[1]
        immersion_scores[day] = (best_streak, best_album)

    substantial_focus = {
        day: score for day, score in focus_scores.items() if len(by_day[day]) >= 3
    }
    focus_pool = substantial_focus or focus_scores
    focus_day = max(
        focus_pool,
        key=lambda day: (
            focus_pool[day][0],
            focus_pool[day][2],
            len(by_day[day]),
            -day.toordinal(),
        ),
        default=total_day,
    )
    discovery_day = max(discovery_scores, key=lambda day: (discovery_scores[day], -day.toordinal()))
    immersion_day = max(immersion_scores, key=lambda day: (immersion_scores[day][0], -day.toordinal()))
    comeback_day = max(comeback_by_day, key=lambda day: (comeback_by_day[day], -day.toordinal()), default=total_day)
    focus = focus_scores.get(focus_day, (0.0, "沒有可用歌曲資料", 0))
    immersion = immersion_scores[immersion_day]
    comeback_gap = comeback_by_day.get(comeback_day, 0)
    return [
        ("播放最多", total_day, f"{len(by_day[total_day])} scrobbles", "這天的播放量最高"),
        ("最專一", focus_day, f"{focus[2]} 次播放同一首", _truncate(focus[1], 42)),
        ("探索最多", discovery_day, f"{discovery_scores[discovery_day]} 位資料庫初見歌手", "首次出現僅代表目前保存的資料"),
        ("專輯沉浸", immersion_day, f"連續 {immersion[0]} 首", _truncate(immersion[1] or "沒有可用專輯資料", 42)),
        (
            "久別重逢",
            comeback_day,
            f"相隔 {comeback_gap} 天" if comeback_gap else "沒有可確認重逢",
            "依資料庫可見的前次播放計算",
        ),
    ]


def listening_status_series(
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    start: date,
    end_exclusive: date,
    reunion_days: int = 90,
) -> tuple[list[tuple[date, date]], list[Counter[str]], str]:
    bins, bin_label = period_bins(start, end_exclusive)
    values = [Counter() for _ in bins]
    previous_track: dict[str, date] = {}
    for record in sorted(records, key=lambda item: int(item.get("uts") or 0)):
        day = local_date(record, timezone)
        item = track_key(record)
        if not item:
            continue
        previous = previous_track.get(item[0])
        if start <= day < end_exclusive:
            index = find_bin(day, bins)
            if index is not None:
                if previous is None:
                    status = "first"
                elif (day - previous).days >= reunion_days:
                    status = "reunion"
                else:
                    status = "familiar"
                values[index][status] += 1
        previous_track[item[0]] = day
    return bins, values, bin_label


def reunion_items(
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    start: date,
    end_exclusive: date,
    minimum_gap: int = 14,
) -> list[tuple[str, int, int]]:
    previous: dict[str, tuple[date, str]] = {}
    first_current: dict[str, date] = {}
    current_counts: Counter[str] = Counter()
    labels: dict[str, str] = {}
    for record in sorted(records, key=lambda item: int(item.get("uts") or 0)):
        day = local_date(record, timezone)
        item = track_key(record)
        if not item:
            continue
        key, label = item
        labels[key] = label
        if day < start:
            previous[key] = (day, label)
        elif day < end_exclusive:
            current_counts[key] += 1
            first_current.setdefault(key, day)
    items = []
    for key, first_day in first_current.items():
        if key not in previous:
            continue
        gap = (first_day - previous[key][0]).days
        if gap >= minimum_gap:
            items.append((labels[key], gap, current_counts[key]))
    return sorted(items, key=lambda item: (-item[1], -item[2], item[0].casefold()))[:12]


def forgotten_favorites(
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    start: date,
    end_exclusive: date,
) -> tuple[list[tuple[str, int, date]], int]:
    days = (end_exclusive - start).days
    recent_days = max(1, round(days / 4))
    cutoff = end_exclusive - timedelta(days=recent_days)
    earlier = period_records(records, timezone, start, cutoff)
    recent = period_records(records, timezone, cutoff, end_exclusive)
    earlier_counts: Counter[str] = Counter()
    labels: dict[str, str] = {}
    last_play: dict[str, date] = {}
    recent_keys: set[str] = set()
    for record in earlier:
        item = track_key(record)
        if item:
            earlier_counts[item[0]] += 1
            labels[item[0]] = item[1]
            last_play[item[0]] = local_date(record, timezone)
    for record in recent:
        item = track_key(record)
        if item:
            recent_keys.add(item[0])
    candidates = [
        (labels[key], count, last_play[key])
        for key, count in earlier_counts.most_common(20)
        if key not in recent_keys
    ]
    return candidates[:12], recent_days
