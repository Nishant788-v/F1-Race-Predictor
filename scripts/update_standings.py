"""Fetch and validate live F1 driver and constructor standings from the Jolpica API."""

from __future__ import annotations

import argparse
import sys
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
    round_num = _sanitize_text(first_list.get("round"), "0")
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


def update_all_standings(
    season: str,
    output_dir: Path,
    fetcher: Callable[[str], dict[str, Any]] = fetch_json_url,
    include_race_results: bool = True,
) -> dict[str, Any]:
    """Fetch, validate, and save driver standings, constructor standings, race results, and metadata."""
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

    race_summary = {
        "calendar_url": f"{BASE_URL}{driver_season}.json",
        "results_url": f"{BASE_URL}{driver_season}/results.json",
        "calendar_race_count": 0,
        "completed_races_count": 0,
    }
    if include_race_results:
        race_summary = fetch_season_calendar_and_results(driver_season, output_dir, fetcher=fetcher)

    write_csv_atomically(
        output_dir / "live_driver_standings.csv",
        ["position", "number", "code", "driver_name", "team", "nationality", "points", "wins", "season", "round"],
        [
            [
                row["position"],
                row["number"],
                row["code"],
                row["driver_name"],
                row["team"],
                row["nationality"],
                row["points"],
                row["wins"],
                row["season"],
                row["round"],
            ]
            for row in driver_rows
        ],
    )

    write_csv_atomically(
        output_dir / "live_constructor_standings.csv",
        ["position", "constructor_id", "team", "nationality", "points", "wins", "season", "round"],
        [
            [
                row["position"],
                row["constructor_id"],
                row["team"],
                row["nationality"],
                row["points"],
                row["wins"],
                row["season"],
                row["round"],
            ]
            for row in constructor_rows
        ],
    )

    last_updated_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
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
        "last_updated_utc": last_updated_utc,
    }
    write_json_atomically(output_dir / "standings_metadata.json", metadata)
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
    except (ValueError, ApiFetchError) as exc:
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
