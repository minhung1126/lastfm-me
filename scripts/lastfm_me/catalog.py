from __future__ import annotations


PERIOD_PAGES_DIRNAME = "periods"
WINDOWS = [1, 7, 14, 30, 90, 365]
PRIMARY_WINDOWS = [7, 30, 365]
SECONDARY_WINDOWS = [1, 14, 90]
OBSOLETE_ROLLING_CHARTS = ["artist-sprint-365d.svg", "artist-dynasty-365d.svg"]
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
    ("artist-timeline-365d.svg", "歌手時間線"),
    ("period-comparison-365d.svg", "本期 vs 上期"),
    ("weekly-listening-clock-365d.svg", "一週音樂作息"),
    ("memorable-days-365d.svg", "五個值得記住的日子"),
    ("listening-status-365d.svg", "初見、重逢、長情"),
    ("track-relationship-365d.svg", "一首歌與你的關係"),
    ("reunion-radar-365d.svg", "重逢雷達"),
    ("forgotten-favorites-365d.svg", "被遺忘的前期愛歌"),
]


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
