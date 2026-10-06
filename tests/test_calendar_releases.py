from __future__ import annotations

import json
import xml.etree.ElementTree as ET
import sys
import tempfile
import unittest
from datetime import UTC, date, datetime
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from generate_calendar_release_charts import write_manifest  # noqa: E402
from lastfm_me.calendar_reports import generate_calendar_release_bundle, render_release_notes  # noqa: E402
from plan_calendar_releases import due_releases  # noqa: E402


class CalendarReleaseTests(unittest.TestCase):
    def test_release_manifest_records_source_commit(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            manifest_path = Path(temporary_directory) / "manifest.json"
            write_manifest(
                path=manifest_path,
                title="Last.fm 月報 2026-06",
                cadence_label="月報",
                timezone_name="Asia/Taipei",
                start=date(2026, 6, 1),
                end_exclusive=date(2026, 7, 1),
                record_count=42,
                source_commit="abc123",
                charts=[],
            )

            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["source_commit"], "abc123")

    def test_calendar_bundle_uses_shared_generation_api(self) -> None:
        timestamp = int(datetime(2026, 1, 2, 8, tzinfo=UTC).timestamp())
        record = {
            "uts": timestamp,
            "artist": "Artist A",
            "track": "Song A",
            "album": "Album A",
        }

        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            data_path = root / "scrobbles.jsonl"
            output_dir = root / "report"
            output_dir.mkdir()
            for filename in ["period-comparison.svg", "listening-status.svg", "reunion-radar.svg", "forgotten-favorites.svg"]:
                (output_dir / filename).write_text("obsolete")
            data_path.write_text(json.dumps(record) + "\n", encoding="utf-8")

            manifest = generate_calendar_release_bundle(
                data_path=data_path,
                output_dir=output_dir,
                timezone_name="UTC",
                start=date(2026, 1, 1),
                end_exclusive=date(2026, 1, 8),
                title="Last.fm 週報測試",
                cadence_label="週報",
                source_commit="abc123",
            )

            notes = render_release_notes(manifest, output_dir, "owner/repo", "report-test")
            self.assertEqual(notes.count('<img '), len(manifest["charts"]))
            expected_collapsed = sum(
                float(ET.parse(output_dir / chart["path"]).getroot().attrib["height"]) > 500
                for chart in manifest["charts"]
            )
            self.assertGreater(expected_collapsed, 0)
            self.assertEqual(notes.count("<details>"), expected_collapsed)
            self.assertNotIn("<details open", notes)
            for chart in manifest["charts"]:
                self.assertIn(
                    f'https://github.com/owner/repo/releases/download/report-test/{chart["path"]}',
                    notes,
                )

            self.assertEqual(len(manifest["charts"]), 14)
            self.assertEqual(len(list(output_dir.glob("*.svg"))), 14)
            self.assertEqual(manifest["source_commit"], "abc123")
            self.assertEqual(manifest["start_date"], "2026-01-01")
            self.assertEqual(manifest["end_date"], "2026-01-07")
            self.assertTrue((output_dir / "manifest.json").exists())
            self.assertTrue(all((output_dir / chart["path"]).exists() for chart in manifest["charts"]))

    def test_regular_sunday_keeps_weekly_period(self) -> None:
        plans = due_releases(date(2026, 6, 21), "Asia/Taipei")

        self.assertEqual([plan.cadence for plan in plans], ["weekly"])
        self.assertEqual(plans[0].start_date, "2026-06-14")
        self.assertEqual(plans[0].end_date, "2026-06-20")

    def test_july_boundary_keeps_month_quarter_and_half_year(self) -> None:
        plans = due_releases(date(2026, 7, 1), "Asia/Taipei")

        self.assertEqual(
            [plan.cadence for plan in plans],
            ["monthly", "quarterly", "half-yearly"],
        )
        self.assertEqual(plans[0].start_date, "2026-06-01")
        self.assertEqual(plans[1].start_date, "2026-04-01")
        self.assertEqual(plans[2].start_date, "2026-01-01")
        self.assertTrue(all(plan.end_date == "2026-06-30" for plan in plans))

    def test_new_year_boundary_keeps_all_calendar_reports(self) -> None:
        plans = due_releases(date(2026, 1, 1), "Asia/Taipei")

        self.assertEqual(
            [plan.cadence for plan in plans],
            ["monthly", "quarterly", "half-yearly", "yearly"],
        )
        self.assertTrue(all(plan.end_date == "2025-12-31" for plan in plans))


if __name__ == "__main__":
    unittest.main()
