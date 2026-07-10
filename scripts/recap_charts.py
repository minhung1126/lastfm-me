#!/usr/bin/env python3
"""Generate period-aware Recap SVG charts from stored Last.fm scrobbles."""

from __future__ import annotations

import html
import math
import statistics
from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo


FONT_STACK = "Inter, Segoe UI, Noto Sans TC, Helvetica, Arial, sans-serif"
TEXT = "var(--text)"
MUTED = "var(--muted)"
GRID = "var(--grid)"
BACKGROUND = "var(--bg)"
COLORS = [
    "#dc2626",
    "#2563eb",
    "#16a34a",
    "#9333ea",
    "#ea580c",
    "#0891b2",
    "#be123c",
    "#4d7c0f",
]
STATUS_COLORS = {
    "first": "#2563eb",
    "reunion": "#f59e0b",
    "familiar": "#16a34a",
}


def esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def normalize_name(value: Any) -> str:
    return " ".join(str(value or "").split())


def truncate(value: str, max_chars: int) -> str:
    value = normalize_name(value)
    if len(value) <= max_chars:
        return value
    return value[: max(1, max_chars - 1)].rstrip() + "…"


def local_datetime(record: dict[str, Any], timezone: ZoneInfo) -> datetime:
    return datetime.fromtimestamp(int(record.get("uts") or 0), UTC).astimezone(timezone)


def local_date(record: dict[str, Any], timezone: ZoneInfo) -> date:
    return local_datetime(record, timezone).date()


def artist_key(record: dict[str, Any]) -> tuple[str, str] | None:
    artist = normalize_name(record.get("artist"))
    return (artist.casefold(), artist) if artist else None


def album_key(record: dict[str, Any]) -> tuple[str, str] | None:
    artist = normalize_name(record.get("artist"))
    album = normalize_name(record.get("album"))
    if not artist or not album:
        return None
    return (f"{artist.casefold()}\x1f{album.casefold()}", f"{album} - {artist}")


def track_key(record: dict[str, Any]) -> tuple[str, str] | None:
    artist = normalize_name(record.get("artist"))
    track = normalize_name(record.get("track"))
    if not artist or not track:
        return None
    return (f"{artist.casefold()}\x1f{track.casefold()}", f"{track} - {artist}")


def period_records(
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    start: date,
    end_exclusive: date,
) -> list[dict[str, Any]]:
    return sorted(
        (
            record
            for record in records
            if start <= local_date(record, timezone) < end_exclusive
        ),
        key=lambda record: int(record.get("uts") or 0),
    )


def format_range(start: date, end_exclusive: date) -> str:
    end = end_exclusive - timedelta(days=1)
    return start.isoformat() if start == end else f"{start.isoformat()} 至 {end.isoformat()}"


def svg_root(width: int, height: int, body: list[str]) -> str:
    return "\n".join(
        [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img">',
            "<style>",
            ":root {",
            "  --bg: #ffffff;",
            "  --text: #172033;",
            "  --muted: #667085;",
            "  --grid: #e5e7eb;",
            "  --card-bg: #f8fafc;",
            "  --stripe-bg: #f8fafc;",
            "  --clock-c0: #f8fafc;",
            "  --clock-c1: #dbeafe;",
            "  --clock-c2: #93c5fd;",
            "  --clock-c3: #3b82f6;",
            "  --clock-c4: #1d4ed8;",
            "  --up-color: #16a34a;",
            "  --down-color: #dc2626;",
            "  --primary-color: #2563eb;",
            "}",
            "@media (prefers-color-scheme: dark) {",
            "  :root {",
            "    --bg: #0d1117;",
            "    --text: #c9d1d9;",
            "    --muted: #8b949e;",
            "    --grid: #30363d;",
            "    --card-bg: #161b22;",
            "    --stripe-bg: #161b22;",
            "    --clock-c0: #161b22;",
            "    --clock-c1: #1e293b;",
            "    --clock-c2: #1e3a8a;",
            "    --clock-c3: #3b82f6;",
            "    --clock-c4: #60a5fa;",
            "    --up-color: #34d399;",
            "    --down-color: #f87171;",
            "    --primary-color: #60a5fa;",
            "  }",
            "}",
            f"text {{ font-family: {FONT_STACK}; fill: var(--text); }}",
            ".title { font-size: 28px; font-weight: 750; fill: var(--text); }",
            ".subtitle { font-size: 15px; fill: var(--muted); }",
            ".label { font-size: 14px; fill: var(--text); }",
            ".small { font-size: 12px; fill: var(--muted); }",
            ".metric { font-size: 25px; font-weight: 750; fill: var(--text); }",
            "</style>",
            f'<rect width="{width}" height="{height}" class="background" fill="{BACKGROUND}"/>',
            *body,
            "</svg>",
            "",
        ]
    )


