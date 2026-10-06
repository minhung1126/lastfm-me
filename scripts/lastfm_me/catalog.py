from __future__ import annotations


PERIOD_PAGES_DIRNAME = "periods"
WINDOWS = [1, 7, 14, 30, 90, 365]
PRIMARY_WINDOWS = [7, 30, 90]
SECONDARY_WINDOWS = [1, 14, 365]
OBSOLETE_RECAP_STEMS = [
    "artist-sprint", "artist-dynasty", "period-comparison", "listening-status",
    "reunion-radar", "forgotten-favorites",
]
OBSOLETE_ROLLING_CHARTS = [f"{stem}-365d.svg" for stem in OBSOLETE_RECAP_STEMS] + ["top-artists-trend-90d.svg"]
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
    ("recap-overview-365d.svg", "聆聽總覽"),
    ("artist-timeline-365d.svg", "歌手時間線"),
    ("weekly-listening-clock-365d.svg", "一週音樂作息"),
    ("memorable-days-365d.svg", "五個值得記住的日子"),
    ("track-relationship-365d.svg", "一首歌與你的關係"),
    ("discoveries-365d.svg", "新發現"),
    ("obsessions-365d.svg", "播放增量"),
    ("artist-shift-365d.svg", "歌手換季"),
    ("track-lifelines-365d.svg", "歌曲生命線"),
    ("rediscovery-365d.svg", "回來了／好久沒聽"),
]

HOME_CHARTS = [
    ("recap-overview", 30, "近況總覽", "聆聽總覽"),
    ("obsessions", 7, "最近上癮", "最近上癮的歌"),
    ("discoveries", 30, "新發現", "新發現"),
    ("artist-shift", 30, "歌手換季", "我的音樂換季了嗎？"),
    ("weekly-listening-clock", 30, "聆聽節奏", "一週音樂作息"),
    ("track-lifelines", 90, "歌曲生命線", "一首歌的生命線"),
    ("rediscovery", 90, "回來了／好久沒聽", "回來了／好久沒聽"),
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
