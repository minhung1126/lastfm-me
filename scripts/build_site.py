#!/usr/bin/env python3
"""Build the static Last.fm listening retrospective website from JSONL scrobbles."""

from __future__ import annotations

import argparse
import os
from datetime import date
from pathlib import Path

from lastfm_me.site_builder import build_site


DEFAULT_DATA_PATH = Path("data/scrobbles.jsonl")
DEFAULT_OUTPUT_DIR = Path("site")
DEFAULT_WEB_DIR = Path(__file__).resolve().parents[1] / "web"
DEFAULT_TIMEZONE = "Asia/Taipei"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data",
        default=os.environ.get("LASTFM_DATA_PATH", str(DEFAULT_DATA_PATH)),
        help="Input JSONL scrobble file. Defaults to data/scrobbles.jsonl.",
    )
    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT_DIR),
        help="Output directory for the generated static site. Defaults to site/.",
    )
    parser.add_argument(
        "--web-dir",
        default=str(DEFAULT_WEB_DIR),
        help="Static HTML/CSS/JS source directory. Defaults to web/.",
    )
    parser.add_argument(
        "--timezone",
        default=os.environ.get("LASTFM_TIMEZONE", DEFAULT_TIMEZONE),
        help="Local timezone used for date grouping. Defaults to Asia/Taipei.",
    )
    parser.add_argument(
        "--username",
        default=os.environ.get("LASTFM_USERNAME", ""),
        help="Display username shown in the retrospective header.",
    )
    parser.add_argument(
        "--source-commit",
        default=os.environ.get("GITHUB_SHA", ""),
        help="Source commit SHA recorded in site manifest.",
    )
    parser.add_argument(
        "--today",
        default="",
        help="Override local today date (YYYY-MM-DD) for deterministic builds.",
    )
    parser.add_argument(
        "--include-today",
        action="store_true",
        help="Include scrobbles from today instead of excluding incomplete local today.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    today_override = date.fromisoformat(args.today) if args.today else None
    payload, manifest = build_site(
        data_path=Path(args.data),
        output_dir=Path(args.output),
        web_dir=Path(args.web_dir),
        timezone_name=args.timezone,
        username=args.username,
        source_commit=args.source_commit,
        today_override=today_override,
        include_today=args.include_today,
    )
    meta = payload["meta"]
    counts = manifest["chapter_counts"]
    print(
        f"Built static retrospective site at {args.output}: "
        f"{meta['total_scrobbles']} scrobbles ({meta['excluded_today_count']} excluded from today), "
        f"{counts['years']} years, {counts['quarters']} quarters, "
        f"{counts['months']} months, {counts['weeks']} weeks."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