def write_svg(path: Path, width: int, height: int, body: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw_svg = svg_root(width, height, body)
    minified = "".join(line.strip() for line in raw_svg.splitlines() if line.strip())
    path.write_text(minified, encoding="utf-8", newline="\n")


def render_empty(path: Path, title: str, subtitle: str, message: str = "目前沒有足夠資料") -> None:
    width = 1000
    height = 260
    body = [
        f'<text x="32" y="52" class="title" fill="{TEXT}">{esc(title)}</text>',
        f'<text x="32" y="80" class="subtitle">{esc(subtitle)}</text>',
        f'<rect x="32" y="112" width="936" height="96" rx="10" fill="var(--card-bg)" stroke="{GRID}"/>',
        f'<text x="500" y="165" text-anchor="middle" class="label" fill="{MUTED}">{esc(message)}</text>',
    ]
    write_svg(path, width, height, body)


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


def render_recap_overview(
    path: Path,
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    start: date,
    end_exclusive: date,
    period_label: str,
) -> None:
    selected = period_records(records, timezone, start, end_exclusive)
    if not selected:
        render_empty(path, "Recap 總覽", f"{format_range(start, end_exclusive)} · {period_label}")
        return

    metrics = recap_metrics(selected, timezone)
    per_day = Counter(local_date(record, timezone) for record in selected)
    busiest_day, busiest_count = sorted(per_day.items(), key=lambda item: (-item[1], item[0]))[0]
    streak = longest_active_streak(set(per_day))
    cards = [
        ("SCROBBLES", f"{metrics['scrobbles']:,}", "期間總播放"),
        ("活躍日", f"{metrics['active_days']}", f"最長連續 {streak} 天"),
        ("歌曲", f"{metrics['tracks']:,}", f"重播率 {metrics['replay_rate']}%"),
        ("歌手", f"{metrics['artists']:,}", f"{metrics['albums']:,} 張專輯"),
        ("最忙碌日", busiest_day.strftime("%m-%d"), f"{busiest_count} scrobbles"),
    ]

    width = 1000
    height = 300
    body = [
        f'<text x="32" y="52" class="title" fill="{TEXT}">Recap 總覽</text>',
        f'<text x="32" y="80" class="subtitle">{esc(format_range(start, end_exclusive))} · {esc(period_label)}</text>',
    ]
    card_width = 176
    for index, (label, value, note) in enumerate(cards):
        x = 32 + index * 190
        body.extend(
            [
                f'<rect x="{x}" y="112" width="{card_width}" height="126" rx="12" fill="var(--card-bg)" stroke="{GRID}"/>',
                f'<text x="{x + 16}" y="139" class="small">{esc(label)}</text>',
                f'<text x="{x + 16}" y="181" class="metric">{esc(value)}</text>',
                f'<text x="{x + 16}" y="214" class="small">{esc(note)}</text>',
            ]
        )
    body.append('<text x="32" y="278" class="small">只統計已完成的本地日；不以 scrobble 數推估聆聽分鐘</text>')
    write_svg(path, width, height, body)


def render_artist_sprint(
    path: Path,
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    start: date,
    end_exclusive: date,
    period_label: str,
) -> None:
    selected = period_records(records, timezone, start, end_exclusive)
    totals: Counter[str] = Counter()
    labels: dict[str, str] = {}
    for record in selected:
        item = artist_key(record)
        if item:
            key, label = item
            totals[key] += 1
            labels[key] = label
    top_keys = [key for key, _ in totals.most_common(5)]
    if not top_keys:
        render_empty(path, "Top 歌手冠軍爭奪戰", f"{format_range(start, end_exclusive)} · {period_label}")
        return

    bins, bin_label = period_bins(start, end_exclusive)
    bin_counts = [Counter() for _ in bins]
    for record in selected:
        item = artist_key(record)
        index = find_bin(local_date(record, timezone), bins)
        if item and index is not None:
            bin_counts[index][item[0]] += 1

    ranks: dict[str, list[int]] = {key: [] for key in top_keys}
    for counts in bin_counts:
        ranked = sorted(counts, key=lambda key: (-counts[key], labels.get(key, key)))
        positions = {key: index + 1 for index, key in enumerate(ranked)}
        for key in top_keys:
            ranks[key].append(min(6, positions.get(key, 6)))

    width = 1000
    height = 450
    left = 72
    right = 250
    top = 110
    bottom = 76
    plot_width = width - left - right
    plot_height = height - top - bottom
    body = [
        f'<text x="32" y="52" class="title" fill="{TEXT}">Top 歌手冠軍爭奪戰</text>',
        f'<text x="32" y="80" class="subtitle">{esc(format_range(start, end_exclusive))} · {esc(bin_label)}排名 · {esc(period_label)}</text>',
    ]
    for rank in range(1, 7):
        y = top + (rank - 1) * plot_height / 5
        label = f"#{rank}" if rank <= 5 else "榜外"
        body.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" stroke="{GRID}"/>')
        body.append(f'<text x="{left - 12}" y="{y + 4:.1f}" text-anchor="end" class="small">{label}</text>')

    for artist_index, key in enumerate(top_keys):
        color = COLORS[artist_index]
        points = []
        for index, rank in enumerate(ranks[key]):
            x = left + plot_width * index / max(1, len(bins) - 1)
            y = top + (rank - 1) * plot_height / 5
            points.append((x, y))
        body.append(
            f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in points)}" '
            f'fill="none" stroke="{color}" stroke-width="3" stroke-linejoin="round"/>'
        )
        for x, y in points:
            body.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="{color}"/>')
        legend_y = top + artist_index * 35
        body.append(f'<rect x="{width - right + 26}" y="{legend_y - 11}" width="14" height="14" rx="4" fill="{color}"/>')
        body.append(f'<text x="{width - right + 50}" y="{legend_y}" class="label">{esc(truncate(labels[key], 24))}</text>')

    label_step = max(1, math.ceil(len(bins) / 8))
    for index, (bin_start, _) in enumerate(bins):
        if index % label_step and index != len(bins) - 1:
            continue
        x = left + plot_width * index / max(1, len(bins) - 1)
        body.append(f'<text x="{x:.1f}" y="{height - 40}" text-anchor="middle" class="small">{bin_start.strftime("%m-%d")}</text>')
    body.append('<text x="32" y="430" class="small">只追蹤期間總播放前五名；未進入當期前五名顯示為榜外</text>')
    write_svg(path, width, height, body)


