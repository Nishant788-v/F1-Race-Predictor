"""Build the validated master pre-race CSV, or inspect the saved pair read-only.

Order: historical context, then V0.6.1 through V0.6.8 in release order.
Within each family retain the exact feature order declared by its builder.
"""

import argparse
import csv
import sys
from datetime import datetime, timezone
from pathlib import Path

from podium.features import common
import validate_feature_inputs as inputs
from verify_combined_features import verify

DATA = common.ROOT / "data"
CSV = "combined_features.csv"
META = "combined_metadata.json"
VERSION = "0.6.9"
BUILDERS = {b.CSV.removesuffix("_features.csv"): b for b in inputs.BUILDERS}
GROUPS = {name: inputs.feature_names(b) for name, b in BUILDERS.items()}
DEFINITIONS = [column for group in GROUPS.values() for column in group]


def checksums(data_dir):
    paths = [inputs.SOURCE]
    for builder in BUILDERS.values():
        paths.extend([Path("features") / builder.CSV, Path("features") / builder.META])
    return {path.name: common.digest((data_dir / path).read_bytes()) for path in paths}


def combine(source, tables):
    """Use historical identities as the left side of every one-to-one join."""
    master = source[common.CONTEXT].sort_values(["race_date", "driver_id"], ignore_index=True)
    reference = master.set_index(common.KEY)
    if not reference.index.is_unique:
        raise ValueError("Historical source: duplicate driver-race identity")
    for family, names in GROUPS.items():
        table = tables[family]
        inputs.check_schema(table.columns, common.CONTEXT + names)
        if set(names).intersection(master.columns):
            raise ValueError(f"{family}: duplicate feature names")
        context = table[common.CONTEXT].set_index(common.KEY)
        if not context.index.is_unique:
            raise ValueError(f"{family}: duplicate driver-race identity")
        if len(context) != len(reference) or not context.index.isin(reference.index).all():
            raise ValueError(f"{family}: missing or unexpected identities")
        if not context.reindex(reference.index).equals(reference):
            raise ValueError(f"{family}: conflicting race context")

        # Only add the family's features. Keep the original numeric strings and blanks.
        master = master.merge(table[common.KEY + names], on=common.KEY, how="left",
                              validate="one_to_one", suffixes=(False, False), sort=False)

    if list(master) != common.CONTEXT + DEFINITIONS or master.isna().any().any():
        raise ValueError("Unexpected columns or unmatched records after integration")
    return master


def build(data_dir=DATA, output=None):
    folder = data_dir / "features"
    before = checksums(data_dir)
    results = inputs.validate_inputs(data_dir)
    errors = [f"{r.dataset}: {error}" for r in results for error in r.errors]
    if errors:
        raise ValueError("Input validation failed:\n" + "\n".join(errors))

    source, source_hash = inputs.read_source(data_dir / inputs.SOURCE)
    tables = {}
    for family, builder in BUILDERS.items():
        raw = (folder / builder.CSV).read_bytes()
        if common.digest(raw) != before[builder.CSV]:
            raise ValueError(f"{builder.CSV} changed during validation")
        tables[family] = inputs.read_csv(raw)
    if source_hash != before[inputs.SOURCE.name]:
        raise ValueError("Historical source changed during validation")

    master = combine(source, tables)
    payload = master.to_csv(index=False, lineterminator="\n").encode("utf-8")
    report = verify(data_dir, payload)
    metadata = {
        "feature_schema_version": VERSION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "data/" + inputs.SOURCE.as_posix(),
        "source_sha256": source_hash,
        "input_sha256": {b.CSV: before[b.CSV] for b in BUILDERS.values()},
        "input_metadata_sha256": {b.META: before[b.META] for b in BUILDERS.values()},
        "csv_sha256": common.digest(payload),
        "primary_key": common.KEY,
        "context_columns": common.CONTEXT,
        "sort_order": ["race_date", "driver_id"],
        "feature_names": DEFINITIONS,
        "feature_groups": GROUPS,
        "feature_sources": {field: BUILDERS[group].CSV
                            for group, fields in GROUPS.items() for field in fields},
        "missing_by_feature": master[DEFINITIONS].eq("").sum().to_dict(),
        "validation": {
            "inputs_passed": len(results), "one_to_one": True, "context_aligned": True,
            "chronological": True, "input_checksums_unchanged": True,
            "cells_checked": report.pop("cells_checked"), "mismatches": report.pop("mismatches"),
        },
        **report,
    }
    if checksums(data_dir) != before:
        raise ValueError("Input checksums changed during generation. Publication cancelled.")
    common.publish(folder if output is None else output, sys.modules[__name__], payload, metadata)
    return metadata


