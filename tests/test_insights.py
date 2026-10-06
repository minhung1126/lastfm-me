from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fixtures import scrobble_at
from lastfm_me.analysis.insights import (
    artist_shift_items, discovery_items, listening_estimate, obsession_items,
    overview_metrics, track_lifelines,
)
from lastfm_me.catalog import HOME_CHARTS, OBSOLETE_ROLLING_CHARTS
from lastfm_me.charts.insights import render_artist_shift, render_obsessions, render_statistics_overview
from lastfm_me.rolling import generate_rolling_bundle


def record(day: str, artist: str = "Artist A", track: str = "Song A", **extra: object) -> dict:
    return {**scrobble_at(day + "T08:00:00", artist, track), **extra}


class InsightTests(unittest.TestCase):
    timezone = ZoneInfo("UTC")
    start = date(2026, 2, 1)
    end = date(2026, 2, 8)

    def test_discoveries_use_all_history_and_case_insensitive_identity(self) -> None:
        records = [record("2026-01-01"), record("2026-02-01", "artist a", "song a"),
                   record("2026-02-02", "Artist B", "Song B"), record("2026-02-03", "Artist B", "Song B"),
                   record("2026-02-08", "Artist C", "Song C")]
        artists = discovery_items(records, self.timezone, self.start, self.end, "artists")
        tracks = discovery_items(records, self.timezone, self.start, self.end, "tracks")
        self.assertEqual([item["label"] for item in artists], ["Artist B"])
        self.assertEqual(tracks[0]["plays"], 2)
        self.assertEqual(tracks[0]["first_seen"], date(2026, 2, 2))

    def test_obsessions_compare_equal_adjacent_periods_and_sort_by_absolute_increase(self) -> None:
        records = [record("2026-01-01"), record("2026-01-26", track="Old"),
                   record("2026-02-01", track="Old"), record("2026-02-02", track="Old"),
                   record("2026-02-03", track="New"), record("2026-02-04", track="New"),
                   record("2026-02-08", track="Today")]
        items, context = obsession_items(records, self.timezone, self.start, self.end)
        self.assertEqual(context["previous_start"], date(2026, 1, 25))
        self.assertTrue(context["can_compare"])
        self.assertEqual([item["delta"] for item in items], [2, 1])
        self.assertEqual(items[0]["previous"], 0)

    def test_incomplete_history_does_not_claim_growth_or_rank_changes(self) -> None:
        records = [record("2026-02-02")]
        with tempfile.TemporaryDirectory() as directory:
            for renderer in [render_obsessions, render_artist_shift]:
                path = Path(directory) / "chart.svg"
                renderer(path, records, self.timezone, self.start, self.end, "週報")
                self.assertIn("上期資料不足，暫不比較", path.read_text())
                ET.parse(path)

    def test_zero_previous_total_has_no_infinite_percentage(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "overview.svg"
            render_statistics_overview(path, [record("2026-01-01"), record("2026-02-01")],
                                       self.timezone, self.start, self.end, "週報")
            self.assertIn("上期 0 次，百分比不適用", path.read_text())
            self.assertIn("尚無曲長資料", path.read_text())

    def test_artist_shift_tracks_top_five_entry_and_exit(self) -> None:
        records = [record("2026-01-01")] + [record("2026-01-26", artist=f"Old {i}") for i in range(5)]
        records += [record("2026-02-01", artist=f"New {i}") for i in range(5)]
        items, context = artist_shift_items(records, self.timezone, self.start, self.end)
        self.assertTrue(context["can_compare"])
        self.assertEqual(len(items), 10)
        self.assertEqual(sum(item["current_rank"] is None for item in items), 5)
        self.assertEqual(sum(item["previous_rank"] is None for item in items), 5)

    def test_duration_estimate_weights_play_counts_and_excludes_unknown_lengths(self) -> None:
        records = [record("2026-02-01", duration_ms="180000"), record("2026-02-02"),
                   record("2026-02-03", track="Unknown", duration_ms=0),
                   record("2026-02-04", track="Invalid", duration_ms="bad")]
        estimate = listening_estimate(records)
        self.assertAlmostEqual(estimate["hours"], 0.1)
        self.assertEqual(estimate["covered"], 2)
        self.assertEqual(estimate["coverage"], 50)

    def test_summary_average_uses_whole_period_and_status_is_folded_in(self) -> None:
        metrics = overview_metrics([record("2026-02-01"), record("2026-02-02")], self.timezone, self.start, self.end)
        self.assertAlmostEqual(metrics["daily_average"], 2 / 7)
        self.assertEqual(metrics["status"]["first"], 1)
        self.assertEqual(metrics["status"]["familiar"], 1)

    def test_average_does_not_fill_unknown_leading_days_with_zero(self) -> None:
        metrics = overview_metrics([record("2026-02-06"), record("2026-02-07")], self.timezone, self.start, self.end)
        self.assertEqual(metrics["visible_days"], 2)
        self.assertEqual(metrics["daily_average"], 1)

    def test_lifeline_keeps_partial_last_week_and_excludes_end_boundary(self) -> None:
        items, bins = track_lifelines([record("2026-02-01"), record("2026-02-08"), record("2026-02-10")],
                                     self.timezone, self.start, date(2026, 2, 10))
        self.assertEqual(items[0]["values"], [1, 1])
        self.assertEqual(items[0]["active_days"], 2)
        self.assertEqual(bins[-1], (date(2026, 2, 8), date(2026, 2, 10)))

    def test_local_midnight_boundary(self) -> None:
        records = [record("2026-01-31")]
        # 08:00 UTC is 16:00 Taipei, so still before Feb 1 locally.
        self.assertEqual(discovery_items(records, ZoneInfo("Asia/Taipei"), self.start, self.end, "tracks"), [])
        late = scrobble_at("2026-01-31T16:00:00", "Artist", "Song")
        self.assertEqual(len(discovery_items([late], ZoneInfo("Asia/Taipei"), self.start, self.end, "tracks")), 1)

    def test_rolling_bundle_removes_obsolete_files_and_all_page_links_resolve(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            charts = root / "charts"
            charts.mkdir()
            for name in OBSOLETE_ROLLING_CHARTS:
                (charts / name).write_text("old")
            data = root / "scrobbles.jsonl"
            data.write_text(json.dumps(record("2026-01-01")) + "\n" + json.dumps(record("2026-02-02")) + "\n")
            with patch("lastfm_me.rolling.datetime") as clock:
                clock.now.return_value = datetime(2026, 2, 8, tzinfo=self.timezone)
                manifest, pages = generate_rolling_bundle(data_path=data, charts_dir=charts,
                    readme_path=root / "README.md", pages_dir=root / "periods", timezone_name="UTC")
            self.assertEqual(len(manifest["charts"]), 38)
            self.assertEqual(len(pages), 7)
            self.assertFalse(any((charts / name).exists() for name in OBSOLETE_ROLLING_CHARTS))
            for chart in manifest["charts"]:
                ET.parse(chart["path"])
            home = (root / "README.md").read_text()
            recap = (root / "periods" / "recap.md").read_text()
            for stem, days, _, _ in HOME_CHARTS:
                self.assertIn(f"{stem}-{days}d.svg", home)
            self.assertNotIn("calendar-heatmap-365d.svg", home)
            self.assertIn("calendar-heatmap-365d.svg", recap)
            self.assertIn("memorable-days-365d.svg", recap)
            for page in [root / "README.md", *pages]:
                for relative_path in re.findall(r"!\[[^]]*\]\(([^)]+\.svg)\)", page.read_text()):
                    self.assertTrue((page.parent / relative_path).exists(), f"Broken chart link: {relative_path}")


if __name__ == "__main__":
    unittest.main()
