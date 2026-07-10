#!/usr/bin/env python3
"""Generate SVG charts and README sections from stored Last.fm scrobbles."""

from __future__ import annotations

import argparse
import html
import json
import math
import os
from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from recap_charts import generate_recap_charts_for_period


DATA_PATH = Path("data/scrobbles.jsonl")
CHARTS_DIR = Path("charts")
README_PATH = Path("README.md")
PERIOD_PAGES_DIRNAME = "periods"

WINDOWS = [1, 7, 14, 30, 90, 365]
TOP_LIMITS = {1: 10, 7: 15, 14: 15, 30: 20, 90: 25, 365: 30}
ENTITY_LABELS = {
    "tracks": "歌曲",
    "albums": "專輯",
    "artists": "歌手",
}
ENTITY_COLORS = {
    "tracks": "#dc2626",
    "albums": "#0f766e",
    "artists": "#7c3aed",
}
SERIES_COLORS = [
    "#dc2626",
    "#2563eb",
    "#16a34a",
    "#9333ea",
    "#ea580c",
    "#0891b2",
    "#be123c",
    "#4d7c0f",
]
HEAT_COLORS = [
    "var(--heat-c0)",
    "var(--heat-c1)",
    "var(--heat-c2)",
    "var(--heat-c3)",
    "var(--heat-c4)",
]

RECAP_PAGE_CHARTS = [
    ("recap-overview-365d.svg", "Recap 總覽"),
    ("artist-sprint-365d.svg", "Top 歌手冠軍爭奪戰"),
    ("period-comparison-365d.svg", "本期 vs 上期"),
    ("weekly-listening-clock-365d.svg", "一週音樂作息"),
    ("memorable-days-365d.svg", "五個值得記住的日子"),
    ("listening-status-365d.svg", "初見、重逢、長情"),
    ("track-relationship-365d.svg", "一首歌與你的關係"),
    ("reunion-radar-365d.svg", "重逢雷達"),
    ("forgotten-favorites-365d.svg", "被遺忘的前期愛歌"),
    ("artist-dynasty-365d.svg", "歌手王朝"),
]

FONT_STACK = "Inter, Segoe UI, Noto Sans TC, Helvetica, Arial, sans-serif"
TEXT = "var(--text)"
MUTED = "var(--muted)"
GRID = "var(--grid)"
BACKGROUND = "var(--bg)"


def esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def slug_window(days: int) -> str:
    return "1d" if days == 1 else f"{days}d"


def window_label(days: int) -> str:
    return "昨日" if days == 1 else f"前 {days} 天"


def top_limit_for_days(days: int) -> int:
    if days in TOP_LIMITS:
        return TOP_LIMITS[days]
    if days <= 7:
        return 15
    if days <= 31:
        return 20
    if days <= 92:
        return 25
    return 30


def format_date_range(start: date, end_exclusive: date) -> str:
    end = end_exclusive - timedelta(days=1)
    if start == end:
        return start.isoformat()
    return f"{start.isoformat()} 至 {end.isoformat()}"


def truncate(value: str, max_chars: int) -> str:
    value = " ".join(value.split())
    if len(value) <= max_chars:
        return value
    return value[: max(1, max_chars - 1)].rstrip() + "…"


def read_scrobbles(path: Path) -> list[dict[str, Any]]:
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
            if "uts" in record:
                records.append(record)
    return records


def local_date(record: dict[str, Any], timezone: ZoneInfo) -> date:
    uts = int(record.get("uts") or 0)
    return datetime.fromtimestamp(uts, UTC).astimezone(timezone).date()


def normalize_name(value: Any) -> str:
    return " ".join(str(value or "").split())


def entity_key(record: dict[str, Any], entity: str) -> tuple[str, str] | None:
    artist = normalize_name(record.get("artist"))
    album = normalize_name(record.get("album"))
    track = normalize_name(record.get("track"))

    if entity == "artists":
        if not artist:
            return None
        return (artist.casefold(), artist)

    if entity == "albums":
        if not artist or not album:
            return None
        key = f"{artist.casefold()}\x1f{album.casefold()}"
        return (key, f"{album} - {artist}")

    if entity == "tracks":
        if not artist or not track:
            return None
        key = f"{artist.casefold()}\x1f{track.casefold()}"
        return (key, f"{track} - {artist}")

    raise ValueError(f"Unknown entity: {entity}")


