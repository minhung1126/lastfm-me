from __future__ import annotations

from collections import Counter
from datetime import date, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from ..periods import local_date
from ..scrobbles import entity_key


def aggregate_top(
    records: list[dict[str, Any]],
    entity: str,
    timezone: ZoneInfo,
    start: date,
    end_exclusive: date,
    limit: int,
) -> tuple[list[tuple[str, int]], int, int]:
    counts: Counter[str] = Counter()
    labels: dict[str, str] = {}
    total = 0
    ranked_total = 0

    for record in records:
        played_on = local_date(record, timezone)
        if not (start <= played_on < end_exclusive):
            continue
        total += 1
        key_label = entity_key(record, entity)
        if key_label is None:
            continue
        ranked_total += 1
        key, label = key_label
        counts[key] += 1
        labels[key] = label

    items = sorted(
        ((labels[key], count) for key, count in counts.items()),
        key=lambda item: (-item[1], item[0].casefold()),
    )
    return items[:limit], total, ranked_total

def daily_counts(
    records: list[dict[str, Any]],
    timezone: ZoneInfo,
    start: date,
    end_exclusive: date,
) -> dict[date, int]:
    counts = {start + timedelta(days=offset): 0 for offset in range((end_exclusive - start).days)}
    for record in records:
        played_on = local_date(record, timezone)
        if start <= played_on < end_exclusive:
            counts[played_on] += 1
    return counts
