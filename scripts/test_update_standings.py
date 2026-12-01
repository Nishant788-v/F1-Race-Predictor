"""Automated tests for V0.4 Jolpica API integration and CSV generation."""

from __future__ import annotations

import csv
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from fetch_race_results import (
    ApiFetchError,
    fetch_json_url,
    fetch_season_calendar_and_results,
    parse_race_calendar,
    parse_race_results_page,
    validate_season,
)
from update_standings import (
    parse_constructor_standings,
    parse_driver_standings,
    update_all_standings,
)


def snapshot_files(root: Path) -> dict[str, bytes]:
    """Return every published artifact so a failed update can be compared byte-for-byte."""
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


def make_sample_driver_payload(season: str = "2026", round_num: str = "16") -> dict:
    return {
        "MRData": {
            "StandingsTable": {
                "StandingsLists": [
                    {
                        "season": season,
                        "round": round_num,
                        "DriverStandings": [
                            {
                                "position": "1",
                                "points": "320",
                                "wins": "8",
                                "Driver": {
                                    "driverId": "antonelli",
                                    "permanentNumber": "12",
                                    "code": "ANT",
                                    "givenName": "Andrea Kimi",
                                    "familyName": "Antonelli",
                                    "nationality": "Italian",
                                },
                                "Constructors": [
                                    {"constructorId": "mercedes", "name": "Mercedes"}
                                ],
                            },
                            {
                                "position": "2",
                                "points": "65.5",
                                "wins": "0",
                                "Driver": {
                                    "driverId": "lawson",
                                    "code": "LAW",
                                    "givenName": "Liam",
                                    "familyName": "Lawson",
                                    "nationality": "New Zealander",
                                },
                                "Constructors": [
                                    {"constructorId": "red_bull", "name": "Red Bull"},
                                    {"constructorId": "rb", "name": "Racing Bulls"},
                                ],
                            },
                        ],
                    }
                ]
            }
        }
    }


def make_sample_constructor_payload(season: str = "2026", round_num: str = "16") -> dict:
    return {
        "MRData": {
            "StandingsTable": {
                "StandingsLists": [
                    {
                        "season": season,
                        "round": round_num,
                        "ConstructorStandings": [
                            {
                                "position": "1",
                                "points": "556",
                                "wins": "11",
                                "Constructor": {
                                    "constructorId": "mercedes",
                                    "name": "Mercedes",
                                    "nationality": "German",
                                },
                            }
                        ],
                    }
                ]
            }
        }
    }


def make_sample_calendar_payload(season: str = "2026") -> dict:
    return {
        "MRData": {
            "RaceTable": {
                "Races": [
                    {
                        "season": season,
                        "round": "1",
                        "raceName": "Australian Grand Prix",
                        "date": "2026-03-08",
                        "time": "04:00:00Z",
                        "Circuit": {
                            "circuitId": "albert_park",
                            "circuitName": "Albert Park Grand Prix Circuit",
                            "Location": {
                                "locality": "Melbourne",
                                "country": "Australia",
                            },
                        },
                    }
                ]
            }
        }
    }


def make_sample_results_payload(season: str = "2026") -> dict:
    return {
        "MRData": {
            "total": "2",
            "RaceTable": {
                "Races": [
                    {
                        "season": season,
                        "round": "1",
                        "raceName": "Australian Grand Prix",
                        "date": "2026-03-08",
                        "Circuit": {"circuitName": "Albert Park Grand Prix Circuit"},
                        "Results": [
                            {
                                "number": "63",
                                "position": "1",
                                "points": "25",
                                "grid": "1",
                                "laps": "58",
                                "status": "Finished",
                                "Time": {"time": "1:23:06.801"},
                                "Driver": {
                                    "givenName": "George",
                                    "familyName": "Russell",
                                },
                                "Constructor": {"name": "Mercedes"},
                            },
                            {
                                "number": "12",
                                "position": "2",
                                "points": "18",
                                "grid": "2",
                                "laps": "58",
                                "status": "Finished",
                                "Time": {"time": "+2.100"},
                                "Driver": {
                                    "givenName": "Andrea Kimi",
                                    "familyName": "Antonelli",
                                },
                                "Constructor": {"name": "Mercedes"},
                            },
                        ],
                    }
                ]
            },
        }
    }


