"""Fetch F1 race calendar and completed race results from the Jolpica API."""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import socket
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

BASE_URL = "https://api.jolpi.ca/ergast/f1/"
DEFAULT_TIMEOUT_SECONDS = 15
USER_AGENT = "F1-Race-Predictor/0.4"


class ApiFetchError(Exception):
    """Raised when an API request fails or returns invalid data."""


def validate_season(season: str) -> str:
    """Validate season argument as 'current' or a 4-digit year (1950-2100)."""
    cleaned = season.strip().lower()
    if cleaned == "current":
        return "current"
    if re.fullmatch(r"\d{4}", cleaned):
        year = int(cleaned)
        if 1950 <= year <= 2100:
            return cleaned
    raise ValueError("Season must be 'current' or a valid 4-digit year between 1950 and 2100.")


def fetch_json_url(
    url: str,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    """Fetch JSON from URL with explicit network, timeout, and JSON validation."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status_code = getattr(response, "status", 200)
            if status_code != 200:
                raise ApiFetchError(f"HTTP {status_code} received from {url}")
            raw_bytes = response.read()
    except urllib.error.HTTPError as exc:
        raise ApiFetchError(f"HTTP error {exc.code} fetching {url}: {exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise ApiFetchError(f"Network error fetching {url}: {exc.reason}") from exc
    except (TimeoutError, socket.timeout) as exc:
        raise ApiFetchError(f"Request timed out after {timeout}s for {url}") from exc
    except OSError as exc:
        raise ApiFetchError(f"I/O error fetching {url}: {exc}") from exc

    try:
        payload = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ApiFetchError(f"Invalid JSON received from {url}: {exc}") from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("MRData"), dict):
        raise ApiFetchError(f"Malformed API payload from {url}: missing MRData object.")

    return payload


def _sanitize_text(value: Any, default: str = "") -> str:
    if value is None:
        return default
    return str(value).replace("\r", " ").replace("\n", " ").strip()


def _parse_non_negative_int(value: Any, field_name: str) -> int:
    text = _sanitize_text(value)
    if not text or not text.isdigit():
        raise ApiFetchError(f"Invalid integer for '{field_name}': {value!r}")
    return int(text)


def _parse_positive_int(value: Any, field_name: str) -> int:
    parsed = _parse_non_negative_int(value, field_name)
    if parsed <= 0:
        raise ApiFetchError(f"Expected positive integer for '{field_name}': {value!r}")
    return parsed


def _parse_non_negative_float(value: Any, field_name: str) -> float:
    text = _sanitize_text(value)
    try:
        parsed = float(text)
    except ValueError as exc:
        raise ApiFetchError(f"Invalid numeric value for '{field_name}': {value!r}") from exc
    if not math.isfinite(parsed) or parsed < 0.0:
        raise ApiFetchError(f"Invalid non-negative numeric value for '{field_name}': {value!r}")
    return parsed


def format_points(points: float) -> str:
    """Format integer points cleanly without trailing .0, preserving decimals like 18.5."""
    if points.is_integer():
        return str(int(points))
    return f"{points:.2f}".rstrip("0").rstrip(".")


def write_csv_atomically(path: Path, header: list[str], rows: list[list[Any]]) -> None:
    """Write CSV via temp file and atomic replace so failed writes never corrupt existing data."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        newline="",
        dir=path.parent,
        delete=False,
    ) as temp_file:
        temp_path = Path(temp_file.name)
        writer = csv.writer(temp_file)
        writer.writerow(header)
        writer.writerows(rows)

    temp_path.replace(path)


