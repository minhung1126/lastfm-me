from __future__ import annotations

import math
import statistics
from collections import Counter, defaultdict
from datetime import date, timedelta
from functools import partial
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from ...analysis.recap import (
    find_bin,
    forgotten_favorites,
    listening_status_series,
    longest_active_streak,
    memorable_day_rows,
    period_bins,
    recap_metrics,
    reunion_items,
)
from ...periods import format_range, local_date, local_datetime, period_records
from ...scrobbles import album_key, artist_key, track_key
from ...svg import escape as esc, render_empty_chart as _render_empty_chart, truncate, write_svg
from ...theme import GRID, MUTED, TEXT


render_empty = partial(_render_empty_chart, corner_radius=10)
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
        render_empty(path, "你的音樂主角", f"{format_range(start, end_exclusive)} · {period_label}")
        return

    metrics = recap_metrics(selected, timezone)
    per_day = Counter(local_date(record, timezone) for record in selected)
    busiest_day, busiest_count = sorted(per_day.items(), key=lambda item: (-item[1], item[0]))[0]
    streak = longest_active_streak(set(per_day))

    artist_counts: Counter[str] = Counter()
    artist_labels: dict[str, str] = {}
    album_counts: Counter[str] = Counter()
    album_labels: dict[str, str] = {}
    track_counts: Counter[str] = Counter()
    track_labels: dict[str, str] = {}
    for record in selected:
        if item := artist_key(record):
            artist_counts[item[0]] += 1
            artist_labels[item[0]] = item[1]
        if item := album_key(record):
            album_counts[item[0]] += 1
            album_labels[item[0]] = item[1]
        if item := track_key(record):
            track_counts[item[0]] += 1
            track_labels[item[0]] = item[1]

    top_artist_key, top_artist_count = artist_counts.most_common(1)[0] if artist_counts else ("", 0)
    top_album_key, top_album_count = album_counts.most_common(1)[0] if album_counts else ("", 0)
    top_track_key, top_track_count = track_counts.most_common(1)[0] if track_counts else ("", 0)
    top_artist = artist_labels.get(top_artist_key, "沒有可用歌手資料")
    top_album = album_labels.get(top_album_key, "沒有可用專輯資料")
    top_track = track_labels.get(top_track_key, "沒有可用歌曲資料")

    width = 1000
    height = 420
    body = [
        f'<text x="32" y="52" class="title" fill="{TEXT}">你的音樂主角</text>',
        f'<text x="32" y="80" class="subtitle">{esc(format_range(start, end_exclusive))} · {esc(period_label)}</text>',
        f'<rect x="32" y="110" width="590" height="214" rx="14" fill="var(--card-bg)" stroke="{GRID}"/>',
        f'<text x="56" y="143" class="small">TOP ARTIST</text>',
        f'<text x="56" y="190" style="font-size:36px;font-weight:800;fill:var(--text)">{esc(truncate(top_artist, 30))}</text>',
        f'<text x="56" y="219" class="subtitle">{top_artist_count:,} scrobbles · 這段時間最常陪著你</text>',
        f'<text x="56" y="264" class="small">TOP TRACK</text>',
        f'<text x="160" y="264" class="label">{esc(truncate(top_track, 46))} · {top_track_count:,} 次</text>',
        f'<text x="56" y="298" class="small">TOP ALBUM</text>',
        f'<text x="160" y="298" class="label">{esc(truncate(top_album, 46))} · {top_album_count:,} 次</text>',
        f'<rect x="642" y="110" width="326" height="214" rx="14" fill="var(--card-bg)" stroke="{GRID}"/>',
        f'<text x="666" y="143" class="small">這段時間</text>',
        f'<text x="666" y="181" class="metric">{metrics["scrobbles"]:,}</text>',
        f'<text x="666" y="203" class="small">scrobbles</text>',
        f'<text x="812" y="181" class="metric">{metrics["active_days"]}</text>',
        f'<text x="812" y="203" class="small">活躍日</text>',
        f'<text x="666" y="252" class="metric">{metrics["replay_rate"]}%</text>',
        f'<text x="666" y="274" class="small">重播率</text>',
        f'<text x="812" y="252" class="metric">{busiest_day.strftime("%m-%d")}</text>',
        f'<text x="812" y="274" class="small">最忙碌日 · {busiest_count} 次</text>',
        f'<text x="32" y="362" class="label">你聽過 {metrics["artists"]:,} 位歌手、{metrics["tracks"]:,} 首歌、{metrics["albums"]:,} 張專輯；最長連續活躍 {streak} 天。</text>',
        '<text x="32" y="397" class="small">所有數字只使用已保存的 scrobble；不以播放筆數推估實際聆聽分鐘</text>',
    ]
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


