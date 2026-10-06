from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from .charts.recap import RECAP_CHARTS, generate_recap_charts_for_period
from .catalog import (
    ENTITY_LABELS,
    HOME_CHARTS,
    OBSOLETE_ROLLING_CHARTS,
    WINDOWS,
    slug_window,
    top_limit_for_days,
    window_label,
)
from .charts.rolling import (
    render_calendar_heatmap,
    render_daily_line_chart,
    render_daily_line_chart_for_period,
    render_top_charts_for_period,
)
from .manifests import build_rolling_manifest as build_manifest, write_manifest_json
from .pages import build_readme_section, update_readme, write_period_pages
from .storage import read_scrobbles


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

    charts_dir.mkdir(parents=True, exist_ok=True)
    for filename in OBSOLETE_ROLLING_CHARTS:
        (charts_dir / filename).unlink(missing_ok=True)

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
    manifest["charts"].extend(
        [
            {"path": str(charts_dir / "daily-scrobbles-365d.svg").replace("\\", "/"), "type": "line"},
            {"path": str(charts_dir / "calendar-heatmap-365d.svg").replace("\\", "/"), "type": "heatmap"},
        ]
    )

    render_daily_line_chart_for_period(
        charts_dir / "daily-scrobbles-30d.svg", records, timezone,
        today - timedelta(days=30), today, subtitle_suffix="前 30 天",
    )
    manifest["charts"].append({"path": str(charts_dir / "daily-scrobbles-30d.svg").replace("\\", "/"),
                               "type": "line", "window_days": 30})
    registry = {stem: (chart_type, renderer) for stem, chart_type, renderer in RECAP_CHARTS}
    for stem, days, _, _ in HOME_CHARTS:
        chart_type, renderer = registry[stem]
        filename = f"{stem}-{days}d.svg"
        start = today - timedelta(days=days)
        renderer(charts_dir / filename, records, timezone, start, today, window_label(days))
        manifest["charts"].append({"path": str(charts_dir / filename).replace("\\", "/"),
                                   "type": chart_type, "window_days": days,
                                   "period_start": start.isoformat(),
                                   "period_end": (today - timedelta(days=1)).isoformat()})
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

    period_pages = write_period_pages(
        pages_dir,
        generated_at,
        timezone_name,
        asset_base_url,
        page_base_url,
    )
    manifest["period_pages"] = [path.name for path in period_pages]
    write_manifest_json(charts_dir / "manifest.json", manifest)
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