def filter_window(
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    start: date,
    end_exclusive: date,
) -> list[dict[str, Any]]:
    return [
        record
        for record in records
        if start <= local_date(record, timezone) < end_exclusive
    ]


def aggregate_top(
    records: list[dict[str, Any]],
    entity: str,
    timezone: ZoneInfo,
    start: date,
    end_exclusive: date,
    limit: int,
) -> tuple[list[tuple[str, int]], int, int]:
    counts: Counter[str] = Counter()
    labels: dict[str, str] = {}
    total = 0
    ranked_total = 0

    for record in records:
        played_on = local_date(record, timezone)
        if not (start <= played_on < end_exclusive):
            continue
        total += 1
        key_label = entity_key(record, entity)
        if key_label is None:
            continue
        ranked_total += 1
        key, label = key_label
        counts[key] += 1
        labels[key] = label

    items = sorted(
        ((labels[key], count) for key, count in counts.items()),
        key=lambda item: (-item[1], item[0].casefold()),
    )
    return items[:limit], total, ranked_total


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
            "  --heat-c0: #ebedf0;",
            "  --heat-c1: #fecaca;",
            "  --heat-c2: #f87171;",
            "  --heat-c3: #ef4444;",
            "  --heat-c4: #991b1b;",
            "  --heat-empty: #f8fafc;",
            "  --line-stroke: #dc2626;",
            "  --line-fill: #fee2e2;",
            "}",
            "@media (prefers-color-scheme: dark) {",
            "  :root {",
            "    --bg: #0d1117;",
            "    --text: #c9d1d9;",
            "    --muted: #8b949e;",
            "    --grid: #30363d;",
            "    --card-bg: #161b22;",
            "    --heat-c0: #161b22;",
            "    --heat-c1: #3b1818;",
            "    --heat-c2: #6f1d1d;",
            "    --heat-c3: #b91c1c;",
            "    --heat-c4: #f87171;",
            "    --heat-empty: #161b22;",
            "    --line-stroke: #f87171;",
            "    --line-fill: #450a0a;",
            "  }",
            "}",
            f"text {{ font-family: {FONT_STACK}; fill: var(--text); }}",
            ".title { font-size: 28px; font-weight: 750; fill: var(--text); }",
            ".subtitle { font-size: 15px; fill: var(--muted); }",
            ".label { font-size: 14px; fill: var(--text); }",
            ".small { font-size: 12px; fill: var(--muted); }",
            "</style>",
            f'<rect width="{width}" height="{height}" rx="0" fill="{BACKGROUND}"/>',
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


def render_empty_chart(
    path: Path,
    title: str,
    subtitle: str,
    message: str = "目前沒有足夠資料",
) -> None:
    width = 1000
    height = 260
    body = [
        f'<text x="32" y="52" class="title" fill="{TEXT}">{esc(title)}</text>',
        f'<text x="32" y="80" class="subtitle">{esc(subtitle)}</text>',
        f'<rect x="32" y="112" width="{width - 64}" height="96" rx="8" fill="var(--card-bg)" stroke="{GRID}"/>',
        f'<text x="{width / 2}" y="165" text-anchor="middle" class="label" fill="{MUTED}">'
        f"{esc(message)}</text>",
    ]
    write_svg(path, width, height, body)


def scrobble_summary(total_scrobbles: int, ranked_scrobbles: int) -> str:
    if total_scrobbles == ranked_scrobbles:
        return f"{total_scrobbles} scrobbles"
    return f"可排名 {ranked_scrobbles} / 總播放 {total_scrobbles} scrobbles"


