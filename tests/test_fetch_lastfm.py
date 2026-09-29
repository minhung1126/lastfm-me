from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import fetch_lastfm  # noqa: E402
from lastfm_me import enrichment, lastfm_client  # noqa: E402
from lastfm_me.sync import compute_fetch_window, merge_records  # noqa: E402
from fixtures import recent_track, scrobble  # noqa: E402


class FakeResponse:
    def __init__(self, payload: dict[str, object]) -> None:
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def read(self) -> bytes:
        return self.payload


class FetchLastfmCharacterizationTests(unittest.TestCase):
    def test_normalize_track_preserves_current_jsonl_contract(self) -> None:
        record = fetch_lastfm.normalize_track(
            recent_track(
                1_700_000_000,
                artist="QWER",
                track="T.B.H",
                album="MANITO",
                loved="1",
            )
        )

        self.assertIsNotNone(record)
        assert record is not None
        self.assertEqual(record["uts"], 1_700_000_000)
        self.assertEqual(record["artist"], "QWER")
        self.assertEqual(record["track"], "T.B.H")
        self.assertEqual(record["album"], "MANITO")
        self.assertEqual(record["album_source"], "recenttracks")
        self.assertTrue(record["loved"])
        self.assertEqual(record["source"], "lastfm")
        self.assertEqual(record["id"], fetch_lastfm.stable_id(record))

    def test_normalize_track_skips_now_playing_and_missing_timestamp(self) -> None:
        self.assertIsNone(fetch_lastfm.normalize_track(recent_track(123, nowplaying=True)))
        payload = recent_track(123)
        payload.pop("date")
        self.assertIsNone(fetch_lastfm.normalize_track(payload))

    def test_stable_id_is_case_insensitive_for_artist_and_track(self) -> None:
        first = scrobble(123, artist="QWER", track="T.B.H")
        second = scrobble(123, artist="qwer", track="t.b.h")
        self.assertEqual(fetch_lastfm.stable_id(first), fetch_lastfm.stable_id(second))

    def test_merge_record_keeps_enriched_album_and_non_blank_image(self) -> None:
        existing = scrobble(
            123,
            album="Enriched Album",
            album_source="track.getInfo",
            image=[{"size": "large", "url": "https://example.invalid/enriched.jpg"}],
            album_lookup_status="track_not_found",
            album_lookup_error="old failure",
            loved=False,
        )
        existing["id"] = fetch_lastfm.stable_id(existing)
        incoming = scrobble(
            123,
            album="",
            image=[{"size": "large", "url": ""}],
            loved=True,
        )
        incoming["id"] = fetch_lastfm.stable_id(incoming)

        merged = fetch_lastfm.merge_record(existing, incoming)

        self.assertEqual(merged["album"], "Enriched Album")
        self.assertEqual(merged["album_source"], "track.getInfo")
        self.assertEqual(merged["image"][0]["url"], "https://example.invalid/enriched.jpg")
        self.assertTrue(merged["loved"])
        self.assertNotIn("album_lookup_status", merged)
        self.assertNotIn("album_lookup_error", merged)

    def test_jsonl_round_trip_recomputes_ids_and_writes_deterministically(self) -> None:
        records = [
            scrobble(200, artist="B", track="Second", album="Album 2", id="stale"),
            scrobble(100, artist="A", track="First", album="Album 1"),
        ]
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "nested" / "scrobbles.jsonl"
            fetch_lastfm.write_jsonl(path, records)
            written = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            loaded = fetch_lastfm.read_existing(path)

        self.assertEqual([item["uts"] for item in written], [100, 200])
        self.assertEqual([item["uts"] for item in loaded], [100, 200])
        self.assertTrue(all(item["id"] == fetch_lastfm.stable_id(item) for item in loaded))

    def test_fetch_recent_tracks_paginates_and_respects_max_pages(self) -> None:
        pages = {
            1: {"recenttracks": {"@attr": {"totalPages": "3"}, "track": [recent_track(101)]}},
            2: {"recenttracks": {"@attr": {"totalPages": "3"}, "track": [recent_track(102)]}},
        }

        def fake_request(params: dict[str, object]) -> dict[str, object]:
            return pages[int(params["page"])]

        with patch.object(lastfm_client, "request_json", side_effect=fake_request) as request_json, patch.object(
            lastfm_client.time, "sleep"
        ) as sleep, patch("sys.stderr", new_callable=io.StringIO) as stderr:
            records = fetch_lastfm.fetch_recent_tracks(
                api_key="key",
                username="user",
                from_ts=1,
                to_ts=999,
                max_pages=2,
                sleep_seconds=0.25,
            )

        self.assertEqual([record["uts"] for record in records], [101, 102])
        self.assertEqual(request_json.call_count, 2)
        sleep.assert_called_once_with(0.25)
        self.assertIn("LASTFM_FETCH_MAX_PAGES=2", stderr.getvalue())

    def test_request_json_retries_transient_errors(self) -> None:
        with patch.object(
            lastfm_client.urllib.request,
            "urlopen",
            side_effect=[urllib.error.URLError("temporary"), FakeResponse({"ok": True})],
        ) as urlopen, patch.object(lastfm_client.time, "sleep") as sleep:
            result = lastfm_client.request_json({"method": "test"}, retries=3)

        self.assertEqual(result, {"ok": True})
        self.assertEqual(urlopen.call_count, 2)
        sleep.assert_called_once_with(2)

    def test_request_json_does_not_retry_lastfm_track_not_found(self) -> None:
        response = FakeResponse({"error": 6, "message": "Track not found"})
        with patch.object(lastfm_client.urllib.request, "urlopen", return_value=response) as urlopen, patch.object(
            lastfm_client.time, "sleep"
        ) as sleep:
            with self.assertRaises(lastfm_client.LastfmApiError) as raised:
                lastfm_client.request_json({"method": "track.getInfo"}, retries=3)

        self.assertEqual(raised.exception.code, "6")
        self.assertEqual(urlopen.call_count, 1)
        sleep.assert_not_called()

    def test_sync_window_uses_overlap_for_existing_data(self) -> None:
        existing = [scrobble(10_000, id="existing")]
        from datetime import UTC, datetime

        from_ts, to_ts = compute_fetch_window(
            existing,
            datetime.fromtimestamp(20_000, UTC),
            overlap_hours=1,
            backfill_days=400,
        )

        self.assertEqual(from_ts, 6_400)
        self.assertEqual(to_ts, 20_000)

    def test_merge_records_reports_new_items_and_merges_duplicates(self) -> None:
        existing = [scrobble(100, album="Enriched", id=fetch_lastfm.stable_id(scrobble(100)))]
        fetched = [
            scrobble(100, album="", id=fetch_lastfm.stable_id(scrobble(100))),
            scrobble(200, album="New", id=fetch_lastfm.stable_id(scrobble(200))),
        ]

        merged, added = merge_records(existing, fetched)

        self.assertEqual(added, 1)
        self.assertEqual(len(merged), 2)
        by_uts = {item["uts"]: item for item in merged}
        self.assertEqual(by_uts[100]["album"], "Enriched")

    def test_album_enrichment_reuses_cache_for_duplicate_tracks(self) -> None:
        records = [
            scrobble(200, artist="QWER", track="T.B.H", album=""),
            scrobble(100, artist="QWER", track="T.B.H", album=""),
        ]
        album_info = {
            "album": "MANITO",
            "album_mbid": "album-mbid",
            "image": [{"size": "large", "url": "https://example.invalid/manito.jpg"}],
        }
        with patch.object(enrichment, "fetch_track_album_info", return_value=(album_info, None)) as lookup:
            updated = fetch_lastfm.enrich_missing_albums(records, "key", max_lookups=10, sleep_seconds=0)

        self.assertEqual(updated, 2)
        self.assertEqual(lookup.call_count, 1)
        self.assertTrue(all(record["album"] == "MANITO" for record in records))
        self.assertTrue(all(record["album_source"] == "track.getInfo" for record in records))

    def test_album_enrichment_respects_lookup_limit_and_previous_not_found_marker(self) -> None:
        records = [
            scrobble(300, artist="A", track="One", album=""),
            scrobble(
                200,
                artist="B",
                track="Two",
                album="",
                album_lookup_status=fetch_lastfm.ALBUM_LOOKUP_NOT_FOUND_STATUS,
            ),
            scrobble(100, artist="C", track="Three", album=""),
        ]
        lookup_result = ({"album": "Found", "album_mbid": "", "image": []}, None)
        with patch.object(enrichment, "fetch_track_album_info", return_value=lookup_result) as lookup:
            updated = fetch_lastfm.enrich_missing_albums(records, "key", max_lookups=1, sleep_seconds=0)

        self.assertEqual(updated, 1)
        self.assertEqual(lookup.call_count, 1)
        self.assertEqual(records[0]["album"], "Found")
        self.assertEqual(records[1]["album"], "")
        self.assertEqual(records[2]["album"], "")


if __name__ == "__main__":
    unittest.main()
