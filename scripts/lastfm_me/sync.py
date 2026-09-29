from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from .scrobbles import merge_record


def compute_fetch_window(
    existing: list[dict[str, Any]],
    now: datetime,
    *,
    overlap_hours: int,
    backfill_days: int,
) -> tuple[int, int]:
    to_ts = int(now.timestamp())
    if existing:
        newest_ts = max(int(record.get("uts") or 0) for record in existing)
        from_ts = max(0, newest_ts - int(timedelta(hours=overlap_hours).total_seconds()))
    else:
        from_ts = max(0, int((now - timedelta(days=backfill_days)).timestamp()))
    return from_ts, to_ts


def merge_records(
    existing: list[dict[str, Any]],
    fetched: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], int]:
    existing_by_id = {str(record["id"]): record for record in existing if record.get("id")}
    added = 0

    for record in fetched:
        record_id = str(record["id"])
        if record_id not in existing_by_id:
            added += 1
            existing_by_id[record_id] = record
        else:
            existing_by_id[record_id] = merge_record(existing_by_id[record_id], record)

    return list(existing_by_id.values()), added
