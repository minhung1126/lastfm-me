from __future__ import annotations

import sys
import os
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fixtures import scrobble
from fixtures import recent_track
import fetch_lastfm
from test_fetch_lastfm import FakeResponse
from lastfm_me import enrichment, lastfm_client
from lastfm_me.scrobbles import merge_record, positive_duration_ms
from lastfm_me.storage import read_existing, write_jsonl


class DurationTests(unittest.TestCase):
    now = datetime(2026, 10, 6, tzinfo=UTC)

    def test_track_info_reads_milliseconds_and_falls_back_from_mbid(self) -> None:
        record = scrobble(100, track_mbid="unknown-mbid")
        error = enrichment.LastfmApiError(6, "Track not found")
        with patch.object(enrichment, "request_json", side_effect=[error, {"track": {"duration": "180000"}}]) as lookup:
            info, failure = enrichment.fetch_track_album_info("key", record)
        self.assertIsNone(failure)
        self.assertEqual(info["duration_ms"], 180000)
        self.assertEqual(lookup.call_args_list[0].args[0]["mbid"], "unknown-mbid")
        self.assertIn("artist", lookup.call_args_list[1].args[0])

    def test_invalid_duration_is_not_treated_as_zero_minutes(self) -> None:
        for value in [None, "", "0", 0, -1, "bad", True, 1.5]:
            self.assertEqual(positive_duration_ms(value), 0)
            self.assertEqual(enrichment.duration_metadata({"track": {"name": "song", "duration": value}}),
                             {"duration_lookup_status": "unavailable"})

    def test_mbid_duration_without_album_still_allows_album_fallback(self) -> None:
        record = scrobble(100, track_mbid="mbid", album="")
        responses = [{"track": {"duration": "180000"}},
                     {"track": {"duration": "0", "album": {"title": "Found"}}}]
        with patch.object(enrichment, "request_json", side_effect=responses) as lookup:
            metadata, failure = enrichment.fetch_track_album_info("key", record)
        self.assertEqual(lookup.call_count, 2)
        self.assertIsNone(failure)
        self.assertEqual(metadata["album"], "Found")
        self.assertEqual(metadata["duration_ms"], 180000)

    def test_duplicate_tracks_share_lookup_and_persist_across_runs(self) -> None:
        records = [scrobble(100), scrobble(200)]
        with patch.object(enrichment, "fetch_track_album_info", return_value=({"duration_ms": 180000}, None)) as lookup:
            enrichment.enrich_missing_durations(records, "key", 200, 0, now=self.now)
        self.assertEqual(lookup.call_count, 1)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.jsonl"
            write_jsonl(path, records)
            restored = read_existing(path) + [scrobble(300)]
            with patch.object(enrichment, "fetch_track_album_info") as lookup:
                enrichment.enrich_missing_durations(restored, "key", 200, 0, now=self.now)
            lookup.assert_not_called()
            self.assertTrue(all(record["duration_ms"] == 180000 for record in restored))

    def test_album_lookup_is_reused_for_duration(self) -> None:
        records = [scrobble(100, album="")]
        cache = {}
        metadata = {"album": "Found", "album_mbid": "", "image": [], "duration_ms": 240000}
        with patch.object(enrichment, "fetch_track_album_info", return_value=(metadata, None)) as lookup:
            enrichment.enrich_missing_albums(records, "key", 200, 0, cache)
            enrichment.enrich_missing_durations(records, "key", 200, 0, cache, now=self.now)
        self.assertEqual(lookup.call_count, 1)
        self.assertEqual(records[0]["album"], "Found")
        self.assertEqual(records[0]["duration_ms"], 240000)

    def test_zero_duration_is_negative_cached_and_retried_after_thirty_days(self) -> None:
        records = [scrobble(100)]
        metadata = {"duration_lookup_status": "unavailable"}
        with patch.object(enrichment, "fetch_track_album_info", return_value=(metadata, None)) as lookup:
            enrichment.enrich_missing_durations(records, "key", 200, 0, now=self.now)
            records.append(scrobble(200))
            enrichment.enrich_missing_durations(records, "key", 200, 0, now=self.now + timedelta(days=1))
            self.assertEqual(lookup.call_count, 1)
            enrichment.enrich_missing_durations(records, "key", 200, 0, now=self.now + timedelta(days=30))
            self.assertEqual(lookup.call_count, 2)
        self.assertNotIn("duration_ms", records[0])

    def test_transient_failures_are_not_persisted(self) -> None:
        records = [scrobble(100), scrobble(200)]
        with patch.object(enrichment, "fetch_track_album_info", return_value=(None, None)) as lookup:
            enrichment.enrich_missing_durations(records, "key", 200, 0, now=self.now)
            self.assertEqual(lookup.call_count, 1)
            enrichment.enrich_missing_durations(records, "key", 200, 0, now=self.now)
            self.assertEqual(lookup.call_count, 2)
        self.assertNotIn("duration_lookup_status", records[0])

    def test_not_found_can_recover_after_negative_cache_expires(self) -> None:
        records = [scrobble(100)]
        failure = enrichment.album_lookup_not_found_failure(enrichment.LastfmApiError(6, "Track not found"))
        with patch.object(enrichment, "fetch_track_album_info", side_effect=[(None, failure), ({"duration_ms": 200000}, None)]) as lookup:
            enrichment.enrich_missing_durations(records, "key", 200, 0, now=self.now)
            self.assertEqual(records[0]["duration_lookup_status"], "track_not_found")
            enrichment.enrich_missing_durations(records, "key", 200, 0, now=self.now + timedelta(days=1))
            self.assertEqual(lookup.call_count, 1)
            enrichment.enrich_missing_durations(records, "key", 200, 0, now=self.now + timedelta(days=30))
            self.assertEqual(lookup.call_count, 2)
            self.assertEqual(records[0]["duration_ms"], 200000)
            self.assertEqual(records[0]["duration_lookup_status"], "ok")

    def test_lookup_limit_and_existing_duration_are_respected(self) -> None:
        records = [scrobble(100, track="One", duration_ms=180000), scrobble(200, track="Two"), scrobble(300, track="Three")]
        with patch.object(enrichment, "fetch_track_album_info", return_value=({"duration_ms": 240000}, None)) as lookup:
            enrichment.enrich_missing_durations(records, "key", 1, 0, now=self.now)
        self.assertEqual(lookup.call_count, 1)
        self.assertEqual(records[0]["duration_ms"], 180000)
        self.assertNotIn("duration_ms", records[1])
        self.assertEqual(records[2]["duration_ms"], 240000)

    def test_refetch_never_replaces_known_duration_with_zero_or_negative_status(self) -> None:
        existing = scrobble(100, duration_ms=180000, duration_lookup_status="ok")
        incoming = scrobble(100, duration_ms=0, duration_lookup_status="unavailable")
        merged = merge_record(existing, incoming)
        self.assertEqual(merged["duration_ms"], 180000)
        self.assertEqual(merged["duration_lookup_status"], "ok")

    def test_cli_fetch_enrich_and_refetch_preserve_cached_metadata_and_dry_run(self) -> None:
        recent = {"recenttracks": {"@attr": {"totalPages": "1"},
                                  "track": [recent_track(100, album=""), recent_track(200, album="")]}}
        info = {"track": {"duration": "180000", "album": {"title": "Enriched"}}}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scrobbles.jsonl"
            argv = ["fetch_lastfm.py", "--data", str(path), "--sleep-seconds", "0"]
            with patch.dict(os.environ, {"LASTFM_API_KEY": "test-key", "LASTFM_USERNAME": "test-user"}, clear=True), \
                 patch.object(sys, "argv", argv), \
                 patch.object(lastfm_client.urllib.request, "urlopen", side_effect=[FakeResponse(recent), FakeResponse(info)]) as http:
                self.assertEqual(fetch_lastfm.main(), 0)
                self.assertEqual(http.call_count, 2)
            before = path.read_bytes()
            self.assertNotIn(b"test-key", before)
            records = read_existing(path)
            self.assertTrue(all(item["duration_ms"] == 180000 and item["album"] == "Enriched" for item in records))
            with patch.dict(os.environ, {"LASTFM_API_KEY": "test-key", "LASTFM_USERNAME": "test-user"}, clear=True), \
                 patch.object(sys, "argv", argv + ["--dry-run"]), \
                 patch.object(lastfm_client.urllib.request, "urlopen", return_value=FakeResponse(recent)) as http:
                self.assertEqual(fetch_lastfm.main(), 0)
                self.assertEqual(http.call_count, 1)
            self.assertEqual(path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