def write_json_atomically(path: Path, data: dict[str, Any]) -> None:
    """Write JSON atomically via temp file and replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=path.parent,
        delete=False,
    ) as temp_file:
        temp_path = Path(temp_file.name)
        json.dump(data, temp_file, indent=2)
        temp_file.write("\n")

    temp_path.replace(path)


def parse_race_calendar(payload: dict[str, Any]) -> list[dict[str, str]]:
    """Parse and validate race calendar entries from MRData.RaceTable.Races."""
    mr_data = payload.get("MRData", {})
    race_table = mr_data.get("RaceTable")
    if not isinstance(race_table, dict) or not isinstance(race_table.get("Races"), list):
        raise ApiFetchError("Malformed race calendar payload: missing RaceTable.Races.")

    races: list[dict[str, str]] = []
    for race in race_table["Races"]:
        if not isinstance(race, dict):
            raise ApiFetchError("Malformed race entry in calendar payload.")
        circuit = race.get("Circuit")
        if not isinstance(circuit, dict):
            raise ApiFetchError("Missing Circuit object in calendar entry.")
        location = circuit.get("Location")
        if not isinstance(location, dict):
            raise ApiFetchError("Missing Circuit.Location object in calendar entry.")

        season = _sanitize_text(race.get("season"))
        round_num = _parse_positive_int(race.get("round"), "round")
        race_name = _sanitize_text(race.get("raceName"))
        circuit_id = _sanitize_text(circuit.get("circuitId"))
        circuit_name = _sanitize_text(circuit.get("circuitName"))
        locality = _sanitize_text(location.get("locality"))
        country = _sanitize_text(location.get("country"))
        race_date = _sanitize_text(race.get("date"))
        race_time = _sanitize_text(race.get("time"))

        if not season or not race_name or not circuit_name or not country:
            raise ApiFetchError(f"Incomplete race calendar entry for round {round_num}.")

        races.append(
            {
                "season": season,
                "round": str(round_num),
                "race_name": race_name,
                "circuit_id": circuit_id,
                "circuit_name": circuit_name,
                "locality": locality,
                "country": country,
                "date": race_date,
                "time": race_time,
            }
        )

    return races


def parse_race_results_page(payload: dict[str, Any]) -> tuple[int, list[dict[str, Any]]]:
    """Parse one paginated MRData.RaceTable.Races results response."""
    mr_data = payload.get("MRData", {})
    total = _parse_non_negative_int(mr_data.get("total", 0), "MRData.total")
    race_table = mr_data.get("RaceTable")
    if not isinstance(race_table, dict) or not isinstance(race_table.get("Races"), list):
        raise ApiFetchError("Malformed race results payload: missing RaceTable.Races.")

    parsed_races: list[dict[str, Any]] = []
    for race in race_table["Races"]:
        if not isinstance(race, dict):
            raise ApiFetchError("Malformed race object in results payload.")
        circuit = race.get("Circuit") if isinstance(race.get("Circuit"), dict) else {}
        results = race.get("Results")
        if not isinstance(results, list):
            raise ApiFetchError("Missing Results array in race results payload.")

        season = _sanitize_text(race.get("season"))
        round_num = _parse_positive_int(race.get("round"), "round")
        race_name = _sanitize_text(race.get("raceName"))
        circuit_name = _sanitize_text(circuit.get("circuitName"))
        race_date = _sanitize_text(race.get("date"))

        if not season or not race_name:
            raise ApiFetchError(f"Missing race metadata for round {round_num}.")

        parsed_rows: list[dict[str, str]] = []
        for entry in results:
            if not isinstance(entry, dict):
                raise ApiFetchError("Malformed result row in race results payload.")
            driver = entry.get("Driver")
            constructor = entry.get("Constructor")
            if not isinstance(driver, dict) or not isinstance(constructor, dict):
                raise ApiFetchError(f"Missing Driver or Constructor in round {round_num} result.")

            given = _sanitize_text(driver.get("givenName"))
            family = _sanitize_text(driver.get("familyName"))
            driver_name = f"{given} {family}".strip()
            team_name = _sanitize_text(constructor.get("name"))
            if not driver_name or not team_name:
                raise ApiFetchError(f"Missing driver/team name in round {round_num} result.")

            position = _parse_positive_int(entry.get("position"), "position")
            car_number = _parse_non_negative_int(
                entry.get("number", driver.get("permanentNumber", 0)),
                "number",
            )
            grid = _parse_non_negative_int(entry.get("grid", 0), "grid")
            laps = _parse_non_negative_int(entry.get("laps", 0), "laps")
            points = _parse_non_negative_float(entry.get("points", 0), "points")
            status = _sanitize_text(entry.get("status"), "Unknown")
            time_obj = entry.get("Time")
            finish_time = (
                _sanitize_text(time_obj.get("time"))
                if isinstance(time_obj, dict)
                else ""
            )

            parsed_rows.append(
                {
                    "position": str(position),
                    "number": str(car_number),
                    "driver_name": driver_name,
                    "team": team_name,
                    "grid": str(grid),
                    "laps": str(laps),
                    "status": status,
                    "points": format_points(points),
                    "time": finish_time,
                }
            )

        parsed_races.append(
            {
                "season": season,
                "round": round_num,
                "race_name": race_name,
                "circuit_name": circuit_name,
                "date": race_date,
                "results": parsed_rows,
            }
        )

    return total, parsed_races


def fetch_season_calendar_and_results(
    season: str,
    output_dir: Path,
    fetcher: Callable[[str], dict[str, Any]] = fetch_json_url,
) -> dict[str, Any]:
    """Fetch and save race calendar and completed race results for a season."""
    validated_season = validate_season(season)
    calendar_url = f"{BASE_URL}{validated_season}.json"
    calendar_payload = fetcher(calendar_url)
    calendar_races = parse_race_calendar(calendar_payload)
    if not calendar_races:
        raise ApiFetchError(f"Empty race calendar returned for season '{validated_season}'.")

    resolved_season = calendar_races[0]["season"]

    # Paginate through all completed race results for the season.
    limit = 100
    offset = 0
    merged_races: dict[tuple[str, int], dict[str, Any]] = {}
    fetched_rows = 0
    total_rows = None

    while total_rows is None or offset < total_rows:
        results_url = f"{BASE_URL}{resolved_season}/results.json?limit={limit}&offset={offset}"
        page_payload = fetcher(results_url)
        page_total, page_races = parse_race_results_page(page_payload)
        total_rows = page_total
        if not page_races:
            break

        page_count = 0
        for race in page_races:
            if race["season"] != resolved_season:
                raise ApiFetchError(
                    "Race results season does not match the validated calendar season."
                )
            key = (race["season"], race["round"])
            if key not in merged_races:
                merged_races[key] = race
            else:
                merged_races[key]["results"].extend(race["results"])
            page_count += len(race["results"])

        if page_count == 0:
            break
        fetched_rows += page_count
        offset += limit

    race_results_dir = output_dir / "race_results"
    calendar_rows = [
        [
            race["season"],
            race["round"],
            race["race_name"],
            race["circuit_id"],
            race["circuit_name"],
            race["locality"],
            race["country"],
            race["date"],
            race["time"],
        ]
        for race in calendar_races
    ]
    write_csv_atomically(
        race_results_dir / "race_calendar.csv",
        [
            "season",
            "round",
            "race_name",
            "circuit_id",
            "circuit_name",
            "locality",
            "country",
            "date",
            "time",
        ],
        calendar_rows,
    )

    completed_summary_rows: list[list[Any]] = []
    for (_, round_num), race in sorted(merged_races.items(), key=lambda item: item[0][1]):
        sorted_results = sorted(race["results"], key=lambda row: int(row["position"]))
        winner_row = sorted_results[0] if sorted_results else {}
        completed_summary_rows.append(
            [
                race["season"],
                round_num,
                race["race_name"],
                race["circuit_name"],
                race["date"],
                winner_row.get("driver_name", ""),
                winner_row.get("team", ""),
                winner_row.get("laps", "0"),
                len(sorted_results),
            ]
        )

        round_filename = f"round_{round_num:02d}_results.csv"
        write_csv_atomically(
            race_results_dir / round_filename,
            ["position", "number", "driver_name", "team", "grid", "laps", "status", "points", "time"],
            [
                [
                    row["position"],
                    row["number"],
                    row["driver_name"],
                    row["team"],
                    row["grid"],
                    row["laps"],
                    row["status"],
                    row["points"],
                    row["time"],
                ]
                for row in sorted_results
            ],
        )

    write_csv_atomically(
        race_results_dir / "completed_races.csv",
        [
            "season",
            "round",
            "race_name",
            "circuit_name",
            "date",
            "winner",
            "winning_team",
            "laps",
            "total_finishers",
        ],
        completed_summary_rows,
    )

    return {
        "season": resolved_season,
        "calendar_url": calendar_url,
        "results_url": f"{BASE_URL}{resolved_season}/results.json",
        "calendar_race_count": len(calendar_races),
        "completed_races_count": len(completed_summary_rows),
        "total_result_rows": fetched_rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fetch F1 race calendar and completed race results from Jolpica API."
    )
    parser.add_argument(
        "--season",
        default="current",
        help="Target F1 season ('current' or 4-digit year, e.g. 2026).",
    )
    parser.add_argument(
        "--output-dir",
        default=str(Path(__file__).resolve().parent.parent / "data"),
        help="Directory where race_results CSV files will be stored.",
    )
    args = parser.parse_args(argv)

    try:
        summary = fetch_season_calendar_and_results(args.season, Path(args.output_dir))
    except (OSError, ValueError, ApiFetchError) as exc:
        print(f"Error fetching race calendar/results: {exc}", file=sys.stderr)
        return 1

    print(
        f"Fetched {summary['calendar_race_count']} scheduled races and "
        f"{summary['completed_races_count']} completed races for season {summary['season']}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
