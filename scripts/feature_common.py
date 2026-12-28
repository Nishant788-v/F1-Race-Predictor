"""Validation, race aggregation and offline file handling for feature builders."""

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

from build_driver_form_features import CONTEXT, KEY, OUTPUT, ROOT, SOURCE, validate_and_sort

TEAM_KEY = ["season", "round", "constructor_id"]
DNS = {"Did not start", "Withdrew"}
RETIREMENTS = {
    "Accident", "Collision", "Collision damage", "Cooling system", "Differential",
    "Engine", "Front wing", "Fuel leak", "Fuel pressure", "Fuel pump", "Gearbox",
    "Hydraulics", "Mechanical", "Oil leak", "Power Unit", "Power loss", "Retired",
    "Spun off", "Suspension", "Turbo", "Undertray", "Vibrations", "Water leak",
    "Water pressure", "Water pump",
}


def prepare(frame, extra=()):
    """Keep the V0.6.1 chronology checks and align additional fields by identity."""
    data = validate_and_sort(frame)
    for field in ("constructor_id", "circuit_id"):
        if not data[field].astype(str).str.fullmatch(r"[a-z][a-z0-9_]*").all():
            raise ValueError(f"Invalid {field}")
    fields = ["status", *extra]
    if not set(fields).issubset(frame.columns) or frame[fields].isna().any().any():
        raise ValueError(f"Missing required data in {fields}")
    details = frame[KEY + fields].copy()
    for field in ("season", "round"):
        details[field] = pd.to_numeric(details[field]).astype("int64")
    data = data.merge(details, on=KEY, validate="one_to_one")
    status = data.status.astype(str)
    data["finished"] = status.isin(["Finished", "Lapped"]) | status.str.fullmatch(r"\+[1-9]\d* Laps?")
    data["started"] = ~status.isin(DNS)
    data["dnf"] = status.isin(RETIREMENTS)
    unknown = ~data.finished & data.started & ~data.dnf & status.ne("Disqualified")
    if unknown.any():
        raise ValueError(f"Review unknown statuses: {status[unknown].unique().tolist()}")
    data["win"] = data.finish_position.eq(1).astype(int)
    data["podium"] = data.finish_position.le(3).astype(int)
    return data


def team_races(data):
    # Each row now has equal weight, even when only one driver was recorded.
    return data.groupby(TEAM_KEY, sort=False, as_index=False).agg(
        circuit_id=("circuit_id", "first"), points=("points", "sum"),
        finish_position=("finish_position", "mean"), win=("win", "max"),
        podium=("podium", "sum"), starts=("started", "sum"), dnfs=("dnf", "sum"),
    )


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def prior_window(values, groups, width, operation, minimum=1):
    """Shift first. Ineligible (missing) observations still occupy window slots."""
    prior = values.groupby(groups, sort=False).shift()
    window = prior.groupby(groups, sort=False).rolling(width, min_periods=minimum)
    result = window.agg(operation) if isinstance(operation, str) else window.apply(operation, raw=True)
    return result.droplevel(0).reindex(values.index)


def ratio(numerator, denominator):
    return numerator / denominator.where(denominator > 0)


def eligible_grid(data):
    """Keep only recorded starts within the observed field, including later DNFs."""
    grid = data.grid.astype(str)
    if not grid.str.fullmatch(r"[0-9]+").all():
        raise ValueError("Expected non-negative integer grid positions")
    grid = pd.to_numeric(grid)
    size = data.groupby(["season", "round"]).driver_id.transform("size")
    return grid.where(data.started & grid.between(1, size))


def population_std(values):
    return np.nanstd(values, ddof=0)


def eligible_finish(data):
    classification = data.position_text.astype(str)
    if not classification.str.fullmatch(r"[1-9]\d*|R|D|W|N").all():
        raise ValueError("Invalid position_text")
    return data.finish_position.where(data.finished & classification.str.isnumeric())


def valid_count(values, drivers):
    return prior_window(values.notna().astype(int), drivers, 10, "sum").fillna(0).astype(int)


def history_counts(count):
    return {"none": int(count.eq(0).sum()), "one": int(count.eq(1).sum()),
            "two_or_more": int(count.ge(2).sum())}


def feature_rows(data, definitions, columns, **eligibility):
    """Attach aligned series in schema order and keep sample counts out of the CSV."""
    result = data[CONTEXT].copy()
    for name, column in zip(definitions, columns, strict=True):
        result[name] = column
    result.attrs["eligibility"] = {key: int(value) for key, value in eligibility.items()}
    return result


def read_pair(folder, spec):
    raw = (folder / spec.CSV).read_bytes()
    meta = json.loads((folder / spec.META).read_text(encoding="utf-8"))
    if not isinstance(meta, dict) or meta.get("feature_schema_version") != spec.VERSION:
        raise ValueError("Unrecognized feature metadata")
    if digest(raw) != meta.get("csv_sha256"):
        raise ValueError("CSV checksum mismatch. Inspect the saved pair.")
    rows = pd.read_csv(io.BytesIO(raw), dtype={k: str for k in CONTEXT}, keep_default_na=False)
    if list(rows) != CONTEXT + list(spec.DEFINITIONS) or len(rows) != meta.get("total_records"):
        raise ValueError("Incorrect feature header or record count")
    if rows.duplicated(KEY).any():
        raise ValueError("Duplicate feature identity")
    return rows, meta


