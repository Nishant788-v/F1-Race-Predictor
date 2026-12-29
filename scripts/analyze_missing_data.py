"""Audit pre-race blanks. No options writes reports, any view is read-only."""

import argparse
import csv
import io
import json
import os
import shutil
from collections import Counter, defaultdict
from uuid import uuid4

import pandas as pd

import build_circuit_features as circuit
import build_combined_features as combined
import build_teammate_features as teammate
import feature_common as common
import validate_feature_inputs as inputs

DATA = combined.DATA
GROUPS = combined.GROUPS
FAMILY = {name: group for group, names in GROUPS.items() for name in names}
DIMENSIONS = {"season": "season", "driver": "driver_id",
              "constructor": "constructor_id", "circuit": "circuit_id"}
META = "missing_data_metadata.json"
ALWAYS_DEFINED = {
    "prior_races_count", "team_prior_races_count", "circuit_prior_races_count",
    "team_circuit_prior_races_count", "consecutive_finishes", "reliability_prior_starts",
    "grid_prior_valid_count", "racecraft_prior_valid_count", "teammate_comparison_count",
    "teammate_grid_comparison_count", "consistency_prior_valid_count",
}


def percent(part, total):
    return round(100 * part / total, 4) if total else None


def gain_reason(history):
    # Check the finish first. Only blame the grid when a usable finish exists.
    if not any(r.valid_finish for r in history):
        return "no_eligible_finish"
    if not any(r.valid_gain for r in history):
        return "invalid_grid"
    return None


def reason(name, prior, visits, team_starts, first_team_visit):
    """One explanation per blank, using observations strictly before this race."""
    family = FAMILY.get(name)
    if name in ALWAYS_DEFINED:
        return "unexpected"
    if family is None:
        return "unresolved"
    if family == "circuit":
        if name.startswith("team_"):
            return "first_constructor_at_circuit" if first_team_visit else "unexpected"
        if not visits:
            return "first_driver_at_circuit"
        if name == circuit.GAIN:
            return gain_reason(visits) or "unexpected"
        return "unexpected"

    width = 5 if name.endswith("_last_5") else 10
    if family == "constructor" or name == "team_mechanical_dnf_rate_last_10":
        if not team_starts:
            return "first_constructor_appearance"
        if "dnf_rate" in name and not sum(team_starts[-width:]):
            return "zero_starts"
        return "unexpected"
    if name == "races_since_last_dnf":
        return "unexpected" if any(r.dnf for r in prior) else "no_recorded_dnf"
    if not prior:
        return "no_driver_history"

    window = prior[-width:]
    if family == "reliability":
        history = window if "_last_" in name else prior
        if not any(r.started for r in history):
            return "zero_starts"
    elif family == "grid":
        valid = sum(r.valid_grid for r in window)
        if not valid:
            return "invalid_grid" if any(r.started for r in window) else "zero_starts"
        if name == "grid_std_last_10" and valid < 2:
            return "insufficient_observations"
    elif family == "racecraft":
        excluded = gain_reason(window)
        if excluded:
            return excluded
        if name == "best_recovery_last_10" and not any(r.positive_gain for r in window):
            return "no_positive_recovery"
        if name == "positions_gained_std_last_10" and sum(r.valid_gain for r in window) < 2:
            return "insufficient_observations"
    elif family == "teammate":
        if "grid" in name:
            return "unexpected" if any(r.grid_pair for r in window) else "no_grid_pair"
        pairs = [r for r in window if r.finish_pair]
        if not pairs:
            return "no_finish_pair"
        if name == "teammate_points_share_last_10" and sum(r.pair_points for r in pairs) == 0:
            return "zero_pair_points"
    elif family == "consistency":
        # Points use the last five/ten starts, so only the number of prior starts
        # matters for their two-sample minimum. Finish windows include DNS rows.
        if name.startswith("points_std"):
            if sum(r.started for r in prior) < 2:
                return "insufficient_observations"
        else:
            valid = sum(r.valid_finish for r in window)
            if not valid:
                return "no_eligible_finish"
            if valid < 2 and ("_std_" in name or "range" in name or "deviation" in name):
                return "insufficient_observations"
    return "unexpected"


