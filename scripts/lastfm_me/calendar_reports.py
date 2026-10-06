from __future__ import annotations

import html
import xml.etree.ElementTree as ET
from urllib.parse import quote
from datetime import date
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from .catalog import top_limit_for_days
from .charts.recap import generate_recap_charts_for_period
from .charts.rolling import render_daily_line_chart_for_period, render_top_charts_for_period
from .manifests import build_calendar_manifest, write_manifest_json
from .storage import read_scrobbles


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
    manifest = build_calendar_manifest(
        title=title,
        cadence_label=cadence_label,
        timezone_name=timezone_name,
        start=start,
        end_exclusive=end_exclusive,
        record_count=record_count,
        source_commit=source_commit,
        charts=charts,
    )
    write_manifest_json(path, manifest)


def generate_calendar_release_bundle(
    *,
    data_path: Path,
    output_dir: Path,
    timezone_name: str,
    start: date,
    end_exclusive: date,
    title: str,
    cadence_label: str,
    source_commit: str = "",
) -> dict[str, Any]:
    timezone = ZoneInfo(timezone_name)
    records = read_scrobbles(data_path)
    output_dir.mkdir(parents=True, exist_ok=True)

    charts: list[dict[str, Any]] = []
    render_daily_line_chart_for_period(
        path=output_dir / "daily-scrobbles.svg",
        records=records,
        timezone=timezone,
        start=start,
        end_exclusive=end_exclusive,
        subtitle_suffix=cadence_label,
    )
    charts.append({"path": "daily-scrobbles.svg", "type": "line"})

    charts.extend(
        render_top_charts_for_period(
            records=records,
            timezone=timezone,
            output_dir=output_dir,
            start=start,
            end_exclusive=end_exclusive,
            title_prefix=cadence_label,
            top_limit=top_limit_for_days((end_exclusive - start).days),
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
            period_label=cadence_label,
            relative_manifest_paths=True,
        )
    )

    manifest = build_calendar_manifest(
        title=title,
        cadence_label=cadence_label,
        timezone_name=timezone_name,
        start=start,
        end_exclusive=end_exclusive,
        record_count=len(records),
        source_commit=source_commit,
        charts=charts,
    )
    write_manifest_json(output_dir / "manifest.json", manifest)
    return manifest


def render_release_notes(
    manifest: dict[str, Any], output_dir: Path, repository: str, tag: str
) -> str:
    """Embed every generated asset; collapse charts taller than 500 SVG units."""
    base_url = f"https://github.com/{repository}/releases/download/{quote(tag, safe='')}"
    lines = [
        f"{manifest['start_date']} 至 {manifest['end_date']}（{manifest['timezone']}）",
        "",
        f"共 {len(manifest['charts'])} 張圖表；大型圖表點擊標題展開。SVG 與 manifest 可於 Assets 下載。",
        "",
    ]
    for chart in manifest['charts']:
        path = chart['path']
        root = ET.parse(output_dir / path).getroot()
        title = next(
            (''.join(node.itertext()) for node in root.iter()
             if node.attrib.get('class') == 'title'),
            Path(path).stem,
        )
        url = f"{base_url}/{quote(Path(path).name, safe='')}"
        image = f'<img src="{html.escape(url, quote=True)}" alt="{html.escape(title, quote=True)}">'
        if float(root.attrib['height']) > 500:
            lines.extend(["<details>", f"<summary>{html.escape(title)}</summary>", "", image, "", "</details>", ""])
        else:
            lines.extend([image, ""])
    return "\n".join(lines)