def render_artist_timeline(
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
        if item := artist_key(record):
            totals[item[0]] += 1
            labels[item[0]] = item[1]

    top_keys = [key for key, _ in totals.most_common(5)]
    if not top_keys:
        render_empty(path, "歌手時間線", f"{format_range(start, end_exclusive)} · {period_label}")
        return

    bins, bin_label = period_bins(start, end_exclusive)
    bin_counts = [Counter() for _ in bins]
    for record in selected:
        item = artist_key(record)
        index = find_bin(local_date(record, timezone), bins)
        if item and index is not None:
            bin_counts[index][item[0]] += 1
            labels[item[0]] = item[1]

    champions: list[str | None] = []
    ranks: dict[str, list[int]] = {key: [] for key in top_keys}
    for counts in bin_counts:
        ranked = sorted(counts, key=lambda key: (-counts[key], labels.get(key, key)))
        champions.append(ranked[0] if ranked else None)
        positions = {key: index + 1 for index, key in enumerate(ranked)}
        for key in top_keys:
            ranks[key].append(min(6, positions.get(key, 6)))

    champion_keys = [key for key in champions if key]
    color_order = top_keys + [key for key in champion_keys if key not in top_keys]
    color_for = {key: COLORS[index % len(COLORS)] for index, key in enumerate(dict.fromkeys(color_order))}
    win_counts = Counter(champion_keys)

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
    height = 560
    left = 72
    right = 250
    strip_y = 112
    strip_h = 34
    slot = (width - 64) / max(1, len(bins))
    top = 205
    bottom = 90
    plot_width = width - left - right
    plot_height = height - top - bottom
    body = [
        f'<text x="32" y="52" class="title" fill="{TEXT}">歌手時間線</text>',
        f'<text x="32" y="80" class="subtitle">{esc(format_range(start, end_exclusive))} · 冠軍色帶 + {esc(bin_label)}排名 · {esc(period_label)}</text>',
    ]

    for index, key in enumerate(champions):
        x = 32 + index * slot
        color = color_for.get(key, "var(--grid)") if key else "var(--grid)"
        label = labels.get(key, "沒有播放") if key else "沒有播放"
        body.append(
            f'<rect x="{x:.1f}" y="{strip_y}" width="{slot + 0.5:.1f}" height="{strip_h}" fill="{color}">'
            f'<title>{bins[index][0].isoformat()}：{esc(label)}</title></rect>'
        )

    for rank in range(1, 7):
        y = top + (rank - 1) * plot_height / 5
        rank_label = f"#{rank}" if rank <= 5 else "榜外"
        body.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" stroke="{GRID}"/>')
        body.append(f'<text x="{left - 12}" y="{y + 4:.1f}" text-anchor="end" class="small">{rank_label}</text>')

    for artist_index, key in enumerate(top_keys):
        color = color_for[key]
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
        legend_y = top + artist_index * 38
        body.append(f'<rect x="{width - right + 26}" y="{legend_y - 11}" width="14" height="14" rx="4" fill="{color}"/>')
        body.append(
            f'<text x="{width - right + 50}" y="{legend_y}" class="label">'
            f'{esc(truncate(labels[key], 22))} · {totals[key]} 次 · {win_counts[key]} 冠</text>'
        )

    label_step = max(1, math.ceil(len(bins) / 8))
    for index, (bin_start, _) in enumerate(bins):
        if index % label_step and index != len(bins) - 1:
            continue
        x = left + plot_width * index / max(1, len(bins) - 1)
        body.append(f'<text x="{x:.1f}" y="{height - 48}" text-anchor="middle" class="small">{bin_start.strftime("%m-%d")}</text>')

    dynasty_text = (
        f"最長連霸：{labels.get(longest_key, '—')} · {longest_run} 期"
        if longest_key
        else "沒有連霸紀錄"
    )
    body.append(f'<text x="32" y="{height - 18}" class="small">{esc(dynasty_text)}；只追蹤期間總播放前五名的排名線</text>')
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