def summary(meta):
    print(f"{meta['total_records']:,} rows | {meta['total_columns']} columns | "
          f"{meta['feature_count']} features | {meta['races']} races")
    print(f"Seasons {meta['seasons'][0]}-{meta['seasons'][-1]} | "
          f"{meta['unique_drivers']} drivers | {meta['unique_constructors']} teams | "
          f"{meta['unique_circuits']} circuits")
    for group, names in meta["feature_groups"].items():
        print(f"  {group:<16} {len(names):>2} features")
    print(f"{meta['missing_cells']:,} blanks | SHA-256 {meta['csv_sha256']}")


def display(value):
    if value == "":
        return "-"
    number = float(value)
    return str(int(number)) if number.is_integer() else f"{number:.2f}"


def preview(folder, args):
    rows, meta = common.read_pair(folder, sys.modules[__name__])
    if args.summary:
        summary(meta)
        return
    for option, column in [("driver", "driver_id"), ("team", "constructor_id"),
                           ("season", "season"), ("round", "round"), ("circuit", "circuit_id")]:
        value = getattr(args, option)
        if value is not None:
            rows = rows[rows[column].eq(str(value).lower())]
            if rows.empty:
                raise ValueError(f"No records matching {column}={value!r} with these filters")

    groups = [args.group] if args.group else GROUPS
    if len(rows) == 1:
        row = rows.iloc[0]
        print(f"{row.race_date}  {row.race_name}  R{row['round']}  "
              f"{row.driver_name} ({row.driver_id})  {row.constructor_id}  {row.circuit_id}")
        for group in groups:
            print(f"\n[{group}]")
            for name in GROUPS[group]:
                print(f"  {name:<40} {display(row[name]):>8}")
        return

    if not args.all and not (args.driver or args.team) and len(rows) > 20:
        print(f"First 20 of {len(rows):,} rows. Use --all for all matching rows.")
        rows = rows.head(20)
    for group in groups:
        print(f"\n[{group}]")
        table = rows[["season", "round", "circuit_id", "driver_id", "constructor_id"]].copy()
        table.columns = ["Year", "Rd", "Circuit", "Driver", "Team"]
        labels = getattr(BUILDERS[group], "HEADERS", ["AvgPts", "AvgFin", "Wins", "Pods", "Prior"])
        for label, name in zip(labels, GROUPS[group], strict=True):
            table[label] = rows[name].map(display)
        print(table.to_string(index=False))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", action="store_true", help="Show saved dataset statistics")
    parser.add_argument("--preview", action="store_true", help="Read the saved CSV by group")
    parser.add_argument("--all", action="store_true", help="Remove the preview row limit")
    parser.add_argument("--group", choices=GROUPS, help="Show one feature family")
    parser.add_argument("--driver")
    parser.add_argument("--team")
    parser.add_argument("--season", type=int)
    parser.add_argument("--round", type=int, help="Select one race with --season and --driver")
    parser.add_argument("--circuit")
    args = parser.parse_args(argv)
    try:
        if any(v is not None and v is not False for v in vars(args).values()):
            preview(DATA / "features", args)
        else:
            meta = build()
            print(f"Saved {CSV} and {META}")
            summary(meta)
    except (ValueError, OSError, csv.Error, KeyError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
