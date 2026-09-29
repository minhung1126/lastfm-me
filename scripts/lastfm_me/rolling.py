from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from .charts.recap import generate_recap_charts_for_period
from .catalog import ENTITY_LABELS, WINDOWS, slug_window, top_limit_for_days, window_label
from .charts.rolling import (
    render_artist_trend,
    render_calendar_heatmap,
    render_daily_line_chart,
    render_top_charts_for_period,
)
from .pages import build_readme_section, update_readme, write_period_pages
from .storage import read_scrobbles


def build_manifest(
    generated_at: datetime,
    timezone_name: str,
    record_count: int,
    source_commit: str,
) -> dict[str, Any]:
    return {
        "generated_at": generated_at.isoformat(),
        "source_commit": source_commit.strip() or "unknown",
        "timezone": timezone_name,
        "record_count": record_count,
        "charts": [],
    }


def generate_rolling_bundle(
    *,
    data_path: Path,
    charts_dir: Path,
    readme_path: Path,
    pages_dir: Path,
    timezone_name: str,
    asset_base_url: str = "",
    page_base_url: str = "",
    source_commit: str = "",
) -> tuple[dict[str, Any], list[Path]]:
    timezone = ZoneInfo(timezone_name)
    records = read_scrobbles(data_path)
    now_local = datetime.now(timezone)
    today = now_local.date()
    generated_at = now_local.replace(microsecond=0)

    manifest = build_manifest(
        generated_at,
        timezone_name,
        len(records),
        source_commit,
    )

    for entity in ENTITY_LABELS:
        for days in WINDOWS:
            start = today - timedelta(days=days)
            end_exclusive = today
            filename = f"top-{entity}-{slug_window(days)}.svg"
            [chart] = render_top_charts_for_period(
                records=records,
                timezone=timezone,
                output_dir=charts_dir,
                start=start,
                end_exclusive=end_exclusive,
                title_prefix=window_label(days),
                top_limit=top_limit_for_days(days),
                filenames={entity: filename},
                entities=[entity],
            )
            chart["window_days"] = days
            manifest["charts"].append(chart)

    render_daily_line_chart(charts_dir / "daily-scrobbles-365d.svg", records, timezone, today)
    render_calendar_heatmap(charts_dir / "calendar-heatmap-365d.svg", records, timezone, today)
    render_artist_trend(charts_dir / "top-artists-trend-90d.svg", records, timezone, today)
    manifest["charts"].extend(
        [
            {"path": str(charts_dir / "daily-scrobbles-365d.svg").replace("\\", "/"), "type": "line"},
            {"path": str(charts_dir / "calendar-heatmap-365d.svg").replace("\\", "/"), "type": "heatmap"},
            {"path": str(charts_dir / "top-artists-trend-90d.svg").replace("\\", "/"), "type": "trend"},
        ]
    )
    manifest["charts"].extend(
        generate_recap_charts_for_period(
            records=records,
            timezone=timezone,
            output_dir=charts_dir,
            start=today - timedelta(days=365),
            end_exclusive=today,
            period_label="前 365 天",
            filename_suffix="-365d",
        )
    )

    charts_dir.mkdir(parents=True, exist_ok=True)
    period_pages = write_period_pages(
        pages_dir,
        generated_at,
        timezone_name,
        asset_base_url,
        page_base_url,
    )
    manifest["period_pages"] = [path.name for path in period_pages]
    (charts_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    update_readme(
        readme_path,
        build_readme_section(
            generated_at,
            timezone_name,
            asset_base_url,
            page_base_url,
        ),
    )
    return manifest, period_pages