def render_period_comparison(
    path: Path,
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    start: date,
    end_exclusive: date,
    period_label: str,
) -> None:
    duration = end_exclusive - start
    previous_start = start - duration
    current = period_records(records, timezone, start, end_exclusive)
    previous = period_records(records, timezone, previous_start, start)
    if not current and not previous:
        render_empty(path, "本期 vs 上期", f"{format_range(start, end_exclusive)} · {period_label}")
        return
    current_metrics = recap_metrics(current, timezone)
    previous_metrics = recap_metrics(previous, timezone)
    rows = [
        ("Scrobbles", "scrobbles", ""),
        ("活躍日", "active_days", " 天"),
        ("歌曲", "tracks", ""),
        ("專輯", "albums", ""),
        ("歌手", "artists", ""),
        ("重播率", "replay_rate", "%"),
    ]
    width = 1000
    height = 430
    body = [
        f'<text x="32" y="52" class="title" fill="{TEXT}">本期 vs 上期</text>',
        f'<text x="32" y="80" class="subtitle">本期 {esc(format_range(start, end_exclusive))} · 上期 {esc(format_range(previous_start, start))}</text>',
        '<text x="470" y="116" text-anchor="end" class="small">本期</text>',
        '<text x="620" y="116" text-anchor="end" class="small">上期</text>',
        '<text x="790" y="116" text-anchor="end" class="small">變化</text>',
    ]
    for index, (label, key, suffix) in enumerate(rows):
        y = 145 + index * 43
        current_value = current_metrics[key]
        previous_value = previous_metrics[key]
        if previous_value:
            delta = round((current_value - previous_value) * 100 / previous_value)
            delta_text = f"{delta:+d}%"
            delta_color = "var(--up-color)" if delta > 0 else "var(--down-color)" if delta < 0 else MUTED
        else:
            delta_text = "—" if current_value == 0 else "新增"
            delta_color = "var(--primary-color)"
        body.extend(
            [
                f'<rect x="32" y="{y - 25}" width="936" height="36" rx="6" fill="{"var(--stripe-bg)" if index % 2 == 0 else "var(--bg)"}"/>',
                f'<text x="48" y="{y}" class="label">{esc(label)}</text>',
                f'<text x="470" y="{y}" text-anchor="end" class="label" font-weight="700">{current_value:,}{esc(suffix)}</text>',
                f'<text x="620" y="{y}" text-anchor="end" class="label">{previous_value:,}{esc(suffix)}</text>',
                f'<text x="790" y="{y}" text-anchor="end" class="label" fill="{delta_color}" font-weight="700">{esc(delta_text)}</text>',
            ]
        )
    body.append('<text x="32" y="405" class="small">上期使用緊接在本期之前、長度完全相同的區間；資料不足時仍依可見紀錄計算</text>')
    write_svg(path, width, height, body)


