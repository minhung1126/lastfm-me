from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from .renderers import (
    render_artist_dynasty,
    render_artist_sprint,
    render_forgotten_favorites,
    render_listening_status,
    render_memorable_days,
    render_period_comparison,
    render_recap_overview,
    render_reunion_radar,
    render_track_relationship,
    render_weekly_listening_clock,
)


RECAP_CHARTS = [
    ("recap-overview", "summary", render_recap_overview),
    ("artist-sprint", "rank-sprint", render_artist_sprint),
    ("period-comparison", "comparison", render_period_comparison),
    ("weekly-listening-clock", "hour-heatmap", render_weekly_listening_clock),
    ("memorable-days", "highlights", render_memorable_days),
    ("listening-status", "status", render_listening_status),
    ("track-relationship", "scatter", render_track_relationship),
    ("reunion-radar", "reunion", render_reunion_radar),
    ("forgotten-favorites", "forgotten", render_forgotten_favorites),
    ("artist-dynasty", "dynasty", render_artist_dynasty),
]


def generate_recap_charts_for_period(
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    output_dir: Path,
    start: date,
    end_exclusive: date,
    period_label: str,
    filename_suffix: str = "",
    relative_manifest_paths: bool = False,
) -> list[dict[str, Any]]:
    """Render all Recap charts without changing the caller's period boundaries."""
    charts: list[dict[str, Any]] = []
    for stem, chart_type, renderer in RECAP_CHARTS:
        filename = f"{stem}{filename_suffix}.svg"
        path = output_dir / filename
        renderer(path, records, timezone, start, end_exclusive, period_label)
        charts.append(
            {
                "path": filename if relative_manifest_paths else str(path).replace("\\", "/"),
                "type": chart_type,
                "period_start": start.isoformat(),
                "period_end": (end_exclusive - timedelta(days=1)).isoformat(),
            }
        )
    return charts
