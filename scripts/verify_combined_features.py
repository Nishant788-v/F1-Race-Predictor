"""Audit the combined CSV against the original CSVs using only the standard library."""

import csv
import io
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
CONTEXT = ["season", "round", "race_date", "race_name", "circuit_id",
           "driver_id", "driver_name", "constructor_id"]
FAMILIES = ("driver_form", "constructor", "circuit", "reliability", "grid",
            "racecraft", "teammate", "consistency")


def index_csv(raw, label):
    reader = csv.reader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
    header = next(reader, [])
    if len(header) != len(set(header)) or not set(CONTEXT).issubset(header):
        raise ValueError(f"{label}: duplicate columns or missing context")
    records = {}
    for fields in reader:
        if len(fields) != len(header):
            raise ValueError(f"{label}: wrong field count at line {reader.line_num}")
        row = dict(zip(header, fields))
        key = (row["season"], row["round"], row["driver_id"])
        if key in records:
            raise ValueError(f"{label}: duplicate identity {key}")
        records[key] = row
    if not records:
        raise ValueError(f"{label}: no records")
    return header, records


def check_context(label, source, rows):
    missing = source.keys() - rows.keys()
    extra = rows.keys() - source.keys()
    if missing or extra:
        raise ValueError(f"{label}: {len(missing)} missing and {len(extra)} unexpected identities")
    for key, row in rows.items():
        for column in CONTEXT:
            if row[column] != source[key][column]:
                raise ValueError(f"{label}: {column} mismatch at {key}")


def verify(data_dir=DATA, payload=None):
    """Check either candidate CSV bytes before publication or the saved file."""
    folder = data_dir / "features"
    _, source = index_csv((data_dir / "historical/driver_race_results.csv").read_bytes(), "source")
    if payload is None:
        payload = (folder / "combined_features.csv").read_bytes()
    header, combined = index_csv(payload, "combined")
    check_context("combined", source, combined)
    order = sorted(source, key=lambda key: (source[key]["race_date"], key[2]))
    if list(combined) != order:
        raise ValueError("Combined rows must be sorted by date and driver ID")

    expected = CONTEXT.copy()
    checked = blanks = mismatches = 0
    first = None
    for family in FAMILIES:
        raw = (folder / f"{family}_features.csv").read_bytes()
        columns, rows = index_csv(raw, family)
        check_context(family, source, rows)
        features = columns[len(CONTEXT):]
        if columns[:len(CONTEXT)] != CONTEXT or set(features).intersection(expected):
            raise ValueError(f"{family}: invalid context order or feature collision")
        expected.extend(features)
        for key, row in rows.items():
            for name in features:
                checked += 1
                blanks += row[name] == ""
                # Compare strings, including every decimal digit and empty field.
                if combined[key].get(name) != row[name]:
                    mismatches += 1
                    if first is None:
                        first = (key, name)
    if header != expected:
        raise ValueError("Combined columns do not match the expected feature order")
    if mismatches:
        raise ValueError(f"{mismatches:,} mismatches in {checked:,} cells, first at {first}")

    return {
        "total_records": len(combined), "total_columns": len(header),
        "feature_count": len(header) - len(CONTEXT),
        "races": len({key[:2] for key in combined}),
        "unique_drivers": len({key[2] for key in combined}),
        "unique_constructors": len({r["constructor_id"] for r in combined.values()}),
        "unique_circuits": len({r["circuit_id"] for r in combined.values()}),
        "seasons": sorted({int(key[0]) for key in combined}),
        "cells_checked": checked, "missing_cells": blanks, "mismatches": mismatches,
    }


if __name__ == "__main__":
    try:
        report = verify()
    except (OSError, ValueError, csv.Error) as exc:
        raise SystemExit(f"FAIL: {exc}") from exc
    for field, value in report.items():
        print(f"{field:22} {value:,}" if isinstance(value, int) else f"{field:22} {value}")