def render_bar_chart(
    path: Path,
    title: str,
    subtitle: str,
    items: list[tuple[str, int]],
    total_scrobbles: int,
    ranked_scrobbles: int,
    accent: str,
    empty_message: str = "目前沒有足夠資料",
) -> None:
    summary = scrobble_summary(total_scrobbles, ranked_scrobbles)
    if not items:
        message = empty_message if total_scrobbles and not ranked_scrobbles else "目前沒有足夠資料"
        render_empty_chart(path, title, f"{subtitle} · {summary}", message)
        return

    width = 1000
    top = 112
    left = 360
    right = 96
    row_height = 30
    bottom = 58
    height = top + row_height * len(items) + bottom
    chart_width = width - left - right
    max_value = max(count for _, count in items)

    body = [
        f'<text x="32" y="52" class="title" fill="{TEXT}">{esc(title)}</text>',
        f'<text x="32" y="80" class="subtitle">{esc(subtitle)} · {esc(summary)}</text>',
        f'<line x1="{left}" y1="{top - 18}" x2="{left}" y2="{height - bottom + 8}" stroke="{GRID}"/>',
    ]

    for index, (label, count) in enumerate(items, start=1):
        y = top + (index - 1) * row_height
        bar_width = 0 if max_value == 0 else round((count / max_value) * chart_width, 1)
        body.extend(
            [
                f'<text x="32" y="{y + 17}" class="label">{esc(str(index).rjust(2))}. '
                f"{esc(truncate(label, 42))}</text>",
                f'<rect x="{left}" y="{y + 3}" width="{bar_width}" height="18" rx="4" '
                f'fill="{accent}"/>',
                f'<text x="{left + bar_width + 10}" y="{y + 17}" class="label" '
                f'font-weight="650">{count}</text>',
            ]
        )

    body.append(
        f'<text x="32" y="{height - 22}" class="small">Top {len(items)} · 橫向長條越長代表播放次數越多</text>'
    )
    write_svg(path, width, height, body)


def render_top_charts_for_period(
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    output_dir: Path,
    start: date,
    end_exclusive: date,
    title_prefix: str,
    top_limit: int,
    filenames: dict[str, str] | None = None,
    entities: list[str] | None = None,
    relative_manifest_paths: bool = False,
) -> list[dict[str, Any]]:
    charts: list[dict[str, Any]] = []
    chart_entities = entities if entities is not None else list(ENTITY_LABELS)
    for entity in chart_entities:
        label = ENTITY_LABELS[entity]
        filename = filenames.get(entity, f"top-{entity}.svg") if filenames else f"top-{entity}.svg"
        path = output_dir / filename
        items, total_scrobbles, ranked_scrobbles = aggregate_top(
            records=records,
            entity=entity,
            timezone=timezone,
            start=start,
            end_exclusive=end_exclusive,
            limit=top_limit,
        )
        render_bar_chart(
            path=path,
            title=f"{title_prefix} Top {label}",
            subtitle=format_date_range(start, end_exclusive),
            items=items,
            total_scrobbles=total_scrobbles,
            ranked_scrobbles=ranked_scrobbles,
            accent=ENTITY_COLORS[entity],
            empty_message="沒有可用專輯資料" if entity == "albums" else "目前沒有足夠資料",
        )
        charts.append(
            {
                "path": filename if relative_manifest_paths else str(path).replace("\\", "/"),
                "type": "bar",
                "entity": entity,
                "items": len(items),
                "total_scrobbles": total_scrobbles,
                "ranked_scrobbles": ranked_scrobbles,
            }
        )
    return charts


def daily_counts(
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    start: date,
    end_exclusive: date,
) -> dict[date, int]:
    counts = {start + timedelta(days=offset): 0 for offset in range((end_exclusive - start).days)}
    for record in records:
        played_on = local_date(record, timezone)
        if start <= played_on < end_exclusive:
            counts[played_on] += 1
    return counts


def line_chart_label_offsets(days: int, max_labels: int = 6) -> list[int]:
    label_count = min(max_labels, days)
    if label_count <= 1:
        return [0]
    return sorted(
        {round(index * (days - 1) / (label_count - 1)) for index in range(label_count)}
    )