def render_weekly_listening_clock(
    path: Path,
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    start: date,
    end_exclusive: date,
    period_label: str,
) -> None:
    selected = period_records(records, timezone, start, end_exclusive)
    if not selected:
        render_empty(path, "一週音樂作息", f"{format_range(start, end_exclusive)} · {period_label}")
        return
    grid = [[0 for _ in range(24)] for _ in range(7)]
    for record in selected:
        played_at = local_datetime(record, timezone)
        grid[played_at.weekday()][played_at.hour] += 1
    max_value = max(max(row) for row in grid)
    palette = ["var(--clock-c0)", "var(--clock-c1)", "var(--clock-c2)", "var(--clock-c3)", "var(--clock-c4)"]

    def cell_color(value: int) -> str:
        if value == 0:
            return palette[0]
        return palette[min(4, max(1, math.ceil(value * 4 / max_value)))]

    width = 1000
    height = 390
    left = 92
    top = 116
    cell_w = 35
    cell_h = 29
    weekdays = ["一", "二", "三", "四", "五", "六", "日"]
    body = [
        f'<text x="32" y="52" class="title" fill="{TEXT}">一週音樂作息</text>',
        f'<text x="32" y="80" class="subtitle">{esc(format_range(start, end_exclusive))} · 本地時間 · {esc(period_label)}</text>',
    ]
    for hour in range(24):
        if hour % 3 == 0:
            x = left + hour * cell_w + cell_w / 2
            body.append(f'<text x="{x}" y="103" text-anchor="middle" class="small">{hour:02d}</text>')
    for weekday in range(7):
        y = top + weekday * cell_h
        body.append(f'<text x="60" y="{y + 19}" text-anchor="middle" class="label">週{weekdays[weekday]}</text>')
        for hour in range(24):
            x = left + hour * cell_w
            value = grid[weekday][hour]
            body.append(
                f'<rect x="{x}" y="{y}" width="31" height="25" rx="5" fill="{cell_color(value)}">'
                f'<title>週{weekdays[weekday]} {hour:02d}:00：{value} scrobbles</title></rect>'
            )
    busiest = max(((grid[d][h], d, h) for d in range(7) for h in range(24)), default=(0, 0, 0))
    body.append(
        f'<text x="32" y="{height - 24}" class="small">最密集時段：週{weekdays[busiest[1]]} {busiest[2]:02d}:00 · {busiest[0]} scrobbles</text>'
    )
    write_svg(path, width, height, body)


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
        ("最專一", focus_day, f"{focus[2]} 次播放同一首", truncate(focus[1], 42)),
        ("探索最多", discovery_day, f"{discovery_scores[discovery_day]} 位資料庫初見歌手", "首次出現僅代表目前保存的資料"),
        ("專輯沉浸", immersion_day, f"連續 {immersion[0]} 首", truncate(immersion[1] or "沒有可用專輯資料", 42)),
        (
            "久別重逢",
            comeback_day,
            f"相隔 {comeback_gap} 天" if comeback_gap else "沒有可確認重逢",
            "依資料庫可見的前次播放計算",
        ),
    ]


