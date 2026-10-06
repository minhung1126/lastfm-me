#!/usr/bin/env python3
"""Generate SVG charts for one completed Last.fm calendar release period."""

from __future__ import annotations

import argparse
import os
from datetime import date, timedelta
from pathlib import Path

from lastfm_me.calendar_reports import generate_calendar_release_bundle, render_release_notes, write_manifest


DEFAULT_DATA_PATH = Path("data/scrobbles.jsonl")
DEFAULT_OUTPUT_DIR = Path("calendar-release-charts")


def parse_local_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"{value!r} must use YYYY-MM-DD format"
        ) from exc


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
    parser.add_argument("--repository", help="GitHub owner/repo for embedded release images.")
    parser.add_argument("--tag", help="Release tag for embedded release images.")
    parser.add_argument("--notes-file", type=Path, help="Write release notes with all charts.")
    args = parser.parse_args()
    if args.notes_file and not (args.repository and args.tag):
        parser.error("--notes-file requires --repository and --tag")
    return args


def main() -> int:
    args = parse_args()
    if args.end < args.start:
        raise SystemExit("--end must be on or after --start")

    manifest = generate_calendar_release_bundle(
        data_path=Path(args.data),
        output_dir=Path(args.output_dir),
        timezone_name=args.timezone,
        start=args.start,
        end_exclusive=args.end + timedelta(days=1),
        title=args.title,
        cadence_label=args.cadence_label,
        source_commit=args.source_commit,
    )
    if args.notes_file:
        args.notes_file.write_text(
            render_release_notes(manifest, Path(args.output_dir), args.repository, args.tag),
            encoding="utf-8", newline="\n",
        )
    print(f"Generated {len(manifest['charts'])} calendar release charts in {args.output_dir}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
