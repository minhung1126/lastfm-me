#!/usr/bin/env python3
"""Plan GitHub Releases for completed Last.fm calendar snapshots."""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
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


def parse_local_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"{value!r} must use YYYY-MM-DD format"
        ) from exc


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
            "- Release assets：`daily-scrobbles.svg`、`top-tracks.svg`、`top-albums.svg`、`top-artists.svg`、`manifest.json`",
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


def append_github_output(path: Path, values: dict[str, str]) -> None:
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        for name, value in values.items():
            if "\n" not in value:
                handle.write(f"{name}={value}\n")
                continue
            delimiter = f"LASTFM_{name.upper()}_EOF"
            handle.write(f"{name}<<{delimiter}\n{value}\n{delimiter}\n")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--timezone",
        default=os.environ.get("LASTFM_TIMEZONE", DEFAULT_TIMEZONE),
        help=f"IANA timezone for release boundaries. Defaults to {DEFAULT_TIMEZONE}.",
    )
    parser.add_argument(
        "--today",
        type=parse_local_date,
        default=None,
        help="Local date used to decide due releases. Defaults to today in --timezone.",
    )
    parser.add_argument(
        "--output",
        help="Write due releases as JSON to this path.",
    )
    parser.add_argument(
        "--github-output",
        default=os.environ.get("GITHUB_OUTPUT", ""),
        help="Append count and plan_path outputs for GitHub Actions.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print a human-readable release plan.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print due releases as JSON.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    today = args.today
    if today is None:
        env_today = os.environ.get("LASTFM_RELEASE_TODAY", "").strip()
        today = parse_local_date(env_today) if env_today else current_local_date(args.timezone)

    plans = due_releases(today=today, timezone_name=args.timezone)
    plan_json = release_plan_json(plans)
    output_path = Path(args.output).resolve() if args.output else None

    if output_path is not None:
        output_path.write_text(plan_json + "\n", encoding="utf-8", newline="\n")

    if args.github_output:
        append_github_output(
            Path(args.github_output),
            {
                "count": str(len(plans)),
                "plan_path": str(output_path) if output_path is not None else "",
            },
        )

    if args.json:
        print(plan_json)
    elif args.dry_run:
        if not plans:
            print(f"No calendar releases are due for {today.isoformat()} ({args.timezone}).")
        for plan in plans:
            print(f"Would create {plan.tag}: {plan.title}")
    elif output_path is not None:
        print(f"Planned {len(plans)} calendar releases in {output_path}.")
    else:
        print(f"Planned {len(plans)} calendar releases.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
