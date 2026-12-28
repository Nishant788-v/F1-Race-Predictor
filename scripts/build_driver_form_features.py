"""Build pre-race driver form from V0.5, or inspect the saved CSV offline."""

import argparse
import hashlib
import io
import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/historical/driver_race_results.csv"
OUTPUT = ROOT / "data/features"
CSV = "driver_form_features.csv"
META = "driver_form_metadata.json"
WINDOW = 5
CONTEXT = ["season", "round", "race_date", "race_name", "circuit_id",
           "driver_id", "driver_name", "constructor_id"]
METRICS = ["avg_points_last_5", "avg_finish_last_5", "wins_last_5", "podiums_last_5"]
COUNT = "prior_races_count"
KEY = ["season", "round", "driver_id"]


def validate_and_sort(frame: pd.DataFrame) -> pd.DataFrame:
    """Validate the columns used here and normalize shuffled input."""
    required = CONTEXT + ["points", "finish_position"]
    missing = sorted(set(required) - set(frame.columns))
    if missing:
        raise ValueError(f"Missing columns: {', '.join(missing)}")
    data = frame[required].copy()
    if data.empty or data.isna().any().any():
        raise ValueError("Empty dataset or missing required values")
    for field in required:
        text = data[field].astype("str")
        if text.str.strip().eq("").any():
            raise ValueError(f"Blank value in {field}")
    if not data["driver_id"].astype("str").str.fullmatch(r"[a-z][a-z0-9_]*").all():
        raise ValueError("Invalid driver_id")
    for field in ["season", "round", "finish_position", "points"]:
        values = pd.to_numeric(data[field], errors="coerce")
        if not np.isfinite(values).all() or values.isna().any() or (values < 0).any():
            raise ValueError(f"Invalid {field}")
        if field != "points":
            if (values < 1).any() or (values >= 2**63).any() or (values % 1 != 0).any():
                raise ValueError(f"Expected positive integers in {field}")
            values = values.astype("int64")
        data[field] = values
    if data.duplicated(KEY).any():
        raise ValueError("Duplicate season, round and driver_id")
    dates = pd.to_datetime(data["race_date"], format="%Y-%m-%d", errors="raise")
    if not dates.dt.year.eq(data["season"]).all():
        raise ValueError("Race date does not match season")
    data["race_date"] = dates.dt.strftime("%Y-%m-%d")
    races = data[CONTEXT[:5]].drop_duplicates().sort_values(["season", "round"])
    if races.duplicated(["season", "round"]).any():
        raise ValueError("Conflicting race details for one round")
    if races["race_date"].duplicated().any() or not races["race_date"].is_monotonic_increasing:
        raise ValueError("Race dates must increase with round number")
    return data.sort_values(["race_date", "driver_id"], ignore_index=True)


def compute_features(frame: pd.DataFrame) -> pd.DataFrame:
    data = validate_and_sort(frame)
    drivers = data["driver_id"]
    outcomes = data[["points", "finish_position"]].copy()
    outcomes["win"] = data["finish_position"].eq(1).astype(int)
    outcomes["podium"] = data["finish_position"].le(3).astype(int)

    # Shift within each driver. Group again so the window cannot cross drivers.
    prior = outcomes.groupby(drivers, sort=False).shift(1)
    stats = prior.groupby(drivers, sort=False).rolling(WINDOW, min_periods=1).agg(
        {"points": "mean", "finish_position": "mean", "win": "sum", "podium": "sum"}
    )
    # Grouped rolling adds driver_id to the index. Restore chronological row alignment.
    stats = stats.droplevel(0).reindex(data.index)
    stats.columns = METRICS
    for field in METRICS[2:]:
        stats[field] = stats[field].astype("Int64")
    stats[COUNT] = data.groupby("driver_id").cumcount().clip(upper=WINDOW)
    if not stats[METRICS].isna().eq(stats[COUNT].eq(0), axis=0).all().all():
        raise ValueError("Rolling values disagree with available history")
    return data[CONTEXT].join(stats)


