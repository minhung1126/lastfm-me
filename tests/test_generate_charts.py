from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from generate_charts import (  # noqa: E402
    WINDOWS,
    build_manifest,
    build_period_page,
    build_readme_section,
    write_period_pages,
)


GENERATED_AT = datetime(2026, 6, 20, 0, 20, 0)


class PeriodPageTests(unittest.TestCase):
    def test_manifest_records_source_commit(self) -> None:
        manifest = build_manifest(
            GENERATED_AT,
            "Asia/Taipei",
            42,
            "abc123",
        )

        self.assertEqual(manifest["source_commit"], "abc123")
        self.assertEqual(manifest["record_count"], 42)

    def test_readme_uses_statistics_sections_and_keeps_full_recap_separate(self) -> None:
        section = build_readme_section(GENERATED_AT, "Asia/Taipei")
        headings = ["近況總覽", "最近上癮", "新發現", "歌手換季", "聆聽節奏", "歌曲生命線", "回來了／好久沒聽", "排行榜"]
        positions = [section.index(f"## {heading}") for heading in headings]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("charts/recap-overview-30d.svg", section)
        self.assertIn("charts/obsessions-7d.svg", section)
        self.assertIn("charts/daily-scrobbles-30d.svg", section)
        self.assertIn("periods/recap.md", section)
        for obsolete in ["top-artists-trend-90d.svg", "listening-status-365d.svg", "reunion-radar-365d.svg"]:
            self.assertNotIn(obsolete, section)
        self.assertNotIn("calendar-heatmap-365d.svg", section)
        self.assertIn("**主要期間：** [前 7 天](periods/7d.md) · [前 30 天](periods/30d.md) · [前 90 天](periods/90d.md)", section)
        self.assertIn("**更多期間：** [昨日](periods/1d.md) · [前 14 天](periods/14d.md) · [前 365 天](periods/365d.md)", section)
        self.assertNotIn("top-tracks-1d.svg", section)

    def test_each_period_page_groups_all_rankings_for_that_window(self) -> None:
        page = build_period_page(7, GENERATED_AT, "Asia/Taipei")

        self.assertIn("2026-06-13 至 2026-06-19", page)
        self.assertIn("../charts/top-tracks-7d.svg", page)
        self.assertIn("../charts/top-albums-7d.svg", page)
        self.assertIn("../charts/top-artists-7d.svg", page)
        self.assertNotIn("top-tracks-14d.svg", page)

    def test_overview_and_recap_are_not_duplicated_in_period_pages(self) -> None:
        ninety_days = build_period_page(90, GENERATED_AT, "Asia/Taipei")
        year = build_period_page(365, GENERATED_AT, "Asia/Taipei")

        self.assertNotIn("top-artists-trend-90d.svg", ninety_days)
        self.assertNotIn("recap-overview-365d.svg", ninety_days)
        self.assertNotIn("daily-scrobbles-365d.svg", year)
        self.assertNotIn("recap-overview-365d.svg", year)

    def test_writer_creates_one_markdown_file_per_window(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            output_dir = Path(temporary_directory) / "periods"
            paths = write_period_pages(
                output_dir,
                GENERATED_AT,
                "Asia/Taipei",
            )

            self.assertEqual(
                [path.name for path in paths],
                ["1d.md", "7d.md", "14d.md", "30d.md", "90d.md", "365d.md", "recap.md"],
            )
            self.assertEqual(len(paths), len(WINDOWS) + 1)
            self.assertTrue(all(path.exists() for path in paths))


if __name__ == "__main__":
    unittest.main()
