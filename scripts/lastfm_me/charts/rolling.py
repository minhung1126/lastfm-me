from __future__ import annotations

import math
from collections import Counter
from datetime import date, timedelta
from functools import partial
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from ..analysis.rankings import aggregate_top, daily_counts
from ..catalog import ENTITY_COLORS, ENTITY_LABELS, HEAT_COLORS, SERIES_COLORS
from ..periods import filter_window, format_date_range, local_date
from ..scrobbles import entity_key
from ..svg import escape as esc, render_empty_chart as _render_empty_chart, truncate, write_svg
from ..theme import GRID, MUTED, TEXT


render_empty_chart = partial(_render_empty_chart, corner_radius=8)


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
