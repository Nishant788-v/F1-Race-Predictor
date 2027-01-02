"""Check the eight saved pre-race inputs independently. Never write or join datasets."""

import argparse
import csv
import io
import json
import math
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

import build_circuit_features as circuit
import build_consistency_features as consistency
import build_constructor_features as constructor
import build_driver_form_features as form
import build_grid_features as grid
import build_racecraft_features as racecraft
import build_reliability_features as reliability
import build_teammate_features as teammate
from podium.features import common
from build_historical_dataset import SCHEMA

BUILDERS = (form, constructor, circuit, reliability, grid, racecraft, teammate, consistency)
SOURCE = Path("historical/driver_race_results.csv")


@dataclass
class Result:
    dataset: str
    features: int = 0
    records: int = 0
    blanks: int = 0
    errors: list[str] = field(default_factory=list)


def feature_names(builder):
    if builder is form:  # V0.6.1 predates the shared feature definitions.
        return [*form.METRICS, form.COUNT]
    return list(builder.DEFINITIONS)


def read_csv(raw):
    # Preserve literal blanks, "NaN" and duplicate headers as distinct cases.
    reader = csv.reader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
    header = next(reader, [])
    if not header:
        raise ValueError("Missing CSV header")
    duplicates = [name for name, n in Counter(header).items() if n > 1]
    if duplicates:
        raise ValueError(f"Duplicate columns: {duplicates}")
    rows = []
    for row in reader:
        if len(row) != len(header):
            raise ValueError(f"Wrong field count at CSV line {reader.line_num}")
        rows.append(row)
    return pd.DataFrame(rows, columns=header, dtype=str)


def check_schema(columns, expected):
    if list(columns) != expected:
        missing = sorted(set(expected) - set(columns))
        extra = sorted(set(columns) - set(expected))
        if missing or extra:
            raise ValueError(f"Schema mismatch: missing {missing}, unexpected {extra}")
        raise ValueError("Incorrect column order")


def read_source(path):
    raw = path.read_bytes()
    frame = read_csv(raw)
    check_schema(frame.columns, SCHEMA)
    for name in ("season", "round", "car_number", "finish_position", "grid", "laps"):
        pattern = r"[0-9]+" if name in ("grid", "laps") else r"[1-9][0-9]*"
        if not frame[name].str.fullmatch(pattern).all():
            raise ValueError(f"Invalid historical {name}")
    # Reuse the historical chronology, unique identity and input domain checks.
    data = common.prepare(frame, ["grid", "position_text"])
    if data.duplicated(["season", "round", "finish_position"]).any():
        raise ValueError("Duplicate historical finish position")
    common.eligible_grid(data)
    common.eligible_finish(data)
    return frame.sort_values(["race_date", "driver_id"], ignore_index=True), common.digest(raw)


def check_rows(rows, expected, names):
    actual = rows.set_index(common.KEY)
    if not actual.index.is_unique:
        duplicate = actual.index[actual.index.duplicated()][0]
        raise ValueError(f"Duplicate driver-race identity {duplicate}")

    # Match by key, even when drivers within a GP are listed in a different order.
    keys = pd.MultiIndex.from_frame(expected[common.KEY].astype(str))
    missing = keys.difference(actual.index)
    extra = actual.index.difference(keys)
    if len(missing) or len(extra):
        raise ValueError(f"Missing records: {len(missing)} {missing[:1].tolist()}, "
                         f"unexpected records: {len(extra)} {extra[:1].tolist()}")
    aligned = actual.reindex(keys)
    for name in common.CONTEXT:
        if name not in common.KEY:
            different = aligned[name].to_numpy() != expected[name].to_numpy()
            if different.any():
                raise ValueError(f"Context mismatch in {name} at {keys[different][0]}")
    if not rows.race_date.is_monotonic_increasing:
        raise ValueError("Rows are not chronological")

    for name in names:
        for key, text, value in zip(keys, aligned[name], expected[name], strict=True):
            if text == "":
                if not pd.isna(value):
                    raise ValueError(f"Unexpected blank in {name} at {key}")
                continue
            if pd.isna(value):
                raise ValueError(f"Expected blank in {name} at {key}")
            try:
                if "_" in text or text.strip() != text:
                    raise ValueError
                number = float(text)
            except ValueError:
                raise ValueError(f"Invalid number in {name} at {key}: {text!r}") from None
            if not math.isfinite(number):
                raise ValueError(f"Non-finite number in {name} at {key}")
            if number != value:
                raise ValueError(f"Value mismatch in {name} at {key}: {text} vs {value}")