def classify(source, blanks):
    data = common.prepare(source, ["grid", "position_text"])
    data["valid_finish"] = common.eligible_finish(data).notna()
    data["valid_grid"] = common.eligible_grid(data).notna()
    gain = circuit.positions_gained(data)
    data["valid_gain"] = gain.notna()
    data["positive_gain"] = gain.gt(0)
    finish, grid, _, pair_points = teammate.comparisons(data)
    data["pair_points"] = pair_points
    data["finish_pair"] = finish.notna()
    data["grid_pair"] = grid.notna()

    drivers, visits, teams = defaultdict(list), defaultdict(list), defaultdict(list)
    team_visits = set()
    breakdown = defaultdict(Counter)
    per_record = {}
    for _, race in data.groupby(["season", "round"], sort=False):
        for row in race.itertuples(index=False):
            key = (str(row.season), str(row.round), row.driver_id)
            prior = drivers[row.driver_id]
            here = visits[row.driver_id, row.circuit_id]
            first = (row.constructor_id, row.circuit_id) not in team_visits
            causes = Counter()
            for name in blanks[key]:
                label = reason(name, prior, here, teams[row.constructor_id], first)
                breakdown[name][label] += 1
                causes[label] += 1
            per_record[key] = "|".join(f"{k}={v}" for k, v in sorted(causes.items()))
            prior.append(row)
            here.append(row)
        # Neither teammate may see the current race in the constructor history.
        for team, starts in race.groupby("constructor_id").started.sum().items():
            teams[team].append(starts)
            team_visits.add((team, race.circuit_id.iloc[0]))
    return dict(breakdown), per_record


def verify_counts(raw, mask):
    """Count literal empty fields independently with the standard library."""
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
    totals = Counter()
    records = {}
    for row in reader:
        key = tuple(row[k] for k in common.KEY)
        if key in records:
            raise ValueError(f"Duplicate identity {key}")
        names = [name for name in mask.columns if row[name] == ""]
        totals.update(names)
        records[key] = names
    if ({name: totals[name] for name in mask} != mask.sum().to_dict()
            or len(records) != len(mask)
            or any(records.get(key) != mask.columns[flags].tolist()
                   for key, flags in zip(mask.index, mask.to_numpy()))):
        raise ValueError("Independent missing counts disagree")
    return records


def stats(mask):
    rows, features = mask.shape
    missing = int(mask.sum().sum())
    incomplete = int(mask.any(axis=1).sum())
    return {"records": rows, "features": features, "cells": mask.size,
            "missing_count": missing, "missing_pct": percent(missing, mask.size),
            "complete_rows": rows - incomplete, "incomplete_rows": incomplete,
            "dropna_loss_pct": percent(incomplete, rows)}


def reports(context, mask, reasons):
    summary = pd.DataFrame([
        {"feature": name, "group": FAMILY[name], "records": len(mask),
         "missing_count": int(n), "missing_pct": percent(int(n), len(mask))}
        for name, n in mask.sum().items()
    ])
    tables = {"summary": summary, "by_group": pd.DataFrame([
        {"group": group, **stats(mask[names])} for group, names in GROUPS.items()
    ])}
    records = context.copy()
    records["missing_count"] = mask.sum(axis=1).to_numpy()
    records["missing_pct"] = records.missing_count.map(lambda n: percent(n, len(mask.columns)))
    records["reasons"] = [reasons[k] for k in mask.index]
    tables["by_record"] = records
    for dimension, column in DIMENSIONS.items():
        tables["by_" + dimension] = pd.DataFrame([
            {column: value, **stats(mask.iloc[indices])}
            for value, indices in context.groupby(column, sort=True).indices.items()
        ])
    return tables


def analyze(data_dir=DATA):
    folder = data_dir / "features"
    raw = (folder / combined.CSV).read_bytes()
    manifest = json.loads((folder / combined.META).read_bytes())
    source, source_hash = inputs.read_source(data_dir / inputs.SOURCE)
    if manifest["csv_sha256"] != common.digest(raw) or manifest["source_sha256"] != source_hash:
        raise ValueError("Combined or historical checksum mismatch")
    rows = inputs.read_csv(raw)
    inputs.check_schema(rows.columns, common.CONTEXT + list(FAMILY))
    if not rows[common.CONTEXT].equals(source[common.CONTEXT]):
        raise ValueError("Combined records do not match historical context")
    # Step 1 reads literal strings. In particular, '0' and '0.0' are observed values.
    mask = rows.set_index(common.KEY)[list(FAMILY)].eq("")
    blanks = verify_counts(raw, mask)
    if mask.sum().to_dict() != manifest["missing_by_feature"]:
        raise ValueError("Missing counts disagree with combined metadata")
    breakdown, reasons = classify(source, blanks)
    tables = reports(rows[common.CONTEXT], mask, reasons)
    totals = stats(mask)
    causes = Counter()
    for counts in breakdown.values():
        causes.update(counts)
    missing = totals["missing_count"]
    if (sum(causes.values()) != missing or missing != manifest["missing_cells"]
            or any(table.missing_count.sum() != missing for table in tables.values())):
        raise ValueError("Missing counts do not reconcile")
    counts = mask.sum()
    metadata = {
        "schema_version": "0.6.9", "source_sha256": source_hash,
        "combined_sha256": common.digest(raw), **totals,
        "complete_features": counts[counts == 0].index.tolist(),
        "most_missing_features": counts[counts == counts.max()].index.tolist() if missing else [],
        "missing_by_reason": {**{"unexpected": 0, "unresolved": 0}, **causes},
        "reasons_by_feature": breakdown,
        "validation": {"standard_library_counts_match": True, "all_reports_reconcile": True,
                       "classified_cells": sum(causes.values())},
    }
    return tables, metadata


