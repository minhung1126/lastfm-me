from __future__ import annotations

from collections import Counter
from datetime import date, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from ..periods import local_date, period_records
from ..scrobbles import entity_key, positive_duration_ms, track_key
from .recap import listening_status_series, recap_metrics


def counts_and_labels(records: list[dict[str, Any]], entity: str) -> tuple[Counter[str], dict[str, str]]:
    counts: Counter[str] = Counter()
    labels: dict[str, str] = {}
    for record in records:
        if item := entity_key(record, entity):
            counts[item[0]] += 1
            labels.setdefault(item[0], item[1])
    return counts, labels


def ranked_keys(counts: Counter[str]) -> list[str]:
    return sorted(counts, key=lambda key: (-counts[key], key))


def comparison_context(records: list[dict[str, Any]], timezone: ZoneInfo, start: date, end: date) -> dict[str, Any]:
    previous_start = start - (end - start)
    visible = [local_date(record, timezone) for record in records if local_date(record, timezone) < end]
    observed_start = min(visible) if visible else None
    return {
        "previous_start": previous_start,
        "observed_start": observed_start,
        # An early record establishes historical reach, not gap-free collection.
        "can_compare": observed_start is not None and observed_start <= previous_start,
        "current": period_records(records, timezone, start, end),
        "previous": period_records(records, timezone, previous_start, start),
    }


def listening_estimate(records: list[dict[str, Any]]) -> dict[str, Any]:
    durations: dict[str, int] = {}
    for record in records:
        if (item := track_key(record)) and (duration := positive_duration_ms(record.get("duration_ms"))):
            durations[item[0]] = duration
    total_ms = 0
    covered = 0
    for record in records:
        item = track_key(record)
        duration = positive_duration_ms(record.get("duration_ms")) or (durations.get(item[0], 0) if item else 0)
        if duration:
            total_ms += duration
            covered += 1
    return {"hours": total_ms / 3_600_000, "covered": covered, "total": len(records),
            "coverage": covered * 100 / len(records) if records else 0}


def overview_metrics(records: list[dict[str, Any]], timezone: ZoneInfo, start: date, end: date) -> dict[str, Any]:
    context = comparison_context(records, timezone, start, end)
    selected = context["current"]
    metrics = recap_metrics(selected, timezone)
    visible_start = max(start, context["observed_start"] or start)
    visible_days = max(1, (end - visible_start).days)
    _, statuses, _ = listening_status_series(records, timezone, start, end)
    metrics.update({"daily_average": len(selected) / visible_days, "visible_days": visible_days,
                    "status": sum(statuses, Counter()), "estimate": listening_estimate(selected),
                    "comparison": context})
    return metrics


def discovery_items(records: list[dict[str, Any]], timezone: ZoneInfo, start: date, end: date, entity: str) -> list[dict[str, Any]]:
    first_seen: dict[str, date] = {}
    for record in records:
        if item := entity_key(record, entity):
            day = local_date(record, timezone)
            first_seen[item[0]] = min(day, first_seen.get(item[0], day))
    counts, labels = counts_and_labels(period_records(records, timezone, start, end), entity)
    return [{"key": key, "label": labels[key], "plays": counts[key], "first_seen": first_seen[key]}
            for key in ranked_keys(counts) if start <= first_seen[key] < end]


def obsession_items(records: list[dict[str, Any]], timezone: ZoneInfo, start: date, end: date) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    context = comparison_context(records, timezone, start, end)
    current, labels = counts_and_labels(context["current"], "tracks")
    previous, _ = counts_and_labels(context["previous"], "tracks")
    items = [{"label": labels[key], "current": current[key], "previous": previous[key],
              "delta": current[key] - previous[key]} for key in current if current[key] > previous[key]]
    items.sort(key=lambda item: (-item["delta"], -item["current"], item["label"].casefold()))
    return items[:8], context


def artist_shift_items(records: list[dict[str, Any]], timezone: ZoneInfo, start: date, end: date) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    context = comparison_context(records, timezone, start, end)
    current, labels = counts_and_labels(context["current"], "artists")
    previous, old_labels = counts_and_labels(context["previous"], "artists")
    labels.update(old_labels)
    current_top = ranked_keys(current)[:5]
    previous_top = ranked_keys(previous)[:5]
    keys = list(dict.fromkeys(current_top + previous_top))
    return [{"key": key, "label": labels[key], "current_count": current[key], "previous_count": previous[key],
             "current_rank": current_top.index(key) + 1 if key in current_top else None,
             "previous_rank": previous_top.index(key) + 1 if key in previous_top else None}
            for key in keys], context


def track_lifelines(records: list[dict[str, Any]], timezone: ZoneInfo, start: date, end: date) -> tuple[list[dict[str, Any]], list[tuple[date, date]]]:
    bins = []
    cursor = start
    while cursor < end:
        boundary = min(end, cursor + timedelta(days=7))
        bins.append((cursor, boundary))
        cursor = boundary
    selected = period_records(records, timezone, start, end)
    counts, labels = counts_and_labels(selected, "tracks")
    keys = ranked_keys(counts)[:5]
    series = {key: [0] * len(bins) for key in keys}
    active_days = {key: set() for key in keys}
    for record in selected:
        item = track_key(record)
        if item and item[0] in series:
            day = local_date(record, timezone)
            series[item[0]][(day - start).days // 7] += 1
            active_days[item[0]].add(day)
    return [{"label": labels[key], "plays": counts[key], "active_days": len(active_days[key]),
             "values": series[key]} for key in keys], bins