class TestStandingsIntegration(unittest.TestCase):
    def test_validate_season(self) -> None:
        self.assertEqual(validate_season("current"), "current")
        self.assertEqual(validate_season(" CURRENT "), "current")
        self.assertEqual(validate_season("2026"), "2026")
        for bad in ("", "abc", "1900", "2026;ls", "25"):
            with self.assertRaises(ValueError):
                validate_season(bad)

    def test_valid_driver_and_constructor_parsing(self) -> None:
        season, rnd, drivers = parse_driver_standings(make_sample_driver_payload())
        self.assertEqual((season, rnd), ("2026", "16"))
        self.assertEqual(len(drivers), 2)
        self.assertEqual(drivers[0]["driver_name"], "Andrea Kimi Antonelli")
        self.assertEqual(drivers[0]["number"], "12")
        self.assertEqual(drivers[1]["number"], "0")  # missing permanentNumber fallback
        self.assertEqual(drivers[1]["team"], "Racing Bulls")  # latest constructor
        self.assertEqual(drivers[1]["points"], "65.5")

        c_season, c_rnd, constructors = parse_constructor_standings(make_sample_constructor_payload())
        self.assertEqual((c_season, c_rnd), ("2026", "16"))
        self.assertEqual(constructors[0]["team"], "Mercedes")
        self.assertEqual(constructors[0]["points"], "556")

    def test_standings_round_mismatch_rejected_before_writing(self) -> None:
        responses = {
            "https://api.jolpi.ca/ergast/f1/2026/driverStandings.json": make_sample_driver_payload(),
            "https://api.jolpi.ca/ergast/f1/2026/constructorStandings.json": make_sample_constructor_payload(
                round_num="15"
            ),
        }

        with tempfile.TemporaryDirectory() as tmp_dir:
            output_dir = Path(tmp_dir)
            with self.assertRaises(ApiFetchError):
                update_all_standings(
                    "2026", output_dir, fetcher=lambda url: responses[url], include_race_results=False
                )
            self.assertEqual(snapshot_files(output_dir), {})

    def test_empty_standings_raise_validation_error(self) -> None:
        empty_lists = {"MRData": {"StandingsTable": {"StandingsLists": []}}}
        with self.assertRaises(ApiFetchError):
            parse_driver_standings(empty_lists)
        with self.assertRaises(ApiFetchError):
            parse_constructor_standings(empty_lists)

        zero_entries = {
            "MRData": {
                "StandingsTable": {
                    "StandingsLists": [{"season": "2026", "round": "1", "DriverStandings": []}]
                }
            }
        }
        with self.assertRaises(ApiFetchError):
            parse_driver_standings(zero_entries)

    def test_malformed_or_missing_api_fields(self) -> None:
        bad_payloads = [
            {},
            {"MRData": {"StandingsTable": {}}},
            {
                "MRData": {
                    "StandingsTable": {
                        "StandingsLists": [
                            {
                                "season": "2026",
                                "round": "1",
                                "DriverStandings": [
                                    {
                                        "position": "1",
                                        "points": "-10",
                                        "wins": "0",
                                        "Driver": {
                                            "givenName": "Max",
                                            "familyName": "Verstappen",
                                            "nationality": "Dutch",
                                        },
                                    }
                                ],
                            }
                        ]
                    }
                }
            },
            {
                "MRData": {
                    "StandingsTable": {
                        "StandingsLists": [
                            {
                                "season": "2026",
                                "round": "1",
                                "DriverStandings": [
                                    {
                                        "position": "abc",
                                        "points": "10",
                                        "wins": "0",
                                        "Driver": {"givenName": "A", "familyName": "B", "nationality": "C"},
                                    }
                                ],
                            }
                        ]
                    }
                }
            },
        ]
        for payload in bad_payloads:
            with self.assertRaises(ApiFetchError):
                parse_driver_standings(payload)

        nan_points = make_sample_driver_payload()
        nan_points["MRData"]["StandingsTable"]["StandingsLists"][0]["DriverStandings"][0]["points"] = "NaN"
        with self.assertRaises(ApiFetchError):
            parse_driver_standings(nan_points)

    def test_network_failures_and_invalid_json(self) -> None:
        with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("DNS failure")):
            with self.assertRaises(ApiFetchError):
                fetch_json_url("https://api.jolpi.ca/ergast/f1/current/driverStandings.json")

        with patch("urllib.request.urlopen", side_effect=TimeoutError("timed out")):
            with self.assertRaises(ApiFetchError):
                fetch_json_url("https://api.jolpi.ca/ergast/f1/current/driverStandings.json")

        http_err = urllib.error.HTTPError(
            url="https://api.jolpi.ca/ergast/f1/current/driverStandings.json",
            code=503,
            msg="Service Unavailable",
            hdrs=None,
            fp=io.BytesIO(b""),
        )
        with patch("urllib.request.urlopen", side_effect=http_err):
            with self.assertRaises(ApiFetchError):
                fetch_json_url("https://api.jolpi.ca/ergast/f1/current/driverStandings.json")

        class BadJsonResp:
            status = 200
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self):
                return b"{not valid json"

        with patch("urllib.request.urlopen", return_value=BadJsonResp()):
            with self.assertRaises(ApiFetchError):
                fetch_json_url("https://api.jolpi.ca/ergast/f1/current/driverStandings.json")

    def test_csv_generation_and_all_existing_data_preserved_after_late_api_failure(self) -> None:
        responses = {
            "https://api.jolpi.ca/ergast/f1/2026/driverStandings.json": make_sample_driver_payload(),
            "https://api.jolpi.ca/ergast/f1/2026/constructorStandings.json": make_sample_constructor_payload(),
            "https://api.jolpi.ca/ergast/f1/2026.json": make_sample_calendar_payload(),
            "https://api.jolpi.ca/ergast/f1/2026/results.json?limit=100&offset=0": make_sample_results_payload(),
        }

        def fake_fetcher(url: str) -> dict:
            if url not in responses:
                raise ApiFetchError(f"Unexpected URL: {url}")
            return responses[url]

        with tempfile.TemporaryDirectory() as tmp_dir:
            out_dir = Path(tmp_dir)
            meta = update_all_standings("2026", out_dir, fetcher=fake_fetcher)
            self.assertEqual(meta["season"], "2026")
            self.assertEqual(meta["driver_count"], 2)
            self.assertEqual(meta["constructor_count"], 1)
            self.assertEqual(meta["completed_races_count"], 1)

            driver_csv = out_dir / "live_driver_standings.csv"
            constructor_csv = out_dir / "live_constructor_standings.csv"
            completed_csv = out_dir / "race_results" / "completed_races.csv"
            round_csv = out_dir / "race_results" / "round_01_results.csv"
            meta_json = out_dir / "standings_metadata.json"

            self.assertTrue(driver_csv.exists())
            self.assertTrue(constructor_csv.exists())
            self.assertTrue(completed_csv.exists())
            self.assertTrue(round_csv.exists())
            self.assertTrue(meta_json.exists())

            with driver_csv.open(encoding="utf-8", newline="") as f:
                rows = list(csv.reader(f))
            self.assertEqual(len(rows), 3)
            self.assertEqual(rows[1][3], "Andrea Kimi Antonelli")

            saved_before = snapshot_files(out_dir)
            saved_meta = json.loads(meta_json.read_text(encoding="utf-8"))
            self.assertEqual(saved_meta["api_source"], "https://api.jolpi.ca/ergast/f1/")

            # Simulate a failure after driver standings, constructor standings, and the
            # calendar have been downloaded. No published file may change.
            def late_failing_fetcher(url: str) -> dict:
                if url.endswith("/driverStandings.json"):
                    return responses[url]
                if url.endswith("/constructorStandings.json"):
                    return responses[url]
                if url.endswith("/2026.json"):
                    return responses[url]
                self.assertEqual(snapshot_files(out_dir), saved_before)
                raise ApiFetchError("Simulated results API outage")

            with self.assertRaises(ApiFetchError):
                update_all_standings("2026", out_dir, fetcher=late_failing_fetcher)

            self.assertEqual(snapshot_files(out_dir), saved_before)

    def test_calendar_and_empty_race_results(self) -> None:
        calendar = parse_race_calendar(make_sample_calendar_payload())
        self.assertEqual(len(calendar), 1)
        self.assertEqual(calendar[0]["circuit_name"], "Albert Park Grand Prix Circuit")

        empty_results = {"MRData": {"total": "0", "RaceTable": {"Races": []}}}
        total, races = parse_race_results_page(empty_results)
        self.assertEqual(total, 0)
        self.assertEqual(races, [])

        with tempfile.TemporaryDirectory() as tmp_dir:
            def fake_preseason_fetcher(url: str) -> dict:
                if url.endswith("/2026.json"):
                    return make_sample_calendar_payload("2026")
                return empty_results

            summary = fetch_season_calendar_and_results(
                "2026", Path(tmp_dir), fetcher=fake_preseason_fetcher
            )
            self.assertEqual(summary["calendar_race_count"], 1)
            self.assertEqual(summary["completed_races_count"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
