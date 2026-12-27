"""Offline tests for the V0.5 builder and the published historical snapshot."""

from __future__ import annotations

import csv
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from build_historical_dataset import (  # noqa: E402
    BASE_URL,
    CALENDAR_SCHEMA,
    HistoricalDataError,
    SCHEMA,
    SUPPORTED_SEASONS,
    build_dataset,
    fetch_json_url,
    fetch_season,
    validate_seasons,
)


def calendar(season: int = 2022, rounds: int = 1) -> dict:
    return {"MRData": {"total": str(rounds), "offset": "0", "RaceTable": {"season": str(season), "Races": [
        {"season": str(season), "round": str(round_number), "raceName": f"Race {round_number}",
         "date": f"{season}-03-{round_number:02d}",
         "Circuit": {"circuitId": f"circuit_{round_number}"}}
        for round_number in range(1, rounds + 1)
    ]}}}


def result(season: int, round_number: int, driver_id: str, position: str = "1") -> dict:
    return {"season": str(season), "round": str(round_number), "raceName": f"Race {round_number}",
            "date": f"{season}-03-{round_number:02d}", "Circuit": {"circuitId": f"circuit_{round_number}"},
            "Results": [{"number": "44", "position": position, "positionText": position, "grid": "1", "laps": "57",
                         "status": "Finished", "points": "25", "Time": {"time": "1:30:00.000"},
                         "Driver": {"driverId": driver_id, "givenName": "Driver", "familyName": driver_id},
                         "Constructor": {"constructorId": "team", "name": "Team"}}]}


def page(total: int, *races: dict) -> dict:
    return {"MRData": {"total": str(total), "RaceTable": {"Races": list(races)}}}


def fetcher_for(season: int, calendar_payload: dict, pages: dict[int, dict]):
    def fetcher(url: str) -> dict:
        if url == f"{BASE_URL}{season}.json":
            return calendar_payload
        marker = "&offset="
        if url.startswith(f"{BASE_URL}{season}/results.json") and marker in url:
            offset = int(url.split(marker)[1])
            payload = pages[offset]
            payload["MRData"].setdefault("offset", str(offset))
            payload["MRData"]["RaceTable"].setdefault("season", str(season))
            return payload
        raise AssertionError(f"Unexpected URL {url}")
    return fetcher


