from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from .catalog import PERIOD_PAGES_DIRNAME, RECAP_PAGE_CHARTS, WINDOWS, slug_window, window_label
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
