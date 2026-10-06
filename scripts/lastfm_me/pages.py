from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from .catalog import (
    PERIOD_PAGES_DIRNAME,
    HOME_CHARTS,
    PRIMARY_WINDOWS,
    RECAP_PAGE_CHARTS,
    SECONDARY_WINDOWS,
    WINDOWS,
    slug_window,
    window_label,
)
from .periods import format_date_range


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
    windows: list[int] | None = None,
) -> str:
    selected_windows = WINDOWS if windows is None else windows
    links = [
        f"[{window_label(days)}]({period_page_link(days, page_base_url, from_period_page=from_period_page)})"
        for days in selected_windows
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
    recap_path = pages_dir / "recap.md"
    recap_path.write_text(build_recap_page(generated_at, timezone_name, asset_base_url), encoding="utf-8", newline="\n")
    paths.append(recap_path)
    return paths


def chart_image(filename: str, label: str, asset_base_url: str) -> str:
    url = chart_link(filename, asset_base_url)
    image = f"![{label}]({url})"
    if "github.com/" in url and "?raw=1" in url:
        return f"[{image}]({url.split('?', 1)[0]})"
    return image


def build_recap_page(generated_at: datetime, timezone_name: str, asset_base_url: str = "") -> str:
    lines = ["# 完整音樂回顧", "", "[← 回到首頁](../README.md)", "",
             f"_更新時間：{generated_at.strftime('%Y-%m-%d %H:%M:%S')} ({timezone_name})_", "",
             "前 365 個完整本地日的紀錄；資料保存不足一年時只分析可見紀錄，不補估缺少的歷史。", "",
             "## 年度聆聽節奏", "",
             chart_image("calendar-heatmap-365d.svg", "年度聽歌熱度", asset_base_url or "../charts"), "",
             chart_image("daily-scrobbles-365d.svg", "每日播放量", asset_base_url or "../charts"), ""]
    for filename, label in RECAP_PAGE_CHARTS:
        lines.extend([f"## {label}", "", chart_image(filename, label, asset_base_url or "../charts"), ""])
    return "\n".join(lines).rstrip() + "\n"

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
        "統計排除今天，以完整本地日計算；新發現僅代表保存資料中的首次出現。",
        "",
    ]
    for stem, days, heading, label in HOME_CHARTS:
        lines.extend([f"## {heading}", "", chart_image(f"{stem}-{days}d.svg", label, asset_base_url), ""])
        if stem == "weekly-listening-clock":
            lines.extend([chart_image("daily-scrobbles-30d.svg", "每日播放量", asset_base_url), ""])
    recap_link = f"{page_base_url.rstrip('/')}/recap.md" if page_base_url else "periods/recap.md"
    lines.extend([
        "## 排行榜", "",
        "歌曲、專輯與歌手排行榜集中在期間頁面。", "",
        f"**主要期間：** {build_period_navigation(page_base_url, windows=PRIMARY_WINDOWS)}", "",
        f"**更多期間：** {build_period_navigation(page_base_url, windows=SECONDARY_WINDOWS)}", "",
        f"[完整音樂回顧：年度熱度、歌手時間線與音樂故事]({recap_link})", "",
        "<!-- LASTFM-CHARTS:END -->",
    ])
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
