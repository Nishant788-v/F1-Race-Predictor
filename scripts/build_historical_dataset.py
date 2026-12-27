"""Build a validated, reproducible F1 historical race-results dataset from Jolpica.

The V0.4 live updater intentionally stores only one season.  This script keeps
historical seasons in a separate namespace so identical round numbers from
different years can never overwrite one another.
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from http.client import IncompleteRead
from pathlib import Path
from typing import Any, Callable, Iterable
from uuid import uuid4


from fetch_race_results import BASE_URL

LOG = logging.getLogger(__name__)
SUPPORTED_SEASONS = (2022, 2023, 2024, 2025, 2026)
SCHEMA = [
    "season", "round", "race_date", "race_name", "circuit_id", "driver_id",
    "driver_name", "constructor_id", "constructor_name", "car_number", "grid",
    "finish_position", "position_text", "laps", "status", "points", "finish_time",
]
CALENDAR_SCHEMA = ["season", "round", "race_date", "race_name", "circuit_id"]
DEFAULT_TIMEOUT_SECONDS = 20
DEFAULT_RETRIES = 3
PAGE_SIZE = 100
USER_AGENT = "PodiumPredict-Historical-Data/0.5"


class HistoricalDataError(Exception):
    """Raised when source data is unavailable, malformed, or incomplete."""


def validate_seasons(raw_seasons: Iterable[int | str]) -> list[int]:
    """Normalize requested years and restrict this V0.5 dataset's supported range."""
    normalized: list[int] = []
    for value in raw_seasons:
        text = str(value).strip()
        if not re.fullmatch(r"\d{4}", text) or int(text) not in SUPPORTED_SEASONS:
            allowed = ", ".join(str(year) for year in SUPPORTED_SEASONS)
            raise ValueError(f"Unsupported season {value!r}. Supported seasons: {allowed}.")
        year = int(text)
        if year not in normalized:
            normalized.append(year)
    if not normalized:
        raise ValueError("At least one supported season is required.")
    return sorted(normalized)


def _text(value: Any, field: str, *, required: bool = True) -> str:
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise HistoricalDataError(f"Expected text for '{field}', got {value!r}.")
    cleaned = str(value).replace("\r", " ").replace("\n", " ").strip()
    if required and not cleaned:
        raise HistoricalDataError(f"Missing required field '{field}'.")
    return cleaned


def _integer(value: Any, field: str, minimum: int = 0) -> int:
    text = str(value).strip()
    if not re.fullmatch(r"[0-9]+", text) or int(text) < minimum:
        raise HistoricalDataError(f"Expected integer >= {minimum} for '{field}', got {value!r}.")
    return int(text)


def _non_negative_number(value: Any, field: str) -> str:
    text = str(value).strip()
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", text):
        raise HistoricalDataError(f"Expected a non-negative finite number for '{field}', got {value!r}.")
    return text