def render_daily_line_chart_for_period(
    path: Path,
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    start: date,
    end_exclusive: date,
    title: str = "每日 scrobble 數",
    subtitle_suffix: str = "",
    footer: str | None = None,
    max_labels: int = 6,
) -> None:
    counts = daily_counts(records, timezone, start, end_exclusive)
    dates = sorted(counts)
    values = [counts[day] for day in dates]
    days = max(1, (end_exclusive - start).days)

    width = 1000
    height = 390
    left = 64
    right = 32
    top = 92
    bottom = 86
    plot_width = width - left - right
    plot_height = height - top - bottom
    max_value = max(values) if values else 0
    y_max = max(5, int(math.ceil(max_value / 5) * 5))

    subtitle = format_date_range(start, end_exclusive)
    if subtitle_suffix:
        subtitle = f"{subtitle} · {subtitle_suffix}"
    body = [
        f'<text x="32" y="52" class="title" fill="{TEXT}">{esc(title)}</text>',
        f'<text x="32" y="80" class="subtitle">{esc(subtitle)}</text>',
    ]

    for tick in range(0, 6):
        value = round(y_max * tick / 5)
        y = top + plot_height - (plot_height * tick / 5)
        body.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" stroke="{GRID}"/>')
        body.append(
            f'<text x="{left - 10}" y="{y + 4:.1f}" text-anchor="end" class="small">{value}</text>'
        )

    if dates:
        points = []
        for index, value in enumerate(values):
            x = left + (plot_width * index / max(1, len(values) - 1))
            y = top + plot_height - (plot_height * value / y_max)
            points.append((x, y))
        point_text = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
        area_text = (
            f"{left:.1f},{top + plot_height:.1f} "
            + point_text
            + f" {width - right:.1f},{top + plot_height:.1f}"
        )
        body.append(f'<polygon points="{area_text}" fill="var(--line-fill)" opacity="0.72"/>')
        body.append(
            f'<polyline points="{point_text}" fill="none" stroke="var(--line-stroke)" stroke-width="2.5" '
            'stroke-linejoin="round" stroke-linecap="round"/>'
        )

    for offset in line_chart_label_offsets(days, max_labels=max_labels):
        day = start + timedelta(days=offset)
        if day >= end_exclusive:
            continue
        x = left + (plot_width * offset / max(1, days - 1))
        body.append(f'<text x="{x:.1f}" y="{height - 44}" text-anchor="middle" class="small">{day.strftime("%m-%d")}</text>')

    if footer is None:
        footer = "每個點代表一個本地日的播放次數"
    body.append(f'<text x="32" y="{height - 18}" class="small">{esc(footer)}</text>')
    write_svg(path, width, height, body)


def render_daily_line_chart(
    path: Path,
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    today: date,
) -> None:
    start = today - timedelta(days=365)
    render_daily_line_chart_for_period(
        path=path,
        records=records,
        timezone=timezone,
        start=start,
        end_exclusive=today,
        subtitle_suffix="前 365 天",
        max_labels=5,
    )


def heat_color(value: int, max_value: int) -> str:
    if value <= 0:
        return HEAT_COLORS[0]
    ratio = value / max(1, max_value)
    if ratio < 0.25:
        return HEAT_COLORS[1]
    if ratio < 0.5:
        return HEAT_COLORS[2]
    if ratio < 0.75:
        return HEAT_COLORS[3]
    return HEAT_COLORS[4]


