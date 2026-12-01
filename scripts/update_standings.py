"""Fetch and validate live F1 driver and constructor standings from the Jolpica API."""

from __future__ import annotations

import argparse
import csv
import json
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from fetch_race_results import (
    BASE_URL,
    ApiFetchError,
    _parse_non_negative_float,
    _parse_non_negative_int,
    _parse_positive_int,
    _sanitize_text,
    fetch_json_url,
    fetch_season_calendar_and_results,
    format_points,
    validate_season,
    write_csv_atomically,
    write_json_atomically,
)


def _extract_standings_list(payload: dict[str, Any], list_key: str) -> tuple[str, str, list[dict[str, Any]]]:
    mr_data = payload.get("MRData", {})
    standings_table = mr_data.get("StandingsTable")
    if not isinstance(standings_table, dict) or not isinstance(standings_table.get("StandingsLists"), list):
        raise ApiFetchError("Malformed standings payload: missing StandingsTable.StandingsLists.")

    standings_lists = standings_table["StandingsLists"]
    if not standings_lists:
        raise ApiFetchError("Standings data is empty (no StandingsLists returned).")

    first_list = standings_lists[0]
    if not isinstance(first_list, dict):
        raise ApiFetchError("Malformed StandingsLists entry.")

    season = _sanitize_text(first_list.get("season"))
    round_num = str(_parse_non_negative_int(first_list.get("round", 0), "round"))
    entries = first_list.get(list_key)
    if not season or not isinstance(entries, list):
        raise ApiFetchError(f"Malformed standings payload: missing season or '{list_key}'.")
    if not entries:
        raise ApiFetchError(f"Standings payload contains 0 entries in '{list_key}'.")

    return season, round_num, entries


def parse_driver_standings(payload: dict[str, Any]) -> tuple[str, str, list[dict[str, str]]]:
    """Parse and validate driver standings from Jolpica driverStandings.json."""
    season, round_num, entries = _extract_standings_list(payload, "DriverStandings")
    parsed: list[dict[str, str]] = []

    for entry in entries:
        if not isinstance(entry, dict):
            raise ApiFetchError("Malformed driver standing row.")
        driver = entry.get("Driver")
        if not isinstance(driver, dict):
            raise ApiFetchError("Missing Driver object in driver standing row.")

        given_name = _sanitize_text(driver.get("givenName"))
        family_name = _sanitize_text(driver.get("familyName"))
        driver_name = f"{given_name} {family_name}".strip()
        nationality = _sanitize_text(driver.get("nationality"))
        code = _sanitize_text(driver.get("code"), "-")

        if not driver_name or not nationality:
            raise ApiFetchError("Driver standing row has empty driver name or nationality.")

        position = _parse_positive_int(entry.get("position", entry.get("positionText")), "position")
        points = _parse_non_negative_float(entry.get("points"), "points")
        wins = _parse_non_negative_int(entry.get("wins", 0), "wins")

        raw_number = driver.get("permanentNumber")
        car_number = _parse_non_negative_int(raw_number, "permanentNumber") if raw_number not in (None, "") else 0

        constructors = entry.get("Constructors")
        team_name = "Unknown"
        if isinstance(constructors, list) and constructors:
            last_constructor = constructors[-1]
            if isinstance(last_constructor, dict):
                candidate = _sanitize_text(last_constructor.get("name"))
                if candidate:
                    team_name = candidate

        parsed.append(
            {
                "position": str(position),
                "number": str(car_number),
                "code": code,
                "driver_name": driver_name,
                "team": team_name,
                "nationality": nationality,
                "points": format_points(points),
                "wins": str(wins),
                "season": season,
                "round": round_num,
            }
        )

    return season, round_num, parsed