def _retry_after_seconds(headers: Any) -> float | None:
    value = headers.get("Retry-After") if headers is not None else None
    if not value:
        return None
    if value.isdigit():
        return float(value)
    try:
        return max(0.0, (parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds())
    except (TypeError, ValueError, OverflowError):
        return None


def fetch_json_url(url: str, timeout: int = DEFAULT_TIMEOUT_SECONDS, retries: int = DEFAULT_RETRIES,
                   sleeper: Callable[[float], None] = time.sleep) -> dict[str, Any]:
    """Fetch a Jolpica payload with timeouts and retry/backoff for transient failures."""
    for attempt in range(retries + 1):
        retry_after: float | None = None
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                status = getattr(response, "status", 200)
                if status != 200:
                    raise HistoricalDataError(f"HTTP {status} fetching {url}.")
                raw = response.read()
            payload = json.loads(raw.decode("utf-8"))
            if not isinstance(payload, dict) or not isinstance(payload.get("MRData"), dict):
                raise HistoricalDataError(f"Malformed API payload from {url}: missing MRData.")
            return payload
        except urllib.error.HTTPError as exc:
            retry_after = _retry_after_seconds(exc.headers)
            message = f"HTTP {exc.code} fetching {url}: {exc.reason}"
            retryable = exc.code == 429 or 500 <= exc.code < 600
            exc.close()
        except (OSError, IncompleteRead) as exc:
            message = f"Network error fetching {url}: {exc}"
            retryable = True
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise HistoricalDataError(f"Invalid JSON from {url}: {exc}") from exc

        if not retryable or attempt == retries:
            raise HistoricalDataError(message)
        delay = max(retry_after or 0, min(2 ** attempt, 8))
        if delay > 300:
            raise HistoricalDataError(f"{message}. Retry later after {delay:.0f}s.")
        LOG.warning("%s. Retrying in %.1fs", message, delay)
        sleeper(delay)
    raise AssertionError("unreachable")


def _race_page(payload: dict[str, Any], season: int, offset: int) -> tuple[int, list]:
    data = payload.get("MRData") if isinstance(payload, dict) else None
    table = data.get("RaceTable") if isinstance(data, dict) else None
    if not isinstance(table, dict) or not isinstance(table.get("Races"), list):
        raise HistoricalDataError(f"Malformed RaceTable.Races for {season}.")
    if _integer(data.get("offset"), "MRData.offset") != offset:
        raise HistoricalDataError(f"Wrong offset for {season}, expected {offset}.")
    if _integer(table.get("season"), "RaceTable.season") != season:
        raise HistoricalDataError(f"Wrong RaceTable season, expected {season}.")
    return _integer(data.get("total"), "MRData.total"), table["Races"]


def parse_calendar(payload: dict[str, Any], expected_season: int) -> dict[int, dict[str, str]]:
    """Return a unique, validated season calendar keyed by round number."""
    total, races = _race_page(payload, expected_season, 0)
    if not races or len(races) != total:
        raise HistoricalDataError(f"Calendar for {expected_season} has {len(races)} of {total} races.")
    calendar: dict[int, dict[str, str]] = {}
    for race in races:
        if not isinstance(race, dict) or not isinstance(race.get("Circuit"), dict):
            raise HistoricalDataError("Calendar contains a malformed race or Circuit.")
        season = _integer(race.get("season"), "calendar.season", 1)
        round_number = _integer(race.get("round"), "calendar.round", 1)
        circuit = race["Circuit"]
        row = {
            "season": str(season), "round": str(round_number),
            "race_date": _text(race.get("date"), "calendar.date"),
            "race_name": _text(race.get("raceName"), "calendar.raceName"),
            "circuit_id": _text(circuit.get("circuitId"), "calendar.circuitId"),
        }
        if season != expected_season:
            raise HistoricalDataError(f"Calendar returned season {season}, expected {expected_season}.")
        try:
            race_date = date.fromisoformat(row["race_date"])
        except ValueError as exc:
            raise HistoricalDataError(f"Invalid date for {season} round {round_number}.") from exc
        if race_date.year != season or race_date.isoformat() != row["race_date"]:
            raise HistoricalDataError(f"Unexpected date for {season} round {round_number}.")
        if round_number in calendar:
            raise HistoricalDataError(f"Calendar contains duplicate round {round_number} for {expected_season}.")
        calendar[round_number] = row
    if sorted(calendar) != list(range(1, total + 1)):
        raise HistoricalDataError(f"Nonconsecutive calendar rounds in {expected_season}.")
    return calendar


def parse_results_page(payload: dict[str, Any], expected_season: int,
                       calendar: dict[int, dict[str, str]], offset: int) -> tuple[int, list[dict[str, str]]]:
    """Parse one result page and ensure its race metadata agrees with the calendar."""
    total, races = _race_page(payload, expected_season, offset)

    rows: list[dict[str, str]] = []
    for race in races:
        if not isinstance(race, dict) or not isinstance(race.get("Circuit"), dict) or not isinstance(race.get("Results"), list):
            raise HistoricalDataError("Results payload contains a malformed race.")
        season = _integer(race.get("season"), "results.season", 1)
        round_number = _integer(race.get("round"), "results.round", 1)
        if season != expected_season or round_number not in calendar:
            raise HistoricalDataError("Results contain a season or round absent from its calendar.")
        expected = calendar[round_number]
        if (_text(race.get("date"), "results.date") != expected["race_date"]
                or _text(race.get("raceName"), "results.raceName") != expected["race_name"]
                or _text(race["Circuit"].get("circuitId"), "results.circuitId") != expected["circuit_id"]):
            raise HistoricalDataError(f"Results metadata does not match calendar for {season} round {round_number}.")
        for result in race["Results"]:
            if not isinstance(result, dict) or not isinstance(result.get("Driver"), dict) or not isinstance(result.get("Constructor"), dict):
                raise HistoricalDataError(f"Malformed driver result in {season} round {round_number}.")
            driver, constructor = result["Driver"], result["Constructor"]
            if "Time" in result and not isinstance(result["Time"], dict):
                raise HistoricalDataError(f"Invalid Time in {season} round {round_number}.")
            rows.append({
                **expected,
                "driver_id": _text(driver.get("driverId"), "Driver.driverId"),
                "driver_name": f"{_text(driver.get('givenName'), 'Driver.givenName')} {_text(driver.get('familyName'), 'Driver.familyName')}",
                "constructor_id": _text(constructor.get("constructorId"), "Constructor.constructorId"),
                "constructor_name": _text(constructor.get("name"), "Constructor.name"),
                "car_number": str(_integer(result.get("number"), "result.number", 1)),
                "grid": str(_integer(result.get("grid"), "result.grid")),
                "finish_position": str(_integer(result.get("position"), "result.position", 1)),
                "position_text": _text(result.get("positionText"), "result.positionText"),
                "laps": str(_integer(result.get("laps"), "result.laps")),
                "status": _text(result.get("status"), "result.status"),
                "points": _non_negative_number(result.get("points"), "result.points"),
                "finish_time": _text(result.get("Time", {}).get("time"), "Time.time", required=False),
            })
    return total, rows


def fetch_season(season: int, fetcher: Callable[[str], dict[str, Any]]) -> tuple[list[dict[str, str]], dict[int, dict[str, str]]]:
    """Download every results page; fail if pagination proves incomplete."""
    calendar = parse_calendar(fetcher(f"{BASE_URL}{season}.json"), season)
    records: list[dict[str, str]] = []
    offset = 0
    total: int | None = None
    while total is None or offset < total:
        payload = fetcher(f"{BASE_URL}{season}/results.json?limit={PAGE_SIZE}&offset={offset}")
        page_total, page_rows = parse_results_page(payload, season, calendar, offset)
        if total is None:
            total = page_total
        elif total != page_total:
            raise HistoricalDataError(f"Pagination total changed while downloading {season}.")
        if not page_rows and offset < total:
            raise HistoricalDataError(f"Incomplete download for {season}: empty page at offset {offset} of {total}.")
        records.extend(page_rows)
        offset += len(page_rows)
        LOG.info("%s: downloaded %s/%s results", season, offset, total)
    if len(records) != total:
        raise HistoricalDataError(f"Incomplete download for {season}: received {len(records)} of {total} results.")
    validate_records(records, calendar, season)
    return records, calendar


def validate_records(records: list[dict[str, str]], calendar: dict[int, dict[str, str]], season: int) -> None:
    """Reject duplicate driver results and result rounds absent from a complete calendar."""
    seen: set[tuple[str, str, str]] = set()
    positions: dict[int, list[int]] = {}
    for row in records:
        if list(row) != SCHEMA:
            raise HistoricalDataError("A result row does not match the historical schema.")
        key = (row["season"], row["round"], row["driver_id"])
        if key in seen:
            raise HistoricalDataError(f"Duplicate result for season/round/driver: {key}.")
        seen.add(key)
        if int(row["season"]) != season or int(row["round"]) not in calendar:
            raise HistoricalDataError("Result does not belong to its requested season calendar.")
        positions.setdefault(int(row["round"]), []).append(int(row["finish_position"]))
    today = datetime.now(timezone.utc).date().isoformat()
    for number, race in calendar.items():
        finishes = positions.get(number, [])
        if not finishes and race["race_date"] < today:
            raise HistoricalDataError(f"Missing results for {season} round {number}.")
        if finishes and race["race_date"] > today:
            raise HistoricalDataError(f"Results for future race {season} round {number}.")
        if sorted(finishes) != list(range(1, len(finishes) + 1)):
            raise HistoricalDataError(f"Duplicate or missing positions for {season} round {number}.")


def _write_csv(path: Path, header: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=header, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    with path.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file, strict=True)
        if reader.fieldnames != header or list(reader) != rows:
            raise HistoricalDataError(f"Staged CSV failed verification: {path}.")


def _check_destination(root: Path, requested: list[int]) -> None:
    """Only replace a known builder output, never an arbitrary user directory."""
    if root.is_symlink() or root.resolve() != root.absolute():
        raise HistoricalDataError(f"Use a direct dataset directory, not a link: {root}.")
    backup = root.with_name(f".{root.name}.backup")
    if backup.exists() or backup.is_symlink():
        raise HistoricalDataError(f"Previous backup exists at {backup}. Inspect it before rebuilding.")
    if not root.exists() or (root.is_dir() and not any(root.iterdir())):
        return
    metadata = root / "metadata.json"
    if not metadata.is_file():
        raise HistoricalDataError(f"Refusing to replace unrelated directory {root}.")
    previous = json.loads(metadata.read_text(encoding="utf-8"))
    if (not isinstance(previous, dict) or previous.get("api_source") != BASE_URL
            or previous.get("schema_version") != 1 or not isinstance(previous.get("requested_seasons"), list)):
        raise HistoricalDataError(f"Unrecognized dataset at {root}.")
    years = validate_seasons(previous["requested_seasons"])
    if not set(years).issubset(requested):
        raise HistoricalDataError("Build all existing seasons or use a separate --output-dir for a subset.")
    expected = {metadata, root / "driver_race_results.csv", root / "seasons"}
    for year in years:
        folder = root / "seasons" / str(year)
        expected.update({folder, folder / "race_calendar.csv", folder / "driver_race_results.csv"})
    if set(root.rglob("*")) != expected or any(p.is_symlink() or p.resolve() != p for p in expected):
        raise HistoricalDataError(f"Unexpected or missing files in {root}. Use a separate --output-dir.")


def _publish_staged_directory(staged_root: Path, output_root: Path) -> None:
    """Publish only validated output; restore the old dataset if publication fails."""
    backup = output_root.with_name(f".{output_root.name}.backup")
    had_existing = output_root.exists()
    try:
        if had_existing:
            os.replace(output_root, backup)
        os.replace(staged_root, output_root)
    except BaseException:
        if had_existing and backup.exists() and not output_root.exists():
            os.replace(backup, output_root)
        raise
    if had_existing:
        try:
            shutil.rmtree(backup)
        except OSError as exc:
            LOG.warning("Published successfully but could not remove backup %s: %s", backup, exc)


def build_dataset(seasons: Iterable[int | str] = SUPPORTED_SEASONS, output_root: Path | None = None,
                  fetcher: Callable[[str], dict[str, Any]] = fetch_json_url) -> dict[str, Any]:
    """Build all requested seasons into a staged directory then publish as one dataset."""
    requested = validate_seasons(seasons)
    output_root = output_root or Path(__file__).resolve().parent.parent / "data" / "historical"
    output_root = Path(os.path.abspath(output_root))
    _check_destination(output_root, requested)
    output_root.parent.mkdir(parents=True, exist_ok=True)
    # Inherit the project's Windows permissions so other tools can read the output.
    staged_root = output_root.with_name(f".{output_root.name}.staging-{uuid4().hex}")
    staged_root.mkdir()
    try:
        all_records: list[dict[str, str]] = []
        season_stats: dict[str, dict[str, int]] = {}
        for season in requested:
            LOG.info("Fetching %s calendar and results", season)
            records, calendar = fetch_season(season, fetcher)
            records.sort(key=lambda row: (int(row["round"]), row["driver_id"]))
            _write_csv(staged_root / "seasons" / str(season) / "driver_race_results.csv", SCHEMA, records)
            _write_csv(staged_root / "seasons" / str(season) / "race_calendar.csv", CALENDAR_SCHEMA,
                       [calendar[number] for number in sorted(calendar)])
            all_records.extend(records)
            season_stats[str(season)] = {
                "calendar_races": len(calendar),
                "completed_races": len({r["round"] for r in records}),
                "driver_results": len(records),
                "unique_drivers": len({r["driver_id"] for r in records}),
                "unique_constructors": len({r["constructor_id"] for r in records}),
            }
        _write_csv(staged_root / "driver_race_results.csv", SCHEMA, all_records)
        metadata: dict[str, Any] = {
            "schema_version": 1, "api_source": BASE_URL, "requested_seasons": requested,
            "generated_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "encoding": "utf-8", "season_statistics": season_stats,
            "total_completed_races": sum(s["completed_races"] for s in season_stats.values()),
            "total_driver_results": len(all_records),
            "total_unique_drivers": len({row["driver_id"] for row in all_records}),
            "total_unique_constructors": len({row["constructor_id"] for row in all_records}),
        }
        manifest = staged_root / "metadata.json"
        manifest.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8", newline="\n")
        if json.loads(manifest.read_text(encoding="utf-8")) != metadata:
            raise HistoricalDataError("Staged metadata failed verification.")
        _check_destination(output_root, requested)
        existing = output_root / "driver_race_results.csv"
        if existing.exists():
            new_keys = {(r["season"], r["round"], r["driver_id"]) for r in all_records}
            with existing.open(encoding="utf-8", newline="") as file:
                reader = csv.DictReader(file, strict=True)
                if reader.fieldnames != SCHEMA or any(
                    (r["season"], r["round"], r["driver_id"]) not in new_keys for r in reader
                ):
                    raise HistoricalDataError("Existing results would be lost. Review in a separate --output-dir.")
        _publish_staged_directory(staged_root, output_root)
        return metadata
    finally:
        if staged_root.exists():
            shutil.rmtree(staged_root)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Build the PodiumPredict historical race-results dataset.")
    parser.add_argument("--seasons", nargs="+", default=[str(year) for year in SUPPORTED_SEASONS], help="Years: 2022 2023 2024 2025 2026")
    parser.add_argument("--output-dir", default=str(Path(__file__).resolve().parent.parent / "data" / "historical"))
    args = parser.parse_args(argv)
    try:
        metadata = build_dataset(args.seasons, Path(args.output_dir))
    except (HistoricalDataError, OSError, ValueError, csv.Error) as exc:
        print(f"Historical dataset build failed: {exc}", file=sys.stderr)
        return 1
    print(f"Built {metadata['total_driver_results']} driver results across {len(metadata['requested_seasons'])} seasons.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
