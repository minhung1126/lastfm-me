from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from ..analysis.insights import (
    artist_shift_items, comparison_context, counts_and_labels, discovery_items,
    obsession_items, overview_metrics, ranked_keys, track_lifelines,
)
from ..analysis.recap import forgotten_favorites, reunion_items
from ..catalog import SERIES_COLORS
from ..periods import format_range
from ..svg import escape, render_empty_chart, truncate, write_svg


def header(title: str, subtitle: str) -> list[str]:
    return [f'<text x="32" y="52" class="title">{escape(title)}</text>',
            f'<text x="32" y="80" class="subtitle">{escape(subtitle)}</text>']


def text(x: float, y: float, value: Any, css: str = "label", **attrs: Any) -> str:
    extra = " ".join(f'{key.replace("_", "-")}="{escape(value)}"' for key, value in attrs.items())
    return f'<text x="{x}" y="{y}" class="{css}" {extra}>{escape(value)}</text>'


def history_note(context: dict[str, Any]) -> str:
    observed = context["observed_start"]
    return f'保存資料始於 {observed.isoformat()}' if observed else '目前沒有保存的播放紀錄'


def render_statistics_overview(path: Path, records: list[dict[str, Any]], timezone: ZoneInfo,
                               start: date, end_exclusive: date, period_label: str) -> None:
    metrics = overview_metrics(records, timezone, start, end_exclusive)
    context = metrics["comparison"]
    selected = context["current"]
    if not selected:
        render_empty_chart(path, "聆聽總覽", f'{format_range(start, end_exclusive)} · {period_label}')
        return
    body = header("聆聽總覽", f'{format_range(start, end_exclusive)} · {period_label}')
    previous = len(context["previous"])
    if not context["can_compare"]:
        change = "上期資料不足，暫不比較"
    elif previous:
        change = f'較上期 {(len(selected) - previous) * 100 / previous:+.1f}%（{previous:,} 次）'
    else:
        change = "上期 0 次，百分比不適用"
    estimate = metrics["estimate"]
    cells = [
        ("播放紀錄", f'{len(selected):,}', change),
        ("每日平均", f'{metrics["daily_average"]:.1f}', f'以可見資料 {metrics["visible_days"]} 個本地日計算'),
        ("活躍日", f'{metrics["active_days"]} / {metrics["visible_days"]}', "有播放紀錄的日子／可見資料日數"),
        ("估計聆聽時數", f'{estimate["hours"]:.1f} 小時' if estimate["covered"] else "尚無曲長資料",
         f'曲長涵蓋 {estimate["coverage"]:.1f}%（{estimate["covered"]}/{estimate["total"]} 次）'),
    ]
    for index, (label, value, detail) in enumerate(cells):
        x = 32 + (index % 2) * 478
        y = 110 + (index // 2) * 116
        body.extend([f'<rect x="{x}" y="{y}" width="458" height="100" rx="12" fill="var(--card-bg)" stroke="var(--grid)"/>',
                     text(x + 20, y + 25, label, "small"), text(x + 20, y + 57, value, "metric"),
                     text(x + 20, y + 82, detail, "small")])
    for index, (entity, label) in enumerate([("artists", "TOP ARTIST"), ("tracks", "TOP TRACK"), ("albums", "TOP ALBUM")]):
        counts, labels = counts_and_labels(selected, entity)
        keys = ranked_keys(counts)
        winner = keys[0] if keys else None
        y = 375 + index * 42
        body.extend([text(32, y, label, "small"),
                     text(150, y, truncate(labels[winner], 42) if winner else "沒有可用資料"),
                     text(968, y, f'{counts[winner]} 次' if winner else "—", text_anchor="end")])
    status = metrics["status"]
    body.extend([
        text(32, 515, f'資料庫初見 {status["first"]} 次 · 相隔至少 90 天重逢 {status["reunion"]} 次 · 近期熟客 {status["familiar"]} 次', "small"),
        text(32, 541, f'{metrics["artists"]} 位歌手 · {metrics["tracks"]} 首歌 · {metrics["albums"]} 張專輯 · {history_note(context)}', "small"),
        text(32, 567, f'上期：{format_range(context["previous_start"], start)}；比較僅依保存紀錄，無法確認抓取是否有缺漏。', "small"),
        text(32, 593, '時數為已知完整曲長 × 播放紀錄，不代表實際聽滿；未知曲長不補平均值。', "small"),
    ])
    write_svg(path, 1000, 620, body)


def render_discoveries(path: Path, records: list[dict[str, Any]], timezone: ZoneInfo,
                       start: date, end_exclusive: date, period_label: str) -> None:
    artists = discovery_items(records, timezone, start, end_exclusive, "artists")
    tracks = discovery_items(records, timezone, start, end_exclusive, "tracks")
    body = header("新發現", f'{format_range(start, end_exclusive)} · {period_label}')
    for column, (label, items) in enumerate([("歌手", artists), ("歌曲", tracks)]):
        x = 32 + column * 478
        body.extend([text(x, 129, f'{len(items)} 位新歌手' if column == 0 else f'{len(items)} 首新歌曲', "metric")])
        for index, item in enumerate(items[:5]):
            y = 172 + index * 54
            body.extend([text(x, y, f'{index + 1:02d}. {truncate(item["label"], 27)}'),
                         text(x, y + 21, f'本期 {item["plays"]} 次 · 首次紀錄 {item["first_seen"].isoformat()}', "small")])
        if not items:
            body.append(text(x, 180, f'本期沒有資料庫初見{label}', "subtitle"))
    body.append(text(32, 473, '新發現僅代表首次出現在目前保存的資料，不代表人生第一次聽到。', "small"))
    write_svg(path, 1000, 500, body)


def render_obsessions(path: Path, records: list[dict[str, Any]], timezone: ZoneInfo,
                      start: date, end_exclusive: date, period_label: str) -> None:
    items, context = obsession_items(records, timezone, start, end_exclusive)
    subtitle = f'本期 {format_range(start, end_exclusive)} · 上期 {format_range(context["previous_start"], start)}'
    if not context["can_compare"]:
        render_empty_chart(path, "最近上癮的歌", subtitle, f'{history_note(context)}；上期資料不足，暫不比較')
        return
    if not items:
        render_empty_chart(path, "最近上癮的歌", subtitle, "沒有播放次數增加的歌曲")
        return
    body = header("最近上癮的歌", subtitle)
    body.extend([text(720, 114, "上期 → 本期", "small", text_anchor="end"), text(968, 114, "播放增量", "small", text_anchor="end")])
    max_delta = max(item["delta"] for item in items)
    for index, item in enumerate(items):
        y = 150 + index * 45
        body.extend([text(32, y, f'{index + 1:02d}. {truncate(item["label"], 35)}'),
                     text(720, y, f'{item["previous"]} → {item["current"]}', text_anchor="end"),
                     f'<rect x="750" y="{y - 13}" width="{140 * item["delta"] / max_delta:.1f}" height="16" rx="4" fill="var(--up-color)"/>',
                     text(968, y, f'+{item["delta"]}', text_anchor="end")])
    height = 180 + len(items) * 45
    body.append(text(32, height - 20, '依增加的播放次數排序；上期為 0 次只表示上期未播放，不代表首次發現。', "small"))
    write_svg(path, 1000, height, body)


def render_artist_shift(path: Path, records: list[dict[str, Any]], timezone: ZoneInfo,
                        start: date, end_exclusive: date, period_label: str) -> None:
    items, context = artist_shift_items(records, timezone, start, end_exclusive)
    subtitle = f'上期 {format_range(context["previous_start"], start)} · 本期 {format_range(start, end_exclusive)}'
    if not context["can_compare"]:
        render_empty_chart(path, "我的音樂換季了嗎？", subtitle, f'{history_note(context)}；上期資料不足，暫不比較')
        return
    if not items:
        render_empty_chart(path, "我的音樂換季了嗎？", subtitle)
        return
    body = header("我的音樂換季了嗎？", subtitle)
    body.extend([text(32, 120, "上期 TOP 5", "small"), text(650, 120, "本期 TOP 5", "small")])
    for index, item in enumerate(items):
        color = SERIES_COLORS[index % len(SERIES_COLORS)]
        old, new = item["previous_rank"], item["current_rank"]
        if old and new:
            body.append(f'<line x1="390" y1="{158 + (old - 1) * 64}" x2="610" y2="{158 + (new - 1) * 64}" stroke="{color}" stroke-width="3" opacity="0.65"/>')
        for rank, x, point_x, count in [(old, 32, 390, item["previous_count"]), (new, 650, 610, item["current_count"])]:
            if rank:
                y = 158 + (rank - 1) * 64
                body.extend([f'<circle cx="{point_x}" cy="{y}" r="5" fill="{color}"/>',
                             text(x, y + 4, f'{rank}. {truncate(item["label"], 22)}'),
                             text(x, y + 25, f'{count} 次', "small")])
        if new and not old:
            body.append(text(595, 162 + (new - 1) * 64, "新進", "small", text_anchor="end"))
        if old and not new:
            body.append(text(405, 162 + (old - 1) * 64, "退出", "small"))
    body.append(text(32, 485, '新進／退出是進出 Top 5，不代表首次聽到或完全停止播放；同次數依名稱排序。', "small"))
    write_svg(path, 1000, 515, body)


def render_track_lifelines(path: Path, records: list[dict[str, Any]], timezone: ZoneInfo,
                           start: date, end_exclusive: date, period_label: str) -> None:
    items, bins = track_lifelines(records, timezone, start, end_exclusive)
    if not items:
        render_empty_chart(path, "一首歌的生命線", f'{format_range(start, end_exclusive)} · {period_label}')
        return
    context = comparison_context(records, timezone, start, end_exclusive)
    body = header("一首歌的生命線", f'{format_range(start, end_exclusive)} · Top 5 歌曲每週播放量 · {period_label}')
    for index, item in enumerate(items):
        y = 120 + index * 99
        color = SERIES_COLORS[index % len(SERIES_COLORS)]
        maximum = max(1, max(item["values"]))
        body.extend([text(32, y + 20, truncate(item["label"], 26)), text(32, y + 45, f'{item["plays"]} 次 · {item["active_days"]} 個活躍日', "small")])
        points = []
        for bin_index, ((bin_start, bin_end), value) in enumerate(zip(bins, item["values"])):
            x = 430 + bin_index * 488 / len(bins)
            # Blank leading bins when they precede the observed data, instead of implying zero listening.
            if context["observed_start"] and bin_end <= context["observed_start"]:
                body.append(f'<rect x="{x:.1f}" y="{y}" width="{max(1, 488 / len(bins) - 3):.1f}" height="55" fill="var(--grid)" opacity="0.5"><title>尚無保存資料</title></rect>')
                continue
            point_x = x + 244 / len(bins)
            point_y = y + 55 - 55 * value / maximum
            points.append(f'{point_x:.1f},{point_y:.1f}')
            body.append(f'<circle cx="{point_x:.1f}" cy="{point_y:.1f}" r="3" fill="{color}"><title>{escape(format_range(bin_start, bin_end))}：{value} 次</title></circle>')
        if points:
            body.append(f'<polyline points="{" ".join(points)}" fill="none" stroke="{color}" stroke-width="2"/>')
        body.extend([text(430, y + 74, bins[0][0].strftime('%m-%d'), "small"),
                     text(918, y + 74, (end_exclusive).isoformat() + ' 前', "small", text_anchor="end"),
                     text(968, y + 24, f'峰值 {maximum}', "small", text_anchor="end")])
    height = 150 + len(items) * 99
    body.append(text(32, height - 15, '每列獨立縮放；最後一格可能不足 7 天。灰格早於保存資料起點，不視為零播放。', "small"))
    write_svg(path, 1000, height, body)


def render_rediscovery(path: Path, records: list[dict[str, Any]], timezone: ZoneInfo,
                       start: date, end_exclusive: date, period_label: str) -> None:
    reunions = reunion_items(records, timezone, start, end_exclusive)[:5]
    forgotten, recent_days = forgotten_favorites(records, timezone, start, end_exclusive)
    body = header("回來了／好久沒聽", f'{format_range(start, end_exclusive)} · {period_label}')
    body.extend([text(32, 130, "回來了", "metric"), text(510, 130, "好久沒聽", "metric"),
                 text(32, 155, '與本期開始前的最後播放相隔至少 14 天', "small"),
                 text(510, 155, f'期間前段 Top 20，最近 {recent_days} 天未再播放', "small")])
    for index, (label, gap, plays) in enumerate(reunions):
        y = 194 + index * 54
        body.extend([text(32, y, truncate(label, 28)), text(32, y + 21, f'相隔 {gap} 天 · 本期 {plays} 次', "small")])
    for index, (label, count, last_day) in enumerate(forgotten[:5]):
        y = 194 + index * 54
        body.extend([text(510, y, truncate(label, 28)), text(510, y + 21, f'前段 {count} 次 · 最後 {last_day.isoformat()}', "small")])
    if not reunions:
        body.append(text(32, 200, '沒有可確認的回歸歌曲', "subtitle"))
    if not forgotten:
        body.append(text(510, 200, '沒有符合條件的歌曲', "subtitle"))
    body.append(text(32, 490, '僅依保存紀錄判斷；同一首歌可能先回歸，之後又暫停播放，因此可出現在兩側。', "small"))
    write_svg(path, 1000, 520, body)