def render_memorable_days(
    path: Path,
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    start: date,
    end_exclusive: date,
    period_label: str,
) -> None:
    rows = memorable_day_rows(records, timezone, start, end_exclusive)
    if not rows:
        render_empty(path, "五個值得記住的日子", f"{format_range(start, end_exclusive)} · {period_label}")
        return
    width = 1000
    height = 455
    body = [
        f'<text x="32" y="52" class="title" fill="{TEXT}">五個值得記住的日子</text>',
        f'<text x="32" y="80" class="subtitle">{esc(format_range(start, end_exclusive))} · {esc(period_label)}</text>',
    ]
    for index, (award, day, metric, detail) in enumerate(rows):
        y = 112 + index * 62
        color = COLORS[index]
        body.extend(
            [
                f'<rect x="32" y="{y}" width="936" height="49" rx="9" fill="var(--card-bg)" stroke="{GRID}"/>',
                f'<rect x="32" y="{y}" width="8" height="49" rx="4" fill="{color}"/>',
                f'<text x="56" y="{y + 21}" class="small">{esc(award)}</text>',
                f'<text x="56" y="{y + 41}" class="label" font-weight="700">{day.isoformat()}</text>',
                f'<text x="310" y="{y + 31}" class="label" font-weight="700">{esc(metric)}</text>',
                f'<text x="540" y="{y + 31}" class="small">{esc(detail)}</text>',
            ]
        )
    body.append('<text x="32" y="432" class="small">同一天可能同時獲得多個稱號；所有判斷均為固定規則，可重現而不使用生成式摘要</text>')
    write_svg(path, width, height, body)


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


def render_listening_status(
    path: Path,
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    start: date,
    end_exclusive: date,
    period_label: str,
) -> None:
    bins, values, bin_label = listening_status_series(records, timezone, start, end_exclusive)
    if not any(sum(counter.values()) for counter in values):
        render_empty(path, "初見、重逢、長情", f"{format_range(start, end_exclusive)} · {period_label}")
        return
    width = 1000
    height = 420
    left = 70
    right = 34
    top = 112
    bottom = 85
    plot_width = width - left - right
    plot_height = height - top - bottom
    max_total = max(sum(counter.values()) for counter in values)
    body = [
        f'<text x="32" y="52" class="title" fill="{TEXT}">初見、重逢、長情</text>',
        f'<text x="32" y="80" class="subtitle">{esc(format_range(start, end_exclusive))} · {esc(bin_label)} · {esc(period_label)}</text>',
    ]
    for tick in range(5):
        value = round(max_total * tick / 4)
        y = top + plot_height - plot_height * tick / 4
        body.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" stroke="{GRID}"/>')
        body.append(f'<text x="{left - 10}" y="{y + 4:.1f}" text-anchor="end" class="small">{value}</text>')
    slot = plot_width / max(1, len(bins))
    bar_width = max(4, slot * 0.72)
    for index, counter in enumerate(values):
        x = left + index * slot + (slot - bar_width) / 2
        cursor_y = top + plot_height
        for status in ["familiar", "reunion", "first"]:
            bar_height = plot_height * counter[status] / max(1, max_total)
            cursor_y -= bar_height
            body.append(f'<rect x="{x:.1f}" y="{cursor_y:.1f}" width="{bar_width:.1f}" height="{bar_height:.1f}" fill="{STATUS_COLORS[status]}"/>')
    label_step = max(1, math.ceil(len(bins) / 8))
    for index, (bin_start, _) in enumerate(bins):
        if index % label_step and index != len(bins) - 1:
            continue
        x = left + (index + 0.5) * slot
        body.append(f'<text x="{x:.1f}" y="{height - 54}" text-anchor="middle" class="small">{bin_start.strftime("%m-%d")}</text>')
    legend = [("資料庫初見", "first"), ("相隔至少 90 天重逢", "reunion"), ("近期熟客", "familiar")]
    for index, (label, status) in enumerate(legend):
        x = 420 + index * 190
        body.append(f'<rect x="{x}" y="{height - 29}" width="12" height="12" rx="3" fill="{STATUS_COLORS[status]}"/>')
        body.append(f'<text x="{x + 18}" y="{height - 19}" class="small">{esc(label)}</text>')
    body.append('<text x="32" y="401" class="small">「初見」只表示目前保存的 scrobble 中首次出現</text>')
    write_svg(path, width, height, body)