def render_calendar_heatmap(
    path: Path,
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    today: date,
) -> None:
    start = today - timedelta(days=365)
    end_exclusive = today
    counts = daily_counts(records, timezone, start, end_exclusive)
    max_value = max(counts.values()) if counts else 0

    grid_start = start - timedelta(days=start.weekday())
    grid_end = end_exclusive + timedelta(days=(6 - (end_exclusive - timedelta(days=1)).weekday()))
    total_days = (grid_end - grid_start).days
    columns = math.ceil(total_days / 7)

    cell = 13
    gap = 4
    left = 64
    top = 126
    width = left + columns * (cell + gap) + 42
    grid_height = 7 * cell + 6 * gap
    legend_gap = 30
    legend_height = 20
    height = top + grid_height + legend_gap + legend_height + 32

    body = [
        f'<text x="32" y="52" class="title" fill="{TEXT}">年度聽歌熱度</text>',
        f'<text x="32" y="80" class="subtitle">{format_date_range(start, end_exclusive)} · 顏色越深代表當日越常聽</text>',
    ]

    for row, label in [(0, "Mon"), (2, "Wed"), (4, "Fri"), (6, "Sun")]:
        y = top + row * (cell + gap) + 10
        body.append(f'<text x="32" y="{y}" class="small">{label}</text>')

    month_seen: set[tuple[int, int]] = set()
    for offset in range(total_days):
        day = grid_start + timedelta(days=offset)
        column = offset // 7
        row = day.weekday()
        x = left + column * (cell + gap)
        y = top + row * (cell + gap)
        value = counts.get(day, 0)
        in_range = start <= day < end_exclusive
        fill = heat_color(value, max_value) if in_range else "var(--heat-empty)"
        body.append(
            f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="3" fill="{fill}">'
            f"<title>{day.isoformat()}: {value} scrobbles</title></rect>"
        )
        if in_range and day.day <= 7:
            month_key = (day.year, day.month)
            if month_key not in month_seen:
                month_seen.add(month_key)
                body.append(
                    f'<text x="{x}" y="{top - 18}" class="small">{day.strftime("%b")}</text>'
                )

    legend_x = width - 220
    legend_y = top + grid_height + legend_gap
    body.append(f'<text x="{legend_x}" y="{legend_y + 11}" class="small">Less</text>')
    for index, color in enumerate(HEAT_COLORS):
        x = legend_x + 42 + index * (cell + gap)
        body.append(f'<rect x="{x}" y="{legend_y}" width="{cell}" height="{cell}" rx="3" fill="{color}"/>')
    body.append(f'<text x="{legend_x + 142}" y="{legend_y + 11}" class="small">More</text>')

    write_svg(path, width, height, body)


