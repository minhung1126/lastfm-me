#!/usr/bin/env python3
"""Compatibility facade for period-aware Recap analysis and SVG charts."""

from lastfm_me.analysis.recap import (
    find_bin,
    forgotten_favorites,
    listening_status_series,
    longest_active_streak,
    memorable_day_rows,
    period_bins,
    recap_metrics,
    replay_rate,
    reunion_items,
)
from lastfm_me.charts.recap import RECAP_CHARTS, generate_recap_charts_for_period
from lastfm_me.charts.recap.renderers import (
    COLORS,
    STATUS_COLORS,
    render_artist_dynasty,
    render_artist_sprint,
    render_artist_timeline,
    render_forgotten_favorites,
    render_listening_status,
    render_memorable_days,
    render_period_comparison,
    render_recap_overview,
    render_reunion_radar,
    render_track_relationship,
    render_weekly_listening_clock,
)


__all__ = [
    "COLORS",
    "RECAP_CHARTS",
    "STATUS_COLORS",
    "find_bin",
    "forgotten_favorites",
    "generate_recap_charts_for_period",
    "listening_status_series",
    "longest_active_streak",
    "memorable_day_rows",
    "period_bins",
    "recap_metrics",
    "replay_rate",
    "render_artist_dynasty",
    "render_artist_sprint",
    "render_artist_timeline",
    "render_forgotten_favorites",
    "render_listening_status",
    "render_memorable_days",
    "render_period_comparison",
    "render_recap_overview",
    "render_reunion_radar",
    "render_track_relationship",
    "render_weekly_listening_clock",
    "reunion_items",
]