def parse_constructor_standings(payload: dict[str, Any]) -> tuple[str, str, list[dict[str, str]]]:
    """Parse and validate constructor standings from Jolpica constructorStandings.json."""
    season, round_num, entries = _extract_standings_list(payload, "ConstructorStandings")
    parsed: list[dict[str, str]] = []

    for entry in entries:
        if not isinstance(entry, dict):
            raise ApiFetchError("Malformed constructor standing row.")
        constructor = entry.get("Constructor")
        if not isinstance(constructor, dict):
            raise ApiFetchError("Missing Constructor object in constructor standing row.")

        constructor_id = _sanitize_text(constructor.get("constructorId"))
        team_name = _sanitize_text(constructor.get("name"))
        nationality = _sanitize_text(constructor.get("nationality"))
        if not constructor_id or not team_name or not nationality:
            raise ApiFetchError("Constructor standing row has empty id, name, or nationality.")

        position = _parse_positive_int(entry.get("position", entry.get("positionText")), "position")
        points = _parse_non_negative_float(entry.get("points"), "points")
        wins = _parse_non_negative_int(entry.get("wins", 0), "wins")

        parsed.append(
            {
                "position": str(position),
                "constructor_id": constructor_id,
                "team": team_name,
                "nationality": nationality,
                "points": format_points(points),
                "wins": str(wins),
                "season": season,
                "round": round_num,
            }
        )

    return season, round_num, parsed


def _validate_staged_csv(path: Path, header: list[str], require_rows: bool = False) -> None:
    """Confirm that a staged CSV has the expected schema before publication."""
    try:
        with path.open(encoding="utf-8", newline="") as csv_file:
            rows = list(csv.reader(csv_file))
    except OSError as exc:
        raise ApiFetchError(f"Could not read staged file '{path}': {exc}") from exc

    if not rows or rows[0] != header:
        raise ApiFetchError(f"Staged file '{path}' has an unexpected CSV header.")
    if require_rows and len(rows) < 2:
        raise ApiFetchError(f"Staged file '{path}' contains no data rows.")
    if any(len(row) != len(header) for row in rows[1:]):
        raise ApiFetchError(f"Staged file '{path}' contains a malformed CSV row.")


def _validate_staged_update(
    staged_output_dir: Path,
    metadata: dict[str, Any],
    include_race_results: bool,
) -> None:
    """Read staged artifacts back before replacing any existing live data."""
    _validate_staged_csv(
        staged_output_dir / "live_driver_standings.csv",
        ["position", "number", "code", "driver_name", "team", "nationality", "points", "wins", "season", "round"],
        require_rows=True,
    )
    _validate_staged_csv(
        staged_output_dir / "live_constructor_standings.csv",
        ["position", "constructor_id", "team", "nationality", "points", "wins", "season", "round"],
        require_rows=True,
    )

    metadata_path = staged_output_dir / "standings_metadata.json"
    try:
        with metadata_path.open(encoding="utf-8") as metadata_file:
            staged_metadata = json.load(metadata_file)
    except (OSError, json.JSONDecodeError) as exc:
        raise ApiFetchError(f"Could not read staged metadata '{metadata_path}': {exc}") from exc
    if staged_metadata != metadata:
        raise ApiFetchError("Staged metadata does not match the validated update payload.")

    if not include_race_results:
        return

    race_results_dir = staged_output_dir / "race_results"
    _validate_staged_csv(
        race_results_dir / "race_calendar.csv",
        ["season", "round", "race_name", "circuit_id", "circuit_name", "locality", "country", "date", "time"],
        require_rows=True,
    )
    _validate_staged_csv(
        race_results_dir / "completed_races.csv",
        ["season", "round", "race_name", "circuit_name", "date", "winner", "winning_team", "laps", "total_finishers"],
    )
    for round_file in race_results_dir.glob("round_*_results.csv"):
        _validate_staged_csv(
            round_file,
            ["position", "number", "driver_name", "team", "grid", "laps", "status", "points", "time"],
            require_rows=True,
        )


def _publish_staged_update(staged_output_dir: Path, output_dir: Path) -> None:
    """Replace generated files only after the complete staged update validates."""
    for staged_path in sorted(path for path in staged_output_dir.rglob("*") if path.is_file()):
        destination = output_dir / staged_path.relative_to(staged_output_dir)
        destination.parent.mkdir(parents=True, exist_ok=True)
        staged_path.replace(destination)


