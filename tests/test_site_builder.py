from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import unittest
from datetime import UTC, date, datetime
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_site as build_site_cli  # noqa: E402
from fixtures import scrobble, scrobble_at  # noqa: E402
from lastfm_me.site_builder import (  # noqa: E402
    LASTFM_PLACEHOLDER_HASH,
    best_image_url,
    build_site,
    compile_history_payload,
)


WEB_DIR = Path(__file__).resolve().parents[1] / "web"


class SiteBuilderTests(unittest.TestCase):
    def test_best_image_url_filters_placeholder_and_picks_highest_resolution(self) -> None:
        images = [
            {"size": "small", "url": "https://example.invalid/small.jpg"},
            {"size": "extralarge", "url": f"https://lastfm.freetls.fastly.net/i/u/300x300/{LASTFM_PLACEHOLDER_HASH}.png"},
            {"size": "large", "url": "https://example.invalid/large.jpg"},
            {"size": "medium", "url": "javascript:alert(1)"},
        ]
        self.assertEqual(best_image_url(images), "https://example.invalid/large.jpg")
        self.assertEqual(
            best_image_url([{"size": "extralarge", "url": f"https://x.invalid/{LASTFM_PLACEHOLDER_HASH}.png"}]),
            "",
        )

    def test_compile_payload_respects_timezone_today_cutoff_and_durations(self) -> None:
        # 2026-06-14T16:30:00Z -> 2026-06-15 00:30 Asia/Taipei (Monday, weekday=0)
        # 2026-06-16T01:00:00Z -> 2026-06-16 09:00 Asia/Taipei (excluded when today=2026-06-16)
        records = [
            {
                **scrobble_at("2026-06-14T16:30:00", "tripleS", "World Wild Women", album="<World Wild Women>"),
                "duration_ms": 180000,
                "image": [{"size": "extralarge", "url": "https://example.invalid/cover.jpg"}],
                "url": "https://www.last.fm/music/tripleS/_/World+Wild+Women",
                "loved": True,
            },
            {
                **scrobble_at("2026-06-14T17:00:00", "tripleS", "World Wild Women", album="<World Wild Women>"),
                "duration_ms": 0,
            },
            {
                **scrobble_at("2026-06-15T10:00:00", "QWER", "T.B.H", album="1st Mini Album 'MANITO'"),
            },
            {
                **scrobble_at("2026-06-16T01:00:00", "QWER", "Today Track"),
            },
        ]

        payload = compile_history_payload(
            records=records,
            timezone_name="Asia/Taipei",
            username="minhung1126",
            source_commit="abc1234",
            today_override=date(2026, 6, 16),
        )

        meta = payload["meta"]
        self.assertEqual(meta["raw_record_count"], 4)
        self.assertEqual(meta["excluded_today_count"], 1)
        self.assertEqual(meta["total_scrobbles"], 3)
        self.assertEqual(meta["first_date"], "2026-06-15")
        self.assertEqual(meta["last_date"], "2026-06-15")
        self.assertEqual(meta["duration_covered"], 2)
        self.assertAlmostEqual(meta["total_hours"], 0.1)

        first_event = payload["events"][0]
        # [uts, day_offset, hour, minute, weekday, track_id]
        self.assertEqual(first_event[1], 0)
        self.assertEqual(first_event[2], 0)
        self.assertEqual(first_event[3], 30)
        self.assertEqual(first_event[4], 0)

        album_names = {al["name"] for al in payload["albums"]}
        self.assertIn("<World Wild Women>", album_names)
        self.assertIn("1st Mini Album 'MANITO'", album_names)

        included_today = compile_history_payload(
            records=records,
            timezone_name="Asia/Taipei",
            today_override=date(2026, 6, 16),
            include_today=True,
        )
        self.assertEqual(included_today["meta"]["excluded_today_count"], 0)
        self.assertEqual(included_today["meta"]["total_scrobbles"], 4)

    def test_empty_and_timestamp_only_records_do_not_crash(self) -> None:
        empty_payload = compile_history_payload(
            records=[],
            timezone_name="UTC",
            today_override=date(2026, 7, 1),
        )
        self.assertEqual(empty_payload["meta"]["total_scrobbles"], 0)
        self.assertIsNone(empty_payload["meta"]["first_date"])
        self.assertEqual(empty_payload["events"], [])
        self.assertEqual(empty_payload["milestones"], [])

        minimal = [scrobble(1_781_504_924, artist="", track="", album="")]
        minimal_payload = compile_history_payload(
            records=minimal,
            timezone_name="UTC",
            today_override=date(2026, 7, 1),
        )
        self.assertEqual(minimal_payload["meta"]["total_scrobbles"], 1)
        self.assertEqual(minimal_payload["events"][0][5], -1)

    def test_chapters_and_milestones_generation(self) -> None:
        base_day = date(2026, 6, 15)
        records = []
        # 105 records spanning June and July across 3 artists
        for i in range(105):
            day = base_day.toordinal() + (i % 20)
            d = date.fromordinal(day)
            records.append(
                scrobble_at(f"{d.isoformat()}T12:{i % 60:02d}:00", f"Artist {i % 3}", f"Track {i % 5}")
            )
        payload = compile_history_payload(
            records=records,
            timezone_name="UTC",
            today_override=date(2026, 8, 1),
        )
        chapters = payload["chapters"]
        self.assertEqual(len(chapters["years"]), 1)
        self.assertEqual(len(chapters["months"]), 2)
        self.assertGreaterEqual(len(chapters["quarters"]), 2)
        self.assertGreaterEqual(len(chapters["weeks"]), 3)

        kinds = {m["kind"] for m in payload["milestones"]}
        self.assertIn("first_scrobble", kinds)
        self.assertIn("scrobble_count", kinds)
        self.assertIn("peak_day", kinds)
        self.assertIn("longest_streak", kinds)

    def test_build_site_outputs_valid_assets_and_cleans_stale_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data_path = root / "scrobbles.jsonl"
            output_dir = root / "site"
            stale_file = output_dir / "charts" / "old.svg"
            stale_file.parent.mkdir(parents=True)
            stale_file.write_text("<svg/>", encoding="utf-8")

            records = [
                scrobble_at("2026-06-15T08:00:00", "QWER", "T.B.H", album="MANITO"),
                scrobble_at("2026-06-16T09:00:00", "QWER", "Dreamer", album="MANITO"),
            ]
            data_path.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")

            payload, manifest = build_site(
                data_path=data_path,
                output_dir=output_dir,
                web_dir=WEB_DIR,
                timezone_name="Asia/Taipei",
                username="tester",
                source_commit="deadbeef",
                now_override=datetime(2026, 6, 20, 12, 0, tzinfo=UTC),
            )

            self.assertFalse(stale_file.exists())
            self.assertTrue((output_dir / ".nojekyll").exists())
            self.assertTrue((output_dir / "index.html").exists())
            self.assertTrue((output_dir / "data" / "history.json").exists())
            self.assertTrue((output_dir / "manifest.json").exists())
            self.assertEqual(manifest["source_commit"], "deadbeef")
            self.assertEqual(payload["meta"]["total_scrobbles"], 2)

            # Verify every relative HTML and JS module reference resolves inside output_dir
            index_html = (output_dir / "index.html").read_text(encoding="utf-8")
            self.assertNotRegex(index_html, r"charts/[^\"']+\.svg")
            for ref in re.findall(r'(?:href|src)="(\./[^"]+)"', index_html):
                self.assertTrue((output_dir / ref.removeprefix("./")).is_file(), f"Missing asset: {ref}")

            for js_file in (output_dir / "js").rglob("*.js"):
                text = js_file.read_text(encoding="utf-8")
                for imp in re.findall(r'from\s+"(\.[^"]+)"', text):
                    target = (js_file.parent / imp).resolve()
                    self.assertTrue(target.is_file(), f"Broken JS import {imp} in {js_file.name}")

    def test_build_site_cli_entrypoint(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data_path = root / "scrobbles.jsonl"
            out_dir = root / "site"
            data_path.write_text(
                json.dumps(scrobble_at("2026-06-15T08:00:00", "QWER", "T.B.H")) + "\n",
                encoding="utf-8",
            )
            argv = [
                "build_site.py",
                "--data",
                str(data_path),
                "--output",
                str(out_dir),
                "--web-dir",
                str(WEB_DIR),
                "--today",
                "2026-06-20",
                "--source-commit",
                "cafebabe",
            ]
            with patch.dict(os.environ, {"LASTFM_USERNAME": "cli-user"}, clear=True), patch.object(
                sys, "argv", argv
            ):
                rc = build_site_cli.main()
            self.assertEqual(rc, 0)
            manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["source_commit"], "cafebabe")
            history = json.loads((out_dir / "data" / "history.json").read_text(encoding="utf-8"))
            self.assertEqual(history["meta"]["username"], "cli-user")


if __name__ == "__main__":
    unittest.main()