def publish(folder: Path, csv_bytes: bytes, metadata: dict) -> None:
    """Stage both files on the destination volume. Replace the manifest last."""
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / CSV
    # Inherit project permissions on Windows, including after the rename.
    stage = folder / f".form-{uuid4().hex}"
    stage.mkdir()
    try:
        (stage / CSV).write_bytes(csv_bytes)
        (stage / META).write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8", newline="\n")
        if (stage / CSV).read_bytes() != csv_bytes or json.loads(
            (stage / META).read_text(encoding="utf-8")
        ) != metadata:
            raise ValueError("Staged output verification failed")
        backup = stage / "previous.csv"
        if target.exists():
            shutil.copyfile(target, backup)
        try:
            os.replace(stage / CSV, target)
        except OSError:
            backup.unlink(missing_ok=True)
            raise
        try:
            os.replace(stage / META, folder / META)
        except OSError:
            if backup.exists():
                os.replace(backup, target)
            else:
                target.unlink()
            raise
        backup.unlink(missing_ok=True)
    finally:
        # Retain the previous CSV for recovery if rollback itself failed.
        if not (stage / "previous.csv").exists():
            shutil.rmtree(stage)


def build(source: Path = SOURCE, folder: Path = OUTPUT) -> dict:
    raw = source.read_bytes()
    frame = pd.read_csv(io.BytesIO(raw), dtype=str, keep_default_na=False, encoding="utf-8")
    features = compute_features(frame)
    counts = features[COUNT]
    csv_bytes = features.to_csv(index=False, lineterminator="\n").encode("utf-8")
    metadata = {
        "source": source.relative_to(ROOT).as_posix() if source.is_relative_to(ROOT) else source.name,
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "csv_sha256": hashlib.sha256(csv_bytes).hexdigest(),
        "feature_schema_version": "0.6.1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "window_size": WINDOW,
        "total_records": len(features),
        "unique_drivers": features["driver_id"].nunique(),
        "history": {
            "none": int(counts.eq(0).sum()),
            "partial": int(counts.between(1, WINDOW - 1).sum()),
            "full": int(counts.eq(WINDOW).sum()),
        },
        "validation": {
            "unique_driver_race_keys": not features.duplicated(KEY).any(),
            "one_row_per_input": len(features) == len(frame),
            "chronological": features["race_date"].is_monotonic_increasing,
            "rows_with_missing_metrics": int(features[METRICS].isna().any(axis=1).sum()),
        },
    }
    publish(folder, csv_bytes, metadata)
    return metadata


def preview(folder: Path, driver: str | None, season: int | None) -> None:
    raw = (folder / CSV).read_bytes()
    metadata = json.loads((folder / META).read_text(encoding="utf-8"))
    if hashlib.sha256(raw).hexdigest() != metadata["csv_sha256"]:
        raise ValueError("CSV checksum mismatch. Check the saved files before rebuilding.")
    rows = pd.read_csv(io.BytesIO(raw), dtype={k: "Int64" for k in METRICS[2:]})
    if driver:
        rows = rows[rows.driver_id == driver.lower()]
    if season is not None:
        rows = rows[rows.season == season]
    if rows.empty:
        raise ValueError("No matching records. Use a driver_id such as max_verstappen.")
    if not driver:
        print("First 20 matching rows")
        rows = rows.head(20)
    table = rows[["season", "round", "race_name", "driver_id", *METRICS, COUNT]].copy()
    for field in METRICS[2:]:
        table[field] = table[field].astype("string").fillna("-")
    table.columns = ["Year", "Rd", "Race", "Driver", "Avg pts", "Avg finish", "Wins", "Pods", "Prior"]
    print(table.to_string(index=False, na_rep="-", float_format=lambda x: f"{x:.2f}"))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true", help="Read the first 20 saved rows")
    parser.add_argument("--driver", help="Preview a driver_id, e.g. norris")
    parser.add_argument("--season", type=int, help="Filter saved rows by year")
    args = parser.parse_args(argv)
    try:
        if args.preview or args.driver is not None or args.season is not None:
            preview(OUTPUT, args.driver, args.season)
        else:
            meta = build()
            print(f"Saved {meta['total_records']} rows for {meta['unique_drivers']} drivers in {OUTPUT}")
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
