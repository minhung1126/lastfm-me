from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo


DEFAULT_TIMEZONE = "Asia/Taipei"


@dataclass(frozen=True)
class ReleasePlan:
    cadence: str
    cadence_label: str
    tag: str
    title: str
    start_date: str
    end_date: str
    timezone: str
    body: str


def current_local_date(timezone_name: str) -> date:
    timezone = ZoneInfo(timezone_name)
    return datetime.now(timezone).date()


def format_range(start: date, end: date) -> str:
    if start == end:
        return start.isoformat()
    return f"{start.isoformat()} 至 {end.isoformat()}"


def release_body(
    cadence_label: str,
    start: date,
    end: date,
    timezone_name: str,
    tag: str,
) -> str:
    return "\n".join(
        [
            f"這是 lastfm-me 自動產生的 {cadence_label} release。",
            "",
            f"- 期間：{format_range(start, end)}（{timezone_name}）",
            f"- Tag：`{tag}`",
            "- Release assets：每日播放、Top 排行榜、Recap 分析共 14 張 SVG，以及 `manifest.json`",
            "- Source code：GitHub 會自動提供此 tag 對應的 repo source archive，包含 `data/scrobbles.jsonl`、`charts/` 與 README 的當下快照",
            "",
            "所有統計日期都以設定的 Last.fm 本地時區計算，並且只包含已完成的本地日。",
        ]
    )


def build_release(
    cadence: str,
    cadence_label: str,
    tag: str,
    title: str,
    start: date,
    end: date,
    timezone_name: str,
) -> ReleasePlan:
    return ReleasePlan(
        cadence=cadence,
        cadence_label=cadence_label,
        tag=tag,
        title=title,
        start_date=start.isoformat(),
        end_date=end.isoformat(),
        timezone=timezone_name,
        body=release_body(cadence_label, start, end, timezone_name, tag),
    )


def due_releases(today: date, timezone_name: str) -> list[ReleasePlan]:
    """Return releases due after the latest completed local day."""
    completed_day = today - timedelta(days=1)
    releases: list[ReleasePlan] = []

    if completed_day.weekday() == 5:
        start = completed_day - timedelta(days=6)
        end = completed_day
        releases.append(
            build_release(
                cadence="weekly",
                cadence_label="週報",
                tag=f"lastfm-weekly-{start.isoformat()}--{end.isoformat()}",
                title=f"Last.fm 週報 {format_range(start, end)}",
                start=start,
                end=end,
                timezone_name=timezone_name,
            )
        )

    if today.day == 1:
        month_end = completed_day
        month_start = date(month_end.year, month_end.month, 1)
        releases.append(
            build_release(
                cadence="monthly",
                cadence_label="月報",
                tag=f"lastfm-monthly-{month_end:%Y-%m}",
                title=f"Last.fm 月報 {month_end:%Y-%m}",
                start=month_start,
                end=month_end,
                timezone_name=timezone_name,
            )
        )

        if today.month in {1, 4, 7, 10}:
            quarter = (month_end.month - 1) // 3 + 1
            quarter_start = date(month_end.year, (quarter - 1) * 3 + 1, 1)
            releases.append(
                build_release(
                    cadence="quarterly",
                    cadence_label="季報",
                    tag=f"lastfm-quarterly-{month_end.year}-q{quarter}",
                    title=f"Last.fm 季報 {month_end.year} Q{quarter}",
                    start=quarter_start,
                    end=month_end,
                    timezone_name=timezone_name,
                )
            )

        if today.month in {1, 7}:
            half = 1 if month_end.month == 6 else 2
            half_start = date(month_end.year, 1 if half == 1 else 7, 1)
            releases.append(
                build_release(
                    cadence="half-yearly",
                    cadence_label="半年報",
                    tag=f"lastfm-half-yearly-{month_end.year}-h{half}",
                    title=f"Last.fm 半年報 {month_end.year} H{half}",
                    start=half_start,
                    end=month_end,
                    timezone_name=timezone_name,
                )
            )

        if today.month == 1:
            year_start = date(month_end.year, 1, 1)
            releases.append(
                build_release(
                    cadence="yearly",
                    cadence_label="年報",
                    tag=f"lastfm-yearly-{month_end.year}",
                    title=f"Last.fm 年報 {month_end.year}",
                    start=year_start,
                    end=month_end,
                    timezone_name=timezone_name,
                )
            )

    return releases


def release_plan_json(plans: list[ReleasePlan]) -> str:
    return json.dumps([asdict(plan) for plan in plans], ensure_ascii=False, indent=2)