def render_artist_trend(
    path: Path,
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    today: date,
) -> None:
    start = today - timedelta(days=90)
    end_exclusive = today
    window_records = filter_window(records, timezone, start, end_exclusive)
    artist_totals: Counter[str] = Counter()
    labels: dict[str, str] = {}

    for record in window_records:
        key_label = entity_key(record, "artists")
        if key_label is None:
            continue
        key, label = key_label
        artist_totals[key] += 1
        labels[key] = label

    top_artists = [key for key, _ in artist_totals.most_common(8)]
    if not top_artists:
        render_empty_chart(path, "Top 歌手趨勢", f"{format_date_range(start, end_exclusive)} · 前 90 天")
        return

    bins: list[tuple[date, date]] = []
    cursor = start
    while cursor < end_exclusive:
        bin_end = min(end_exclusive, cursor + timedelta(days=7))
        bins.append((cursor, bin_end))
        cursor = bin_end

    series: dict[str, list[int]] = {artist: [0 for _ in bins] for artist in top_artists}
    for record in window_records:
        played_on = local_date(record, timezone)
        key_label = entity_key(record, "artists")
        if key_label is None:
            continue
        key, _ = key_label
        if key not in series:
            continue
        bin_index = min(len(bins) - 1, (played_on - start).days // 7)
        series[key][bin_index] += 1

    max_value = max(max(values) for values in series.values())
    y_max = max(5, int(math.ceil(max_value / 5) * 5))
    width = 1000
    height = 480
    left = 64
    right = 248
    top = 92
    bottom = 88
    plot_width = width - left - right
    plot_height = height - top - bottom

    body = [
        f'<text x="32" y="52" class="title" fill="{TEXT}">Top 歌手趨勢</text>',
        f'<text x="32" y="80" class="subtitle">{format_date_range(start, end_exclusive)} · 每 7 天彙總一次</text>',
    ]

    for tick in range(0, 6):
        value = round(y_max * tick / 5)
        y = top + plot_height - (plot_height * tick / 5)
        body.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" stroke="{GRID}"/>')
        body.append(f'<text x="{left - 10}" y="{y + 4:.1f}" text-anchor="end" class="small">{value}</text>')

    for index, artist_key in enumerate(top_artists):
        values = series[artist_key]
        color = SERIES_COLORS[index % len(SERIES_COLORS)]
        points = []
        for bin_index, value in enumerate(values):
            x = left + (plot_width * bin_index / max(1, len(bins) - 1))
            y = top + plot_height - (plot_height * value / y_max)
            points.append((x, y))
        point_text = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
        body.append(
            f'<polyline points="{point_text}" fill="none" stroke="{color}" stroke-width="2.4" '
            'stroke-linejoin="round" stroke-linecap="round"/>'
        )
        for x, y in points:
            body.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{color}"/>')
        legend_y = top + index * 28
        body.append(f'<rect x="{width - right + 28}" y="{legend_y - 10}" width="12" height="12" rx="3" fill="{color}"/>')
        body.append(
            f'<text x="{width - right + 48}" y="{legend_y}" class="label">'
            f"{esc(truncate(labels[artist_key], 23))}</text>"
        )

    for index, (bin_start, _) in enumerate(bins):
        if index % 3 != 0 and index != len(bins) - 1:
            continue
        x = left + (plot_width * index / max(1, len(bins) - 1))
        body.append(f'<text x="{x:.1f}" y="{height - 48}" text-anchor="middle" class="small">{bin_start.strftime("%m-%d")}</text>')

    body.append(f'<text x="32" y="{height - 18}" class="small">線越高代表該週播放該歌手越多</text>')
    write_svg(path, width, height, body)


def chart_link(filename: str, asset_base_url: str) -> str:
    base = asset_base_url.rstrip("/")
    if not base:
        return f"charts/{filename}"
    base_path, separator, query = base.partition("?")
    url = f"{base_path}/{filename}"
    if separator:
        url = f"{url}?{query}"
    return url


def period_page_link(
    days: int,
    page_base_url: str = "",
    *,
    from_period_page: bool = False,
) -> str:
    filename = f"{slug_window(days)}.md"
    base = page_base_url.rstrip("/")
    if base:
        return f"{base}/{filename}"
    if from_period_page:
        return filename
    return f"{PERIOD_PAGES_DIRNAME}/{filename}"


def build_period_navigation(
    page_base_url: str = "",
    *,
    from_period_page: bool = False,
) -> str:
    links = [
        f"[{window_label(days)}]({period_page_link(days, page_base_url, from_period_page=from_period_page)})"
        for days in WINDOWS
    ]
    return " · ".join(links)


def build_period_page(
    days: int,
    generated_at: datetime,
    timezone_name: str,
    asset_base_url: str = "",
    page_base_url: str = "",
) -> str:
    if days not in WINDOWS:
        raise ValueError(f"Unsupported period: {days}")

    chart_base = asset_base_url or "../charts"
    end_exclusive = generated_at.date()
    start = end_exclusive - timedelta(days=days)
    label = window_label(days)
    lines = [
        f"# {label}的聆聽紀錄",
        "",
        f"_統計期間：{format_date_range(start, end_exclusive)}；更新時間：{generated_at.strftime('%Y-%m-%d %H:%M:%S')} ({timezone_name})_",
        "",
        build_period_navigation(page_base_url, from_period_page=True),
        "",
        "[← 回到總目錄](../README.md)",
        "",
        "## Top 歌曲",
        "",
        f"![{label} Top 歌曲]({chart_link(f'top-tracks-{slug_window(days)}.svg', chart_base)})",
        "",
        "## Top 專輯",
        "",
        f"![{label} Top 專輯]({chart_link(f'top-albums-{slug_window(days)}.svg', chart_base)})",
        "",
        "## Top 歌手",
        "",
        f"![{label} Top 歌手]({chart_link(f'top-artists-{slug_window(days)}.svg', chart_base)})",
        "",
    ]

    return "\n".join(lines).rstrip() + "\n"


def write_period_pages(
    pages_dir: Path,
    generated_at: datetime,
    timezone_name: str,
    asset_base_url: str = "",
    page_base_url: str = "",
) -> list[Path]:
    pages_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for days in WINDOWS:
        path = pages_dir / f"{slug_window(days)}.md"
        path.write_text(
            build_period_page(
                days,
                generated_at,
                timezone_name,
                asset_base_url,
                page_base_url,
            ),
            encoding="utf-8",
            newline="\n",
        )
        paths.append(path)
    return paths


def build_readme_section(
    generated_at: datetime,
    timezone_name: str,
    asset_base_url: str = "",
    page_base_url: str = "",
) -> str:
    lines = [
        "<!-- LASTFM-CHARTS:START -->",
        f"_更新時間：{generated_at.strftime('%Y-%m-%d %H:%M:%S')} ({timezone_name})_",
        "",
        "## 總覽",
        "",
        f"![每日 scrobble 數]({chart_link('daily-scrobbles-365d.svg', asset_base_url)})",
        "",
        f"![年度聽歌熱度]({chart_link('calendar-heatmap-365d.svg', asset_base_url)})",
        "",
        f"![Top 歌手趨勢]({chart_link('top-artists-trend-90d.svg', asset_base_url)})",
        "",
        "## Recap 分析",
        "",
    ]

    for filename, alt_text in RECAP_PAGE_CHARTS:
        lines.extend([f"![{alt_text}]({chart_link(filename, asset_base_url)})", ""])

    lines.extend(
        [
            "## 依期間查看",
            "",
            "每頁集中同一期間的歌曲、專輯與歌手排行。",
            "",
            build_period_navigation(page_base_url),
            "",
        ]
    )

    lines.append("<!-- LASTFM-CHARTS:END -->")
    return "\n".join(lines)


def update_readme(path: Path, section: str) -> None:
    if path.exists():
        content = path.read_text(encoding="utf-8")
    else:
        content = "\n".join(
            [
                "# lastfm-me",
                "",
                "每日從 Last.fm 抓取 scrobble，累積在此 repository，並產生歌曲、專輯、歌手排行榜與總覽圖。",
                "",
                "設定方式請看 [docs/development.md](docs/development.md)，圖表定義請看 [docs/chart-design.md](docs/chart-design.md)。",
                "",
                "<!-- LASTFM-CHARTS:START -->",
                "<!-- LASTFM-CHARTS:END -->",
                "",
            ]
        )

    start_marker = "<!-- LASTFM-CHARTS:START -->"
    end_marker = "<!-- LASTFM-CHARTS:END -->"
    if start_marker in content and end_marker in content:
        before = content.split(start_marker, 1)[0].rstrip()
        after = content.split(end_marker, 1)[1].lstrip()
        new_content = before + "\n\n" + section + "\n"
        if after:
            new_content += "\n" + after
    else:
        new_content = content.rstrip() + "\n\n" + section + "\n"

    path.write_text(new_content, encoding="utf-8", newline="\n")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data",
        default=os.environ.get("LASTFM_DATA_PATH", str(DATA_PATH)),
        help="JSONL data path. Defaults to data/scrobbles.jsonl.",
    )
    parser.add_argument(
        "--charts-dir",
        default=os.environ.get("LASTFM_CHARTS_DIR", str(CHARTS_DIR)),
        help="Directory for SVG output. Defaults to charts.",
    )
    parser.add_argument(
        "--readme",
        default=os.environ.get("LASTFM_README_PATH", str(README_PATH)),
        help="README path to update. Defaults to README.md.",
    )
    parser.add_argument(
        "--timezone",
        default=os.environ.get("LASTFM_TIMEZONE", "Asia/Taipei"),
        help="IANA timezone for daily windows. Defaults to Asia/Taipei.",
    )
    parser.add_argument(
        "--asset-base-url",
        default=os.environ.get("LASTFM_CHART_ASSET_BASE_URL", ""),
        help=(
            "Base URL for chart links written to README. "
            "Defaults to local charts/ paths."
        ),
    )
    parser.add_argument(
        "--pages-dir",
        default=os.environ.get("LASTFM_PERIOD_PAGES_DIR"),
        help=(
            "Directory for period Markdown pages. "
            "Defaults to a periods/ directory beside README."
        ),
    )
    parser.add_argument(
        "--page-base-url",
        default=os.environ.get("LASTFM_PERIOD_PAGE_BASE_URL", ""),
        help="Optional base URL for period page links written to README and pages.",
    )
    parser.add_argument(
        "--source-commit",
        default=os.environ.get("LASTFM_SOURCE_COMMIT", ""),
        help="Source commit used to generate the output. Defaults to unknown.",
    )
    return parser.parse_args()


