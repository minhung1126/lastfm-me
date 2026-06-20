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

    def test_readme_keeps_overview_and_recap_but_indexes_rankings(self) -> None:
        section = build_readme_section(GENERATED_AT, "Asia/Taipei")

        self.assertIn("![每日 scrobble 數](charts/daily-scrobbles-365d.svg)", section)
        self.assertIn("![Recap 總覽](charts/recap-overview-365d.svg)", section)
        self.assertIn("[昨日](periods/1d.md)", section)
        self.assertIn("[前 365 天](periods/365d.md)", section)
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
                ["1d.md", "7d.md", "14d.md", "30d.md", "90d.md", "365d.md"],
            )
            self.assertEqual(len(paths), len(WINDOWS))
            self.assertTrue(all(path.exists() for path in paths))


if __name__ == "__main__":
    unittest.main()