class HistoricalDatasetTests(unittest.TestCase):
    def test_published_snapshot_matches_calendars_and_metadata(self) -> None:
        root = SCRIPTS.parent / "data" / "historical"
        meta = json.loads((root / "metadata.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["requested_seasons"], list(SUPPORTED_SEASONS))

        def read_rows(path, header):
            with path.open(encoding="utf-8", newline="") as file:
                reader = csv.DictReader(file, strict=True)
                self.assertEqual(reader.fieldnames, header)
                return list(reader)

        combined = read_rows(root / "driver_race_results.csv", SCHEMA)
        by_season = []
        for year in SUPPORTED_SEASONS:
            folder = root / "seasons" / str(year)
            calendar_rows = read_rows(folder / "race_calendar.csv", CALENDAR_SCHEMA)
            schedule = {int(r["round"]): r for r in calendar_rows}
            self.assertEqual(sorted(schedule), list(range(1, len(calendar_rows) + 1)))
            records = read_rows(folder / "driver_race_results.csv", SCHEMA)
            finished = {int(row["round"]) for row in records}
            for number, race in schedule.items():
                if race["race_date"] < meta["generated_at_utc"][:10]:
                    self.assertIn(number, finished)
            for row in records:
                self.assertEqual(row["season"], str(year))
                self.assertEqual({k: row[k] for k in CALENDAR_SCHEMA}, schedule[int(row["round"])])
                self.assertTrue(all(row[k] for k in SCHEMA if k != "finish_time"))
            self.assertEqual(meta["season_statistics"][str(year)], {
                "calendar_races": len(schedule),
                "completed_races": len({r["round"] for r in records}),
                "driver_results": len(records),
                "unique_drivers": len({r["driver_id"] for r in records}),
                "unique_constructors": len({r["constructor_id"] for r in records}),
            })
            by_season.extend(records)
        self.assertEqual(combined, by_season)
        self.assertEqual(len({(r["season"], r["round"], r["driver_id"]) for r in combined}), len(combined))
        self.assertEqual(meta["total_driver_results"], len(combined))
        self.assertEqual(meta["total_completed_races"], len({(r["season"], r["round"]) for r in combined}))
        self.assertEqual(meta["total_unique_drivers"], len({r["driver_id"] for r in combined}))
        self.assertEqual(meta["total_unique_constructors"], len({r["constructor_id"] for r in combined}))

    def test_refuses_unrelated_output_and_leftover_backup(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "historical"
            root.mkdir()
            (root / "user.txt").touch()
            with self.assertRaisesRegex(HistoricalDataError, "unrelated"):
                build_dataset([2022], root, fetcher=lambda _: self.fail("unexpected request"))
            backup = Path(directory) / ".historical.backup"
            backup.mkdir()
            with self.assertRaisesRegex(HistoricalDataError, "backup"):
                build_dataset([2022], root, fetcher=lambda _: self.fail("unexpected request"))
            self.assertTrue(backup.exists())
            self.assertTrue((root / "user.txt").exists())

    def test_successful_collection_and_repeated_execution_are_duplicate_free(self) -> None:
        source = fetcher_for(2022, calendar(2022, 2), {
            0: page(2, result(2022, 1, "one"), result(2022, 2, "two")),
        })
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "historical"
            first = build_dataset([2022], root, source)
            second = build_dataset([2022], root, source)
            self.assertEqual(first["total_driver_results"], 2)
            self.assertEqual(second["total_driver_results"], 2)
            with (root / "driver_race_results.csv").open(encoding="utf-8", newline="") as file:
                rows = list(csv.DictReader(file))
            self.assertEqual(len(rows), 2)
            self.assertEqual({row["driver_id"] for row in rows}, {"one", "two"})
            self.assertTrue((root / "seasons" / "2022" / "race_calendar.csv").exists())

    def test_pagination_collects_each_page(self) -> None:
        # The API can split a race across pages, even below the requested page size.
        source = fetcher_for(2022, calendar(2022, 2), {
            0: page(3, result(2022, 1, "one")),
            1: page(3, result(2022, 1, "two", "2"), result(2022, 2, "last")),
        })
        with tempfile.TemporaryDirectory() as directory:
            metadata = build_dataset([2022], Path(directory) / "historical", source)
        self.assertEqual(metadata["total_driver_results"], 3)

    def test_duplicate_records_are_rejected(self) -> None:
        duplicated = result(2022, 1, "same")
        duplicated["Results"].append(duplicated["Results"][0].copy())
        source = fetcher_for(2022, calendar(), {0: page(2, duplicated)})
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(HistoricalDataError):
                build_dataset([2022], Path(directory) / "historical", source)

    def test_missing_fields_and_invalid_seasons_are_rejected(self) -> None:
        malformed = result(2022, 1, "one")
        del malformed["Results"][0]["Driver"]["driverId"]
        source = fetcher_for(2022, calendar(), {0: page(1, malformed)})
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(HistoricalDataError):
                build_dataset([2022], Path(directory) / "historical", source)
        for invalid in ([], [2021], ["current"], ["2022;rm"]):
            with self.assertRaises(ValueError):
                validate_seasons(invalid)

    def test_duplicate_calendar_round_is_rejected(self) -> None:
        duplicate_calendar = calendar()
        duplicate_calendar["MRData"]["total"] = "2"
        duplicate_calendar["MRData"]["RaceTable"]["Races"].append(
            duplicate_calendar["MRData"]["RaceTable"]["Races"][0].copy()
        )
        source = fetcher_for(2022, duplicate_calendar, {0: page(0)})
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(HistoricalDataError):
                build_dataset([2022], Path(directory) / "historical", source)

    def test_incomplete_download_and_failed_update_preserve_existing_dataset(self) -> None:
        good_source = fetcher_for(2022, calendar(), {0: page(1, result(2022, 1, "one"))})
        bad_source = fetcher_for(2022, calendar(), {0: page(2, result(2022, 1, "one")), 1: page(2)})
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "historical"
            build_dataset([2022], root, good_source)
            before = {path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file()}
            with self.assertRaises(HistoricalDataError):
                build_dataset([2022], root, bad_source)
            after = {path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file()}
        self.assertEqual(before, after)

    def test_http_failure_retries_then_reports_error(self) -> None:
        error = urllib.error.HTTPError("https://example.test", 503, "Unavailable", {}, io.BytesIO())
        with patch("urllib.request.urlopen", side_effect=error) as mocked:
            with self.assertRaises(HistoricalDataError):
                fetch_json_url("https://example.test", retries=2, sleeper=lambda _: None)
        self.assertEqual(mocked.call_count, 3)

    def test_invalid_calendar_and_missing_completed_round(self) -> None:
        for field, value in (("round", "2"), ("date", "2022-02-29"), ("season", "2023")):
            schedule = calendar()
            schedule["MRData"]["RaceTable"]["Races"][0][field] = value
            with self.subTest(field=field), self.assertRaises(HistoricalDataError):
                fetch_season(2022, fetcher_for(2022, schedule, {}))
        truncated = calendar()
        truncated["MRData"]["total"] = "2"
        with self.assertRaisesRegex(HistoricalDataError, "1 of 2"):
            fetch_season(2022, fetcher_for(2022, truncated, {}))
        for results in (page(0), page(1, result(2022, 1, "one"))):
            with self.assertRaisesRegex(HistoricalDataError, "Missing results"):
                fetch_season(2022, fetcher_for(2022, calendar(2022, 2), {0: results}))

    def test_invalid_numeric_fields_and_optional_time(self) -> None:
        for field, bad in (("number", ""), ("grid", "-1"), ("position", "0"), ("position", "2"),
                           ("points", "NaN"), ("laps", "2.5"), ("status", []), ("Time", [])):
            race = result(2022, 1, "one")
            race["Results"][0][field] = bad
            with self.subTest(field=field, bad=bad), self.assertRaises(HistoricalDataError):
                fetch_season(2022, fetcher_for(2022, calendar(), {0: page(1, race)}))
        race = result(2022, 1, "one")
        del race["Results"][0]["Time"]
        rows, _ = fetch_season(2022, fetcher_for(2022, calendar(), {0: page(1, race)}))
        self.assertEqual(rows[0]["finish_time"], "")
        # Some retirees have elapsed milliseconds but no display time in Jolpica.
        race["Results"][0].update(status="Retired", Time={"millis": "7003407", "time": ""})
        rows, _ = fetch_season(2022, fetcher_for(2022, calendar(), {0: page(1, race)}))
        self.assertEqual(rows[0]["finish_time"], "")

    def test_pagination_offset_total_and_race_identity(self) -> None:
        for field, value in (("offset", "0"), ("total", "3")):
            second = page(2, result(2022, 1, "two", "2"))
            second["MRData"][field] = value
            source = fetcher_for(2022, calendar(), {0: page(2, result(2022, 1, "one")), 1: second})
            with self.subTest(field=field), self.assertRaises(HistoricalDataError):
                fetch_season(2022, source)
        for field, value in (("season", "2024"), ("round", "2"), ("raceName", "Wrong")):
            race = result(2022, 1, "one")
            race[field] = value
            with self.subTest(field=field), self.assertRaises(HistoricalDataError):
                fetch_season(2022, fetcher_for(2022, calendar(), {0: page(1, race)}))

    def test_rate_limit_timeout_and_backoff(self) -> None:
        delays = []
        error = urllib.error.HTTPError(BASE_URL, 429, "Busy", {"Retry-After": "6"}, io.BytesIO())
        with patch("urllib.request.urlopen", side_effect=[error, TimeoutError(), TimeoutError()]) as api:
            with self.assertRaises(HistoricalDataError):
                fetch_json_url(BASE_URL, timeout=7, retries=2, sleeper=delays.append)
        self.assertEqual(delays, [6, 2])
        self.assertEqual(api.call_args.kwargs["timeout"], 7)

    def test_two_seasons_and_protection_against_data_loss(self) -> None:
        def source(url):
            year = 2022 if "2022" in url else 2023
            return fetcher_for(year, calendar(year), {0: page(1, result(year, 1, "same"))})(url)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "historical"
            meta = build_dataset([2023, 2022, 2022], root, source)
            self.assertEqual(meta["total_completed_races"], 2)
            self.assertEqual(meta["total_unique_drivers"], 1)
            before = (root / "driver_race_results.csv").read_bytes()
            with self.assertRaisesRegex(HistoricalDataError, "subset"):
                build_dataset([2022], root, source)
            (root / "notes.txt").touch()
            with self.assertRaisesRegex(HistoricalDataError, "Unexpected"):
                build_dataset([2022, 2023], root, source)
            self.assertEqual((root / "driver_race_results.csv").read_bytes(), before)

    def test_rollback_on_publish_error_and_missing_previous_driver(self) -> None:
        source = fetcher_for(2022, calendar(), {0: page(1, result(2022, 1, "one"))})
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "historical"
            build_dataset([2022], root, source)
            before = (root / "driver_race_results.csv").read_bytes()
            changed = fetcher_for(2022, calendar(), {0: page(1, result(2022, 1, "two"))})
            with self.assertRaisesRegex(HistoricalDataError, "lost"):
                build_dataset([2022], root, changed)
            replace = os.replace

            def fail_second_rename(src, dst):
                if ".staging-" in src.name:
                    raise OSError("simulated publication failure")
                replace(src, dst)

            with patch("os.replace", side_effect=fail_second_rename), self.assertRaises(OSError):
                build_dataset([2022], root, source)
            self.assertEqual((root / "driver_race_results.csv").read_bytes(), before)
            self.assertEqual(list(Path(directory).iterdir()), [root])


if __name__ == "__main__":
    unittest.main(verbosity=2)
