from __future__ import annotations

import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import UTC, date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from recap_charts import (  # noqa: E402
    RECAP_CHARTS,
    forgotten_favorites,
    generate_recap_charts_for_period,
    listening_status_series,
    period_bins,
    reunion_items,
)


def scrobble(
    played_at: str,
    artist: str,
    track: str,
    album: str = "Album",
) -> dict[str, object]:
    timestamp = int(datetime.fromisoformat(played_at).replace(tzinfo=UTC).timestamp())
    return {
        "uts": timestamp,
        "played_at": datetime.fromtimestamp(timestamp, UTC).isoformat(),
        "artist": artist,
        "track": track,
        "album": album,
    }


class RecapChartsTests(unittest.TestCase):
    timezone = ZoneInfo("UTC")

    def test_period_bins_adapt_without_changing_boundaries(self) -> None:
        daily, daily_label = period_bins(date(2026, 1, 1), date(2026, 1, 8))
        weekly, weekly_label = period_bins(date(2026, 1, 1), date(2026, 3, 1))
        monthly, monthly_label = period_bins(date(2026, 1, 15), date(2026, 7, 1))

        self.assertEqual((daily[0][0], daily[-1][1]), (date(2026, 1, 1), date(2026, 1, 8)))
        self.assertEqual((weekly[0][0], weekly[-1][1]), (date(2026, 1, 1), date(2026, 3, 1)))
        self.assertEqual((monthly[0][0], monthly[-1][1]), (date(2026, 1, 15), date(2026, 7, 1)))
        self.assertEqual((daily_label, weekly_label, monthly_label), ("每日", "每 7 天", "每月"))

    def test_listening_status_distinguishes_first_reunion_and_familiar(self) -> None:
        records = [
            scrobble("2026-01-01T08:00:00", "Artist A", "Song A"),
            scrobble("2026-04-10T08:00:00", "Artist A", "Song A"),
            scrobble("2026-04-10T09:00:00", "Artist B", "Song B"),
            scrobble("2026-04-11T08:00:00", "Artist A", "Song A"),
        ]
        _, values, _ = listening_status_series(
            records,
            self.timezone,
            date(2026, 4, 10),
            date(2026, 4, 12),
        )

        total = sum(values, start=type(values[0])())
        self.assertEqual(total["first"], 1)
        self.assertEqual(total["reunion"], 1)
        self.assertEqual(total["familiar"], 1)

    def test_reunion_requires_visible_previous_play(self) -> None:
        records = [
            scrobble("2026-01-01T08:00:00", "Artist A", "Song A"),
            scrobble("2026-04-10T08:00:00", "Artist A", "Song A"),
            scrobble("2026-04-10T09:00:00", "Artist B", "Song B"),
        ]
        items = reunion_items(
            records,
            self.timezone,
            date(2026, 4, 10),
            date(2026, 4, 11),
        )

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0][0], "Song A - Artist A")
        self.assertGreaterEqual(items[0][1], 90)

    def test_forgotten_favorites_use_the_period_tail(self) -> None:
        records = [
            scrobble("2026-01-01T08:00:00", "Artist A", "Song A"),
            scrobble("2026-01-02T08:00:00", "Artist A", "Song A"),
            scrobble("2026-01-03T08:00:00", "Artist B", "Song B"),
            scrobble("2026-01-07T08:00:00", "Artist B", "Song B"),
        ]
        items, recent_days = forgotten_favorites(
            records,
            self.timezone,
            date(2026, 1, 1),
            date(2026, 1, 9),
        )

        self.assertEqual(recent_days, 2)
        self.assertEqual([item[0] for item in items], ["Song A - Artist A"])

    def test_generate_bundle_writes_all_recap_charts(self) -> None:
        records = [
            scrobble("2026-01-01T08:00:00", "Artist A", "Song A"),
            scrobble("2026-01-02T09:00:00", "Artist A", "Song A"),
            scrobble("2026-01-03T23:00:00", "Artist B", "Song B", "Album B"),
        ]
        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir)
            manifest = generate_recap_charts_for_period(
                records=records,
                timezone=self.timezone,
                output_dir=output_dir,
                start=date(2026, 1, 1),
                end_exclusive=date(2026, 1, 8),
                period_label="週報",
                relative_manifest_paths=True,
            )

            self.assertEqual(len(manifest), len(RECAP_CHARTS))
            self.assertTrue(all((output_dir / item["path"]).exists() for item in manifest))
            self.assertTrue(all(item["period_end"] == "2026-01-07" for item in manifest))
            for item in manifest:
                ET.parse(output_dir / item["path"])

    def test_generate_bundle_tolerates_record_with_only_timestamp(self) -> None:
        record = scrobble("2026-01-01T08:00:00", "", "", "")
        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir)
            manifest = generate_recap_charts_for_period(
                records=[record],
                timezone=self.timezone,
                output_dir=output_dir,
                start=date(2026, 1, 1),
                end_exclusive=date(2026, 1, 2),
                period_label="日報測試",
                relative_manifest_paths=True,
            )

            self.assertEqual(len(manifest), len(RECAP_CHARTS))
            for item in manifest:
                ET.parse(output_dir / item["path"])


if __name__ == "__main__":
    unittest.main()
