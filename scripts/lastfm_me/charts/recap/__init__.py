from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from ...catalog import OBSOLETE_RECAP_STEMS

from ..insights import (
    render_artist_shift, render_discoveries, render_obsessions, render_rediscovery,
    render_statistics_overview, render_track_lifelines,
)

from .renderers import (
    render_artist_dynasty,
    render_artist_sprint,
    render_artist_timeline,
    render_memorable_days,
    render_recap_overview,
    render_track_relationship,
    render_weekly_listening_clock,
)


RECAP_CHARTS = [
    ("recap-overview", "summary", render_statistics_overview),
    ("artist-timeline", "artist-timeline", render_artist_timeline),
    ("weekly-listening-clock", "hour-heatmap", render_weekly_listening_clock),
    ("memorable-days", "highlights", render_memorable_days),
    ("track-relationship", "scatter", render_track_relationship),
    ("discoveries", "discoveries", render_discoveries),
    ("obsessions", "growth", render_obsessions),
    ("artist-shift", "rank-change", render_artist_shift),
    ("track-lifelines", "lifelines", render_track_lifelines),
    ("rediscovery", "rediscovery", render_rediscovery),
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
    for stem in OBSOLETE_RECAP_STEMS:
        (output_dir / f"{stem}{filename_suffix}.svg").unlink(missing_ok=True)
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