def check_metadata(path, builder, expected, source_hash, csv_hash):
    meta = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(meta, dict):
        raise ValueError("Expected a JSON metadata object")
    try:
        timestamp = datetime.fromisoformat(meta["generated_at_utc"])
        if timestamp.utcoffset() != timedelta(0):
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise ValueError("Invalid generated_at_utc timestamp") from None

    checks = {"unique_driver_race_keys": True, "one_row_per_input": True, "chronological": True}
    required = {
        "source": "data/" + SOURCE.as_posix(), "source_sha256": source_hash,
        "csv_sha256": csv_hash, "total_records": len(expected),
        "unique_drivers": expected.driver_id.nunique(), "validation": checks,
    }
    if builder is form:
        counts = expected[form.COUNT]
        required.update(feature_schema_version="0.6.1", window_size=form.WINDOW, history={
            "none": int(counts.eq(0).sum()), "full": int(counts.eq(form.WINDOW).sum()),
            "partial": int(counts.between(1, form.WINDOW - 1).sum()),
        })
        checks["rows_with_missing_metrics"] = int(expected[form.METRICS].isna().any(axis=1).sum())
    else:
        sizes = expected.groupby(common.TEAM_KEY).size()
        required.update(
            feature_schema_version=builder.VERSION, feature_definitions=builder.DEFINITIONS,
            races=expected.race_date.nunique(), unique_circuits=expected.circuit_id.nunique(),
            unique_constructors=expected.constructor_id.nunique(), constructor_races=len(sizes),
            single_driver_races=int(sizes.eq(1).sum()), history=builder.history(expected),
        )
        checks["context_aligned"] = True
        checks["missing_by_feature"] = expected[feature_names(builder)].isna().sum().to_dict()
        if "eligibility" in expected.attrs:
            required["eligibility"] = expected.attrs["eligibility"]
    invalid = [name for name, value in required.items() if meta.get(name) != value]
    if invalid:
        raise ValueError("Metadata mismatch: " + ", ".join(invalid))


def validate_inputs(data_dir=common.ROOT / "data", builders=BUILDERS):
    """Return one result per input. A bad historical source blocks all comparisons."""
    source, source_hash = read_source(data_dir / SOURCE)
    folder = data_dir / "features"
    owners = {}
    for builder in builders:
        for name in feature_names(builder):
            owners.setdefault(name, builder.CSV)
    results = []
    for builder in builders:
        result = Result(builder.CSV)
        results.append(result)
        names = feature_names(builder)
        try:
            raw = (folder / builder.CSV).read_bytes()
            rows = read_csv(raw)
            result.records = len(rows)
            columns = [name for name in rows if name not in common.CONTEXT]
            result.features = len(columns)
            for name in columns:
                owner = owners.setdefault(name, builder.CSV)
                if owner != builder.CSV:
                    result.errors.append(f"Feature collision: {name} also in {owner}")
            check_schema(rows.columns, common.CONTEXT + names)
            result.blanks = int(rows[names].eq("").sum().sum())
            # Run the pure calculation only. Never invoke build() or publish().
            expected = builder.compute_features(source)
            if not expected[common.CONTEXT].astype(str).equals(source[common.CONTEXT]):
                raise ValueError("Recomputed identities or context differ from the historical source")
        except (OSError, ValueError, csv.Error) as exc:
            result.errors.append(str(exc))
            continue
        try:
            check_rows(rows, expected, names)
        except ValueError as exc:
            result.errors.append(str(exc))
        try:
            check_metadata(folder / builder.META, builder, expected, source_hash, common.digest(raw))
        except (OSError, ValueError) as exc:
            result.errors.append(f"{builder.META}: {exc}")
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=common.ROOT / "data",
                        help="Data directory containing historical/ and features/")
    args = parser.parse_args(argv)
    try:
        results = validate_inputs(args.data_dir)
    except (OSError, ValueError, csv.Error) as exc:
        print(f"FAIL: {SOURCE.as_posix()}: {exc}")
        return 1

    print(f"{'Dataset':<28} {'Features':>8} {'Records':>8} {'Blanks':>8}  Status")
    for row in results:
        status = "FAIL" if row.errors else "PASS"
        print(f"{row.dataset:<28} {row.features:>8} {row.records:>8,} {row.blanks:>8,}  {status}")
        for error in row.errors:
            print(f"  - {error}")
    failed = sum(bool(row.errors) for row in results)
    if failed:
        print(f"{failed} of {len(results)} datasets failed validation.")
        return 1
    print(f"PASS: {len(results)} datasets, {sum(r.features for r in results)} distinct features, "
          f"{sum(r.blanks for r in results):,} expected blanks.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