def build_manifest(
    generated_at: datetime,
    timezone_name: str,
    record_count: int,
    source_commit: str,
) -> dict[str, Any]:
    return {
        "generated_at": generated_at.isoformat(),
        "source_commit": source_commit.strip() or "unknown",
        "timezone": timezone_name,
        "record_count": record_count,
        "charts": [],
    }


def main() -> int:
    args = parse_args()
    timezone = ZoneInfo(args.timezone)
    data_path = Path(args.data)
    charts_dir = Path(args.charts_dir)
    readme_path = Path(args.readme)
    pages_dir = Path(args.pages_dir) if args.pages_dir else readme_path.parent / PERIOD_PAGES_DIRNAME

    records = read_scrobbles(data_path)
    now_local = datetime.now(timezone)
    today = now_local.date()
    generated_at = now_local.replace(microsecond=0)

    manifest = build_manifest(
        generated_at,
        args.timezone,
        len(records),
        args.source_commit,
    )

    for entity in ENTITY_LABELS:
        for days in WINDOWS:
            start = today - timedelta(days=days)
            end_exclusive = today
            filename = f"top-{entity}-{slug_window(days)}.svg"
            [chart] = render_top_charts_for_period(
                records=records,
                timezone=timezone,
                output_dir=charts_dir,
                start=start,
                end_exclusive=end_exclusive,
                title_prefix=window_label(days),
                top_limit=top_limit_for_days(days),
                filenames={entity: filename},
                entities=[entity],
            )
            chart["window_days"] = days
            manifest["charts"].append(chart)

    render_daily_line_chart(charts_dir / "daily-scrobbles-365d.svg", records, timezone, today)
    render_calendar_heatmap(charts_dir / "calendar-heatmap-365d.svg", records, timezone, today)
    render_artist_trend(charts_dir / "top-artists-trend-90d.svg", records, timezone, today)
    manifest["charts"].extend(
        [
            {"path": str(charts_dir / "daily-scrobbles-365d.svg").replace("\\", "/"), "type": "line"},
            {"path": str(charts_dir / "calendar-heatmap-365d.svg").replace("\\", "/"), "type": "heatmap"},
            {"path": str(charts_dir / "top-artists-trend-90d.svg").replace("\\", "/"), "type": "trend"},
        ]
    )
    manifest["charts"].extend(
        generate_recap_charts_for_period(
            records=records,
            timezone=timezone,
            output_dir=charts_dir,
            start=today - timedelta(days=365),
            end_exclusive=today,
            period_label="前 365 天",
            filename_suffix="-365d",
        )
    )

    charts_dir.mkdir(parents=True, exist_ok=True)
    period_pages = write_period_pages(
        pages_dir,
        generated_at,
        args.timezone,
        args.asset_base_url,
        args.page_base_url,
    )
    manifest["period_pages"] = [path.name for path in period_pages]
    (charts_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    update_readme(
        readme_path,
        build_readme_section(
            generated_at,
            args.timezone,
            args.asset_base_url,
            args.page_base_url,
        ),
    )
    print(
        f"Generated {len(manifest['charts'])} charts in {charts_dir} "
        f"and {len(period_pages)} period pages in {pages_dir}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
