from __future__ import annotations

import sys
import unittest
from datetime import date
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from plan_calendar_releases import due_releases  # noqa: E402


class CalendarReleaseTests(unittest.TestCase):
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