def render_track_relationship(
    path: Path,
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    start: date,
    end_exclusive: date,
    period_label: str,
) -> None:
    selected = period_records(records, timezone, start, end_exclusive)
    counts: Counter[str] = Counter()
    active_days: dict[str, set[date]] = defaultdict(set)
    labels: dict[str, str] = {}
    for record in selected:
        item = track_key(record)
        if item:
            counts[item[0]] += 1
            active_days[item[0]].add(local_date(record, timezone))
            labels[item[0]] = item[1]
    keys = [key for key, _ in counts.most_common(24)]
    if not keys:
        render_empty(path, "一首歌與你的關係", f"{format_range(start, end_exclusive)} · {period_label}")
        return
    x_values = [len(active_days[key]) for key in keys]
    y_values = [counts[key] for key in keys]
    x_mid = statistics.median(x_values)
    y_mid = statistics.median(y_values)
    x_max = max(2, max(x_values))
    y_max = max(2, max(y_values))
    width = 1000
    height = 500
    left = 76
    right = 38
    top = 112
    bottom = 82
    plot_width = width - left - right
    plot_height = height - top - bottom
    mid_x = left + plot_width * x_mid / x_max
    mid_y = top + plot_height - plot_height * y_mid / y_max
    body = [
        f'<text x="32" y="52" class="title" fill="{TEXT}">一首歌與你的關係</text>',
        f'<text x="32" y="80" class="subtitle">{esc(format_range(start, end_exclusive))} · 播放強度 × 活躍天數 · {esc(period_label)}</text>',
        f'<line x1="{mid_x:.1f}" y1="{top}" x2="{mid_x:.1f}" y2="{top + plot_height}" stroke="{GRID}" stroke-dasharray="5 5"/>',
        f'<line x1="{left}" y1="{mid_y:.1f}" x2="{left + plot_width}" y2="{mid_y:.1f}" stroke="{GRID}" stroke-dasharray="5 5"/>',
        f'<text x="{left + 10}" y="{top + 20}" class="small">短暫熱戀</text>',
        f'<text x="{mid_x + 10:.1f}" y="{top + 20}" class="small">長期陪伴</text>',
        f'<text x="{left + 10}" y="{top + plot_height - 10}" class="small">偶然想起</text>',
        f'<text x="{mid_x + 10:.1f}" y="{top + plot_height - 10}" class="small">穩定熟客</text>',
    ]
    for index, key in enumerate(keys):
        x = left + plot_width * len(active_days[key]) / x_max
        y = top + plot_height - plot_height * counts[key] / y_max
        radius = 5 + min(11, math.sqrt(counts[key]) * 1.4)
        color = COLORS[index % len(COLORS)]
        body.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius:.1f}" fill="{color}" opacity="0.72">'
            f'<title>{esc(labels[key])}：{counts[key]} 次，{len(active_days[key])} 個活躍日</title></circle>'
        )
        if index < 8:
            body.append(f'<text x="{x + radius + 4:.1f}" y="{y + 4:.1f}" class="small">{esc(truncate(labels[key], 24))}</text>')
    body.append(f'<text x="{left + plot_width / 2:.1f}" y="{height - 42}" text-anchor="middle" class="small">出現於多少個本地日 →</text>')
    body.append(f'<text x="24" y="{top + plot_height / 2:.1f}" text-anchor="middle" class="small" transform="rotate(-90 24 {top + plot_height / 2:.1f})">播放次數 →</text>')
    body.append('<text x="32" y="481" class="small">虛線使用本圖前 24 首歌曲的中位數，只代表期間內的相對關係</text>')
    write_svg(path, width, height, body)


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


