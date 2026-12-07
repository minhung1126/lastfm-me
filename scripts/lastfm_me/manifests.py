from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any


def source_commit_value(source_commit: str) -> str:
    return source_commit.strip() or "unknown"


def build_site_manifest(
    *,
    generated_at: datetime,
    timezone_name: str,
    record_count: int,
    included_count: int,
    source_commit: str,
    first_date: str | None,
    last_date: str | None,
    chapter_counts: dict[str, int],
    files: list[str],
) -> dict[str, Any]:
    return {
        "generated_at": generated_at.isoformat(),
        "source_commit": source_commit_value(source_commit),
        "timezone": timezone_name,
        "record_count": record_count,
        "included_count": included_count,
        "first_date": first_date,
        "last_date": last_date,
        "chapter_counts": chapter_counts,
        "files": files,
    }


def write_manifest_json(path: Path, manifest: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