def publish(folder, tables, metadata):
    """Stage deterministic reports together and restore the old set on failure."""
    files = {f"missing_data_{name}.csv": table.to_csv(index=False, lineterminator="\n").encode()
             for name, table in tables.items()}
    hashes = {name: common.digest(raw) for name, raw in files.items()}
    files[META] = (json.dumps({**metadata, "report_sha256": hashes}, indent=2, sort_keys=True)
                   + "\n").encode()
    if folder.resolve() != folder.absolute():
        raise ValueError("Use a direct analysis directory")
    folder.mkdir(parents=True, exist_ok=True)
    previous = {}
    # Inherit the project directory's permissions on Windows.
    stage = folder / f".analysis-{uuid4().hex}"
    stage.mkdir()
    try:
        for name, raw in files.items():
            target = folder / name
            if target.is_symlink():
                raise ValueError(f"Refusing to replace symbolic link {target}")
            previous[name] = target.read_bytes() if target.exists() else None
            (stage / name).write_bytes(raw)
            if (stage / name).read_bytes() != raw:
                raise ValueError(f"Staging failed for {name}")
        replaced = []
        try:
            for name in files:
                os.replace(stage / name, folder / name)
                replaced.append(name)
        except OSError:
            for name in reversed(replaced):
                if previous[name] is None:
                    (folder / name).unlink()
                else:
                    (stage / name).write_bytes(previous[name])
                    os.replace(stage / name, folder / name)
            raise
    finally:
        shutil.rmtree(stage)


def show_summary(tables, meta):
    print(f"{meta['records']:,} rows x {meta['features']} features | "
          f"{meta['missing_count']:,} / {meta['cells']:,} missing ({meta['missing_pct']:.2f}%)")
    print(f"Complete rows {meta['complete_rows']:,} | Dropping incomplete rows would lose "
          f"{meta['incomplete_rows']:,} ({meta['dropna_loss_pct']:.2f}%)")
    print(f"Complete features {len(meta['complete_features'])} | Independent counts match")
    print("\nMost missing")
    top = tables["summary"].nlargest(5, "missing_count", keep="all")
    print(top[["feature", "missing_count", "missing_pct"]].to_string(index=False))
    print("\nReason                             Cells")
    for name, count in sorted(meta["missing_by_reason"].items(), key=lambda x: -x[1]):
        print(f"{name:<33}{count:>7,}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    views = parser.add_mutually_exclusive_group()
    views.add_argument("--summary", action="store_true")
    for name in ("feature", "group", *DIMENSIONS, "record"):
        views.add_argument("--by-" + name, dest="table", action="store_const",
                           const="summary" if name == "feature" else "by_" + name)
    views.add_argument("--driver", help="Inspect all appearances of one driver ID")
    args = parser.parse_args(argv)
    try:
        tables, meta = analyze()
        if args.driver is not None:
            records = tables["by_record"]
            selected = records[records.driver_id == args.driver.lower()]
            if selected.empty:
                parser.error(f"Unknown driver ID {args.driver!r}")
            print(f"{args.driver} | {len(selected)} races | "
                  f"{selected.missing_count.sum():,} missing cells")
            print(selected[["season", "round", "circuit_id", "constructor_id",
                            "missing_count", "missing_pct"]].to_string(index=False))
        elif args.table:
            table = tables[args.table]
            if args.table == "by_record":
                table = table[["season", "round", "driver_id", "circuit_id", "missing_count", "missing_pct"]]
            table = table.rename(columns={
                "missing_pct": "Missing%", "missing_count": "Blanks", "complete_rows": "Complete",
                "incomplete_rows": "Incomplete", "dropna_loss_pct": "Loss%", "records": "Rows",
            })
            print(table.to_string(index=False))
        else:
            if not args.summary:
                publish(DATA / "analysis", tables, meta)
                print("Saved missing-data reports in data/analysis")
            show_summary(tables, meta)
    except (OSError, ValueError, KeyError, csv.Error) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
