"""Shared historical identities and chronological feature input checks."""

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "data/historical/driver_race_results.csv"
OUTPUT = ROOT / "data/features"
CONTEXT = ["season", "round", "race_date", "race_name", "circuit_id",
           "driver_id", "driver_name", "constructor_id"]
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
