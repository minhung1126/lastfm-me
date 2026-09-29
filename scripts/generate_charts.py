#!/usr/bin/env python3
"""Generate SVG charts and README sections from stored Last.fm scrobbles."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from lastfm_me.analysis.rankings import aggregate_top, daily_counts
from lastfm_me.catalog import (
    ENTITY_COLORS,
    ENTITY_LABELS,
    HEAT_COLORS,
    PERIOD_PAGES_DIRNAME,
    RECAP_PAGE_CHARTS,
    SERIES_COLORS,
    TOP_LIMITS,
    WINDOWS,
    slug_window,
    top_limit_for_days,
    window_label,
)
from lastfm_me.charts.rolling import (
    heat_color,
    line_chart_label_offsets,
    render_artist_trend,
    render_bar_chart,
    render_calendar_heatmap,
    render_daily_line_chart,
    render_daily_line_chart_for_period,
    render_top_charts_for_period,
    scrobble_summary,
)
from lastfm_me.pages import (
    build_period_navigation,
    build_period_page,
    build_readme_section,
    chart_link,
    period_page_link,
    update_readme,
    write_period_pages,
)
from lastfm_me.rolling import build_manifest, generate_rolling_bundle
from lastfm_me.storage import read_scrobbles


DATA_PATH = Path("data/scrobbles.jsonl")
CHARTS_DIR = Path("charts")
README_PATH = Path("README.md")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data",
        default=os.environ.get("LASTFM_DATA_PATH", str(DATA_PATH)),
        help="JSONL data path. Defaults to data/scrobbles.jsonl.",
    )
    parser.add_argument(
        "--charts-dir",
        default=os.environ.get("LASTFM_CHARTS_DIR", str(CHARTS_DIR)),
        help="Directory for SVG output. Defaults to charts.",
    )
    parser.add_argument(
        "--readme",
        default=os.environ.get("LASTFM_README_PATH", str(README_PATH)),
        help="README path to update. Defaults to README.md.",
    )
    parser.add_argument(
        "--timezone",
        default=os.environ.get("LASTFM_TIMEZONE", "Asia/Taipei"),
        help="IANA timezone for daily windows. Defaults to Asia/Taipei.",
    )
    parser.add_argument(
        "--asset-base-url",
        default=os.environ.get("LASTFM_CHART_ASSET_BASE_URL", ""),
        help="Base URL for chart links written to README. Defaults to local charts/ paths.",
    )
    parser.add_argument(
        "--pages-dir",
        default=os.environ.get("LASTFM_PERIOD_PAGES_DIR"),
        help="Directory for period Markdown pages. Defaults beside README.",
    )
    parser.add_argument(
        "--page-base-url",
        default=os.environ.get("LASTFM_PERIOD_PAGE_BASE_URL", ""),
        help="Optional base URL for period page links written to README and pages.",
    )
    parser.add_argument(
        "--source-commit",
        default=os.environ.get("LASTFM_SOURCE_COMMIT", ""),
        help="Source commit used to generate the output. Defaults to unknown.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    data_path = Path(args.data)
    charts_dir = Path(args.charts_dir)
    readme_path = Path(args.readme)
    pages_dir = Path(args.pages_dir) if args.pages_dir else readme_path.parent / PERIOD_PAGES_DIRNAME

    manifest, period_pages = generate_rolling_bundle(
        data_path=data_path,
        charts_dir=charts_dir,
        readme_path=readme_path,
        pages_dir=pages_dir,
        timezone_name=args.timezone,
        asset_base_url=args.asset_base_url,
        page_base_url=args.page_base_url,
        source_commit=args.source_commit,
    )
    print(
        f"Generated {len(manifest['charts'])} charts in {charts_dir} "
        f"and {len(period_pages)} period pages in {pages_dir}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