def render_reunion_radar(
    path: Path,
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    start: date,
    end_exclusive: date,
    period_label: str,
) -> None:
    items = reunion_items(records, timezone, start, end_exclusive)
    if not items:
        render_empty(
            path,
            "重逢雷達",
            f"{format_range(start, end_exclusive)} · {period_label}",
            "目前沒有可確認、相隔至少 14 天的回歸歌曲",
        )
        return
    width = 1000
    top = 112
    row_height = 34
    height = top + len(items) * row_height + 64
    left = 360
    right = 72
    plot_width = width - left - right
    max_gap = max(gap for _, gap, _ in items)
    body = [
        f'<text x="32" y="52" class="title" fill="{TEXT}">重逢雷達</text>',
        f'<text x="32" y="80" class="subtitle">{esc(format_range(start, end_exclusive))} · 與資料庫可見前次播放的間隔 · {esc(period_label)}</text>',
    ]
    for index, (label, gap, plays) in enumerate(items):
        y = top + index * row_height + 16
        x = left + plot_width * gap / max_gap
        radius = 5 + min(10, math.sqrt(plays) * 2)
        body.append(f'<text x="32" y="{y + 4}" class="label">{index + 1:02d}. {esc(truncate(label, 43))}</text>')
        body.append(f'<line x1="{left}" y1="{y}" x2="{x:.1f}" y2="{y}" stroke="#fde68a" stroke-width="4"/>')
        body.append(f'<circle cx="{x:.1f}" cy="{y}" r="{radius:.1f}" fill="#f59e0b"><title>{gap} 天；本期 {plays} 次</title></circle>')
        body.append(f'<text x="{min(width - 32, x + radius + 8):.1f}" y="{y + 4}" class="small">{gap} 天</text>')
    body.append(f'<text x="32" y="{height - 20}" class="small">圓越大代表回歸後播放越多；沒有保存到前次播放的歌曲不會被列入</text>')
    write_svg(path, width, height, body)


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


def render_forgotten_favorites(
    path: Path,
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    start: date,
    end_exclusive: date,
    period_label: str,
) -> None:
    items, recent_days = forgotten_favorites(records, timezone, start, end_exclusive)
    if not items:
        render_empty(
            path,
            "被遺忘的前期愛歌",
            f"{format_range(start, end_exclusive)} · {period_label}",
            f"前期 Top 20 都曾在最近 {recent_days} 天再次出現，或資料不足",
        )
        return
    width = 1000
    top = 112
    row_height = 34
    height = top + len(items) * row_height + 66
    max_count = max(count for _, count, _ in items)
    body = [
        f'<text x="32" y="52" class="title" fill="{TEXT}">被遺忘的前期愛歌</text>',
        f'<text x="32" y="80" class="subtitle">期間前段 Top 20 中，最近 {recent_days} 天未再播放 · {esc(period_label)}</text>',
    ]
    for index, (label, count, last_day) in enumerate(items):
        y = top + index * row_height
        bar_width = 360 * count / max_count
        body.append(f'<text x="32" y="{y + 19}" class="label">{index + 1:02d}. {esc(truncate(label, 42))}</text>')
        body.append(f'<rect x="390" y="{y + 3}" width="{bar_width:.1f}" height="18" rx="4" fill="#94a3b8"/>')
        body.append(f'<text x="{400 + bar_width:.1f}" y="{y + 18}" class="small">前期 {count} 次 · 最後 {last_day.strftime("%m-%d")}</text>')
    body.append(f'<text x="32" y="{height - 20}" class="small">「最近」固定為本期長度的四分之一；365 天報告即約 90 天</text>')
    write_svg(path, width, height, body)