def publish(folder, spec, raw, meta):
    """Write only this builder's two files. Keep the backup if rollback fails."""
    if folder.resolve() != folder.absolute():
        raise ValueError("Use a direct output directory")
    folder.mkdir(parents=True, exist_ok=True)
    target, manifest = folder / spec.CSV, folder / spec.META
    if target.is_symlink() or manifest.is_symlink():
        raise ValueError("Refusing to replace a symbolic link")
    if target.exists() or manifest.exists():
        read_pair(folder, spec)
    stage = folder / f".features-{uuid4().hex}"
    stage.mkdir()
    backup = stage / "previous.csv"
    try:
        (stage / spec.CSV).write_bytes(raw)
        (stage / spec.META).write_text(json.dumps(meta, indent=2) + "\n",
                                       encoding="utf-8", newline="\n")
        if read_pair(stage, spec)[1] != meta:
            raise ValueError("Staged metadata mismatch")
        if target.exists():
            shutil.copyfile(target, backup)
        try:
            os.replace(stage / spec.CSV, target)
        except OSError:
            backup.unlink(missing_ok=True)
            raise
        try:
            os.replace(stage / spec.META, manifest)
        except OSError:
            if backup.exists():
                os.replace(backup, target)
            else:
                target.unlink()
            raise
        backup.unlink(missing_ok=True)
    finally:
        if not backup.exists():
            shutil.rmtree(stage)


def build(spec, source=SOURCE, folder=OUTPUT):
    raw = source.read_bytes()
    frame = pd.read_csv(io.BytesIO(raw), dtype=str, keep_default_na=False)
    features = spec.compute_features(frame)
    context = frame[CONTEXT].sort_values(["race_date", "driver_id"], ignore_index=True)
    checks = {
        "unique_driver_race_keys": not features.duplicated(KEY).any(),
        "one_row_per_input": len(features) == len(frame),
        "context_aligned": context.equals(features[CONTEXT].astype(str)),
        "chronological": features.race_date.is_monotonic_increasing,
    }
    if list(features) != CONTEXT + list(spec.DEFINITIONS) or not all(checks.values()):
        raise ValueError("Feature rows do not align with source context")
    metrics = features[list(spec.DEFINITIONS)]
    if np.isinf(metrics.to_numpy(dtype=float, na_value=np.nan)).any():
        raise ValueError("Non-finite feature")
    payload = features.to_csv(index=False, lineterminator="\n").encode("utf-8")
    sizes = features.groupby(TEAM_KEY).size()
    meta = {
        "source": source.relative_to(ROOT).as_posix() if source.is_relative_to(ROOT) else source.name,
        "source_sha256": digest(raw),
        "csv_sha256": digest(payload),
        "feature_schema_version": spec.VERSION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "feature_definitions": spec.DEFINITIONS,
        "total_records": len(features),
        "races": features.race_date.nunique(),
        "unique_drivers": features.driver_id.nunique(),
        "unique_constructors": features.constructor_id.nunique(),
        "unique_circuits": features.circuit_id.nunique(),
        "constructor_races": len(sizes),
        "single_driver_races": int(sizes.eq(1).sum()),
        "history": spec.history(features),
        "validation": {
            **checks,
            "missing_by_feature": metrics.isna().sum().to_dict(),
        },
    }
    if "eligibility" in features.attrs:
        meta["eligibility"] = features.attrs["eligibility"]
    if digest(source.read_bytes()) != meta["source_sha256"]:
        raise ValueError("Source checksum changed during generation")
    publish(folder, spec, payload, meta)
    return meta


def main(spec, argv=None):
    parser = argparse.ArgumentParser(description=spec.__doc__)
    parser.add_argument("--preview", action="store_true", help="Read saved rows")
    parser.add_argument("--all", action="store_true", help="Print every matching row")
    filters = {"driver": "driver_id", "team": "constructor_id", "circuit": "circuit_id",
               "season": "season"}
    for flag, field in filters.items():
        parser.add_argument("--" + flag, help=f"Preview by {field}")
    args = parser.parse_args(argv)
    try:
        selected = {flag: vars(args)[flag] for flag in filters if vars(args)[flag] is not None}
        if not (args.preview or args.all or selected):
            meta = build(spec)
            print(f"Saved {meta['total_records']} rows to {spec.CSV}")
            return 0
        rows, _ = read_pair(OUTPUT, spec)
        matches = pd.Series(True, index=rows.index)
        for flag, value in selected.items():
            field = filters[flag]
            allowed = sorted(rows[field].unique())
            if value.lower() not in allowed:
                raise ValueError(f"Unknown {field} {value!r}. Choose from {', '.join(allowed)}")
            matches &= rows[field].eq(value.lower())
        rows = rows[matches]
        if rows.empty:
            raise ValueError("No matching records for this combination of filters")
        if not args.all and not (args.driver or args.team) and len(rows) > 20:
            print(f"First 20 of {len(rows)} matching rows. Use --all for every row.")
            rows = rows.head(20)
        table = rows[["season", "round", "circuit_id", "driver_id", "constructor_id",
                      *spec.DEFINITIONS]].copy()
        for name in spec.DEFINITIONS:
            if any(part in name for part in ("avg", "rate", "std", "median", "share")):
                table[name] = table[name].map(lambda v: f"{float(v):.2f}" if v != "" else "-")
            else:
                table[name] = table[name].replace("", "-")
        table.columns = ["Year", "Rd", "Circuit", "Driver", "Team", *spec.HEADERS]
        print(table.to_string(index=False))
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    return 0