def update_all_standings(
    season: str,
    output_dir: Path,
    fetcher: Callable[[str], dict[str, Any]] = fetch_json_url,
    include_race_results: bool = True,
) -> dict[str, Any]:
    """Fetch, stage, validate, and publish one complete live-data update."""
    validated_season = validate_season(season)
    driver_url = f"{BASE_URL}{validated_season}/driverStandings.json"
    constructor_url = f"{BASE_URL}{validated_season}/constructorStandings.json"

    # Fetch and validate all API payloads before writing any output files.
    driver_payload = fetcher(driver_url)
    driver_season, driver_round, driver_rows = parse_driver_standings(driver_payload)

    constructor_payload = fetcher(constructor_url)
    constructor_season, constructor_round, constructor_rows = parse_constructor_standings(constructor_payload)

    if driver_season != constructor_season:
        raise ApiFetchError(
            f"Season mismatch between driver ({driver_season}) and constructor ({constructor_season}) standings."
        )
    if driver_round != constructor_round:
        raise ApiFetchError(
            f"Round mismatch between driver ({driver_round}) and constructor ({constructor_round}) standings."
        )

    output_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".f1-update-", dir=output_dir.parent) as staging_root:
        staged_output_dir = Path(staging_root) / "data"
        race_summary = {
            "calendar_url": f"{BASE_URL}{driver_season}.json",
            "results_url": f"{BASE_URL}{driver_season}/results.json",
            "calendar_race_count": 0,
            "completed_races_count": 0,
        }
        if include_race_results:
            race_summary = fetch_season_calendar_and_results(
                driver_season, staged_output_dir, fetcher=fetcher
            )

        write_csv_atomically(
            staged_output_dir / "live_driver_standings.csv",
            ["position", "number", "code", "driver_name", "team", "nationality", "points", "wins", "season", "round"],
            [
                [
                    row["position"], row["number"], row["code"], row["driver_name"], row["team"],
                    row["nationality"], row["points"], row["wins"], row["season"], row["round"],
                ]
                for row in driver_rows
            ],
        )
        write_csv_atomically(
            staged_output_dir / "live_constructor_standings.csv",
            ["position", "constructor_id", "team", "nationality", "points", "wins", "season", "round"],
            [
                [
                    row["position"], row["constructor_id"], row["team"], row["nationality"],
                    row["points"], row["wins"], row["season"], row["round"],
                ]
                for row in constructor_rows
            ],
        )

        metadata: dict[str, Any] = {
            "api_source": BASE_URL,
            "driver_standings_endpoint": driver_url,
            "constructor_standings_endpoint": constructor_url,
            "calendar_endpoint": race_summary["calendar_url"],
            "results_endpoint": race_summary["results_url"],
            "requested_season": validated_season,
            "season": driver_season,
            "round": driver_round or constructor_round,
            "driver_count": len(driver_rows),
            "constructor_count": len(constructor_rows),
            "calendar_race_count": race_summary["calendar_race_count"],
            "completed_races_count": race_summary["completed_races_count"],
            "last_updated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        write_json_atomically(staged_output_dir / "standings_metadata.json", metadata)
        _validate_staged_update(staged_output_dir, metadata, include_race_results)
        _publish_staged_update(staged_output_dir, output_dir)

    return metadata


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Update live F1 standings and race results from the Jolpica F1 API."
    )
    parser.add_argument(
        "--season",
        default="current",
        help="Target F1 season ('current' or 4-digit year, e.g. 2026, 2025).",
    )
    parser.add_argument(
        "--output-dir",
        default=str(Path(__file__).resolve().parent.parent / "data"),
        help="Directory where live CSV and metadata files will be written.",
    )
    parser.add_argument(
        "--skip-results",
        action="store_true",
        help="Only fetch driver and constructor standings without race calendar/results.",
    )
    args = parser.parse_args(argv)

    try:
        metadata = update_all_standings(
            args.season,
            Path(args.output_dir),
            include_race_results=not args.skip_results,
        )
    except (OSError, ValueError, ApiFetchError) as exc:
        print(f"Error updating F1 standings: {exc}", file=sys.stderr)
        return 1

    print(
        f"Updated season {metadata['season']} (round {metadata['round']}): "
        f"{metadata['driver_count']} drivers, {metadata['constructor_count']} constructors, "
        f"{metadata['completed_races_count']} completed races at {metadata['last_updated_utc']}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
