from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any


def source_commit_value(source_commit: str) -> str:
    return source_commit.strip() or "unknown"


def build_rolling_manifest(
    generated_at: datetime,
    timezone_name: str,
    record_count: int,
    source_commit: str,
) -> dict[str, Any]:
    return {
        "generated_at": generated_at.isoformat(),
        "source_commit": source_commit_value(source_commit),
        "timezone": timezone_name,
        "record_count": record_count,
        "charts": [],
    }


def build_calendar_manifest(
    *,
    title: str,
    cadence_label: str,
    timezone_name: str,
    start: date,
    end_exclusive: date,
    record_count: int,
    source_commit: str,
    charts: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "title": title,
        "cadence_label": cadence_label,
        "timezone": timezone_name,
        "start_date": start.isoformat(),
        "end_date": (end_exclusive - timedelta(days=1)).isoformat(),
        "record_count": record_count,
        "source_commit": source_commit_value(source_commit),
        "charts": charts,
    }


def write_manifest_json(path: Path, manifest: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
