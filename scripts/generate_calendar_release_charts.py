#!/usr/bin/env python3
"""Generate SVG charts for one completed Last.fm calendar release period."""

from __future__ import annotations

import argparse
import json
import os
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from generate_charts import (
    read_scrobbles,
    render_daily_line_chart_for_period,
    render_top_charts_for_period,
    top_limit_for_days,
)
from recap_charts import generate_recap_charts_for_period


DEFAULT_DATA_PATH = Path("data/scrobbles.jsonl")
DEFAULT_OUTPUT_DIR = Path("calendar-release-charts")


def parse_local_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"{value!r} must use YYYY-MM-DD format"
        ) from exc


def write_manifest(
    path: Path,
    title: str,
    cadence_label: str,
    timezone_name: str,
    start: date,
    end_exclusive: date,
    record_count: int,
    source_commit: str,
    charts: list[dict[str, Any]],
) -> None:
    manifest = {
        "title": title,
        "cadence_label": cadence_label,
        "timezone": timezone_name,
        "start_date": start.isoformat(),
        "end_date": (end_exclusive - timedelta(days=1)).isoformat(),
        "record_count": record_count,
        "source_commit": source_commit.strip() or "unknown",
        "charts": charts,
    }
    path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data",
        default=os.environ.get("LASTFM_DATA_PATH", str(DEFAULT_DATA_PATH)),
        help="JSONL data path. Defaults to data/scrobbles.jsonl.",
    )
    parser.add_argument(
        "--output-dir",
        default=str(DEFAULT_OUTPUT_DIR),
        help="Directory for release chart output.",
    )
    parser.add_argument(
        "--timezone",
        default=os.environ.get("LASTFM_TIMEZONE", "Asia/Taipei"),
        help="IANA timezone for calendar periods. Defaults to Asia/Taipei.",
    )
    parser.add_argument("--start", required=True, type=parse_local_date, help="Inclusive start date.")
    parser.add_argument("--end", required=True, type=parse_local_date, help="Inclusive end date.")
    parser.add_argument("--title", required=True, help="Release title used in manifest.")
    parser.add_argument(
        "--cadence-label",
        required=True,
        help="Human-readable period label, such as 週報 or 月報.",
    )
    parser.add_argument(
        "--source-commit",
        default=os.environ.get("LASTFM_SOURCE_COMMIT", ""),
        help="Source commit used to generate the output. Defaults to unknown.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.end < args.start:
        raise SystemExit("--end must be on or after --start")

    timezone = ZoneInfo(args.timezone)
    data_path = Path(args.data)
    output_dir = Path(args.output_dir)
    start = args.start
    end_exclusive = args.end + timedelta(days=1)
    period_days = (end_exclusive - start).days
    top_limit = top_limit_for_days(period_days)

    records = read_scrobbles(data_path)
    output_dir.mkdir(parents=True, exist_ok=True)

    charts: list[dict[str, Any]] = []
    render_daily_line_chart_for_period(
        path=output_dir / "daily-scrobbles.svg",
        records=records,
        timezone=timezone,
        start=start,
        end_exclusive=end_exclusive,
        subtitle_suffix=args.cadence_label,
    )
    charts.append({"path": "daily-scrobbles.svg", "type": "line"})

    charts.extend(
        render_top_charts_for_period(
            records=records,
            timezone=timezone,
            output_dir=output_dir,
            start=start,
            end_exclusive=end_exclusive,
            title_prefix=args.cadence_label,
            top_limit=top_limit,
            relative_manifest_paths=True,
        )
    )
    charts.extend(
        generate_recap_charts_for_period(
            records=records,
            timezone=timezone,
            output_dir=output_dir,
            start=start,
            end_exclusive=end_exclusive,
            period_label=args.cadence_label,
            relative_manifest_paths=True,
        )
    )

    write_manifest(
        path=output_dir / "manifest.json",
        title=args.title,
        cadence_label=args.cadence_label,
        timezone_name=args.timezone,
        start=start,
        end_exclusive=end_exclusive,
        record_count=len(records),
        source_commit=args.source_commit,
        charts=charts,
    )

    print(f"Generated {len(charts)} calendar release charts in {output_dir}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
