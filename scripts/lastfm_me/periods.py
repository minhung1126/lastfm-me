from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo


def local_datetime(record: dict[str, Any], timezone: ZoneInfo) -> datetime:
    return datetime.fromtimestamp(int(record.get("uts") or 0), UTC).astimezone(timezone)


def local_date(record: dict[str, Any], timezone: ZoneInfo) -> date:
    return local_datetime(record, timezone).date()


def filter_window(
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    start: date,
    end_exclusive: date,
) -> list[dict[str, Any]]:
    return [
        record
        for record in records
        if start <= local_date(record, timezone) < end_exclusive
    ]


def period_records(
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    start: date,
    end_exclusive: date,
) -> list[dict[str, Any]]:
    return sorted(
        (
            record
            for record in records
            if start <= local_date(record, timezone) < end_exclusive
        ),
        key=lambda record: int(record.get("uts") or 0),
    )


def format_range(start: date, end_exclusive: date) -> str:
    end = end_exclusive - timedelta(days=1)
    return start.isoformat() if start == end else f"{start.isoformat()} 至 {end.isoformat()}"


def format_date_range(start: date, end_exclusive: date) -> str:
    return format_range(start, end_exclusive)