def render_artist_dynasty(
    path: Path,
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    start: date,
    end_exclusive: date,
    period_label: str,
) -> None:
    selected = period_records(records, timezone, start, end_exclusive)
    bins, bin_label = period_bins(start, end_exclusive)
    counts = [Counter() for _ in bins]
    labels: dict[str, str] = {}
    for record in selected:
        item = artist_key(record)
        index = find_bin(local_date(record, timezone), bins)
        if item and index is not None:
            counts[index][item[0]] += 1
            labels[item[0]] = item[1]
    champions: list[str | None] = []
    for counter in counts:
        champion = sorted(counter, key=lambda key: (-counter[key], labels.get(key, key)))[0] if counter else None
        champions.append(champion)
    if not any(champions):
        render_empty(path, "歌手王朝", f"{format_range(start, end_exclusive)} · {period_label}")
        return

    win_counts = Counter(key for key in champions if key)
    ordered_keys = [key for key, _ in win_counts.most_common()]
    color_for = {key: COLORS[index % len(COLORS)] for index, key in enumerate(ordered_keys)}
    longest_key: str | None = None
    longest_run = 0
    current_key: str | None = None
    current_run = 0
    for key in champions:
        if key and key == current_key:
            current_run += 1
        elif key:
            current_key = key
            current_run = 1
        else:
            current_key = None
            current_run = 0
        if current_run > longest_run:
            longest_key = current_key
            longest_run = current_run

    width = 1000
    height = 340
    left = 32
    right = 32
    strip_y = 128
    strip_h = 72
    slot = (width - left - right) / max(1, len(bins))
    body = [
        f'<text x="32" y="52" class="title" fill="{TEXT}">歌手王朝</text>',
        f'<text x="32" y="80" class="subtitle">{esc(format_range(start, end_exclusive))} · {esc(bin_label)}冠軍 · {esc(period_label)}</text>',
    ]
    for index, key in enumerate(champions):
        x = left + index * slot
        color = color_for.get(key, "var(--grid)") if key else "var(--grid)"
        body.append(
            f'<rect x="{x:.1f}" y="{strip_y}" width="{slot + 0.5:.1f}" height="{strip_h}" fill="{color}">'
            f'<title>{bins[index][0].isoformat()}：{esc(labels.get(key, "沒有播放") if key else "沒有播放")}</title></rect>'
        )
    label_step = max(1, math.ceil(len(bins) / 8))
    for index, (bin_start, _) in enumerate(bins):
        if index % label_step and index != len(bins) - 1:
            continue
        x = left + (index + 0.5) * slot
        body.append(f'<text x="{x:.1f}" y="220" text-anchor="middle" class="small">{bin_start.strftime("%m-%d")}</text>')
    for index, key in enumerate(ordered_keys[:6]):
        x = 32 + (index % 3) * 310
        y = 258 + (index // 3) * 28
        body.append(f'<rect x="{x}" y="{y - 11}" width="14" height="14" rx="4" fill="{color_for[key]}"/>')
        body.append(f'<text x="{x + 22}" y="{y}" class="label">{esc(truncate(labels[key], 22))} · {win_counts[key]} 冠</text>')
    dynasty_text = f"最長連霸：{labels.get(longest_key, '—')} · {longest_run} 期" if longest_key else "沒有連霸紀錄"
    body.append(f'<text x="32" y="326" class="small">{esc(dynasty_text)}；同播放數時以名稱穩定排序決勝</text>')
    write_svg(path, width, height, body)


RECAP_CHARTS = [
    ("recap-overview", "summary", render_recap_overview),
    ("artist-sprint", "rank-sprint", render_artist_sprint),
    ("period-comparison", "comparison", render_period_comparison),
    ("weekly-listening-clock", "hour-heatmap", render_weekly_listening_clock),
    ("memorable-days", "highlights", render_memorable_days),
    ("listening-status", "status", render_listening_status),
    ("track-relationship", "scatter", render_track_relationship),
    ("reunion-radar", "reunion", render_reunion_radar),
    ("forgotten-favorites", "forgotten", render_forgotten_favorites),
    ("artist-dynasty", "dynasty", render_artist_dynasty),
]


def generate_recap_charts_for_period(
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    output_dir: Path,
    start: date,
    end_exclusive: date,
    period_label: str,
    filename_suffix: str = "",
    relative_manifest_paths: bool = False,
) -> list[dict[str, Any]]:
    """Render all Recap charts without changing the caller's period boundaries."""
    charts: list[dict[str, Any]] = []
    for stem, chart_type, renderer in RECAP_CHARTS:
        filename = f"{stem}{filename_suffix}.svg"
        path = output_dir / filename
        renderer(path, records, timezone, start, end_exclusive, period_label)
        charts.append(
            {
                "path": filename if relative_manifest_paths else str(path).replace("\\", "/"),
                "type": chart_type,
                "period_start": start.isoformat(),
                "period_end": (end_exclusive - timedelta(days=1)).isoformat(),
            }
        )
    return charts
