"""Explore pairwise pre-race correlations. View options never publish reports."""

import argparse
import json
import math
from datetime import datetime, timezone
from itertools import combinations_with_replacement

import numpy as np
import pandas as pd

import build_combined_features as combined
from podium.features import common
import validate_feature_inputs as inputs
from analysis_common import publish_reports
from verify_feature_correlations import verify

DATA = combined.DATA
META = "correlation_metadata.json"
DEFAULT_MIN = 30
HIGH = 0.90
GAP = 0.20
MODE_SHARE = 0.95
PERFECT_TOL = 1e-12
METHODS = ("pearson", "spearman")
BANDS = [(0.95, "Very high"), (HIGH, "High"), (0.70, "Strong"), (0.50, "Moderate"),
         (0.30, "Weak"), (0.0, "Very weak")]


def strength(value):
    if not math.isfinite(value):
        return "Undefined"
    return next(label for lower, label in BANDS if abs(value) >= lower)


def pearson(x, y):
    dx, dy = x - x.mean(), y - y.mean()
    value = (dx * dy).sum() / math.sqrt((dx * dx).sum() * (dy * dy).sum())
    if not math.isfinite(value) or abs(value) > 1 + PERFECT_TOL:
        raise ValueError("Invalid correlation arithmetic")
    return float(np.clip(value, -1, 1))


def coefficients(left, right, minimum):
    valid = ~np.isnan(left) & ~np.isnan(right)
    n = int(valid.sum())
    if n < minimum:
        return n, "insufficient", math.nan, math.nan
    x, y = left[valid], right[valid]
    if x.min() == x.max() or y.min() == y.max():
        return n, "constant", math.nan, math.nan
    # Removing a row can change ranks. Rank only the common observations.
    rx, ry = pd.DataFrame({"x": x, "y": y}).rank(method="average").to_numpy().T
    return n, "defined", pearson(x, y), pearson(rx, ry)


def calculate(frame, groups, minimum=DEFAULT_MIN):
    if minimum < 2:
        raise ValueError("Minimum observations must be at least 2")
    names = [name for fields in groups.values() for name in fields]
    if len(names) < 2 or len(set(names)) != len(names) or list(frame) != names:
        raise ValueError("Expected unique feature names in group order")
    owner = {name: group for group, fields in groups.items() for name in fields}
    values = frame.to_numpy(dtype=float).T
    if np.isinf(values).any():
        raise ValueError("Infinite feature value")
    matrices = {name: np.zeros((len(names), len(names)), dtype=dtype)
                for name, dtype in [("counts", int), ("pearson", float), ("spearman", float)]}
    rows = []
    for i, j in combinations_with_replacement(range(len(names)), 2):
        n, status, p, s = coefficients(values[i], values[j], minimum)
        if i == j and status == "defined":
            p = s = 1.0
        for key, value in (("counts", n), ("pearson", p), ("spearman", s)):
            matrices[key][i, j] = matrices[key][j, i] = value
        if i == j:
            continue
        a, b = names[i], names[j]
        rows.append({
            "feature_a": a, "feature_b": b, "group_a": owner[a], "group_b": owner[b],
            "valid_count": n, "missing_count": len(frame) - n, "status": status,
            "pearson": p, "spearman": s, "abs_pearson": abs(p), "abs_spearman": abs(s),
            "pearson_class": strength(p), "spearman_class": strength(s),
            "potential_redundancy": max(abs(p), abs(s)) >= HIGH,
            "method_gap": abs(p - s), "large_method_gap": abs(p - s) >= GAP,
        })
    tables = {key: pd.DataFrame(mat, columns=names, index=names).rename_axis("feature")
              for key, mat in matrices.items()}
    return tables, pd.DataFrame(rows)


def group_summary(pairs):
    rows = []
    for (a, b), group in pairs.groupby(["group_a", "group_b"], sort=False):
        row = {"group_a": a, "group_b": b, "pairs": len(group),
               "high_either": group.potential_redundancy.sum(),
               "undefined": group.status.ne("defined").sum()}
        for method in METHODS:
            valid = group["abs_" + method].dropna()
            row.update({f"{method}_mean_abs": valid.mean(), f"{method}_median_abs": valid.median(),
                        f"{method}_max_abs": valid.max(), f"{method}_high": valid.ge(HIGH).sum()})
        rows.append(row)
    return pd.DataFrame(rows)


def diagnostics(frame, pairs, minimum):
    constant, near, insufficient = [], {}, []
    for name in frame:
        counts = frame[name].value_counts()
        n = int(counts.sum())
        if n < minimum:
            insufficient.append(name)
        if len(counts) == 1:
            constant.append(name)
        elif n and counts.iloc[0] / n >= MODE_SHARE:
            near[name] = {"mode": float(counts.index[0]), "share": float(counts.iloc[0] / n)}
    return {
        "constant_features": constant, "near_constant_features": near,
        "insufficient_features": insufficient,
        "flagged_pairs": int(pairs.potential_redundancy.sum()),
        "large_gap_pairs": int(pairs.large_method_gap.sum()),
        "valid_range": [int(pairs.valid_count.min()), int(pairs.valid_count.max())],
        "perfect_pairs": {m: pairs.loc[pairs[m].abs().ge(1 - PERFECT_TOL),
                                       ["feature_a", "feature_b", m]].to_dict("records")
                          for m in METHODS},
        "class_counts": {m: pairs[m + "_class"].value_counts().to_dict() for m in METHODS},
    }


def load_features(data_dir):
    folder = data_dir / "features"
    raw = (folder / combined.CSV).read_bytes()
    manifest = (folder / combined.META).read_bytes()
    meta = json.loads(manifest)
    if common.digest(raw) != meta["csv_sha256"] or meta["feature_groups"] != combined.GROUPS:
        raise ValueError("Combined checksum or groups do not match")
    rows = inputs.read_csv(raw)
    inputs.check_schema(rows.columns, common.CONTEXT + combined.DEFINITIONS)
    if rows.duplicated(common.KEY).any() or len(rows) != meta["total_records"]:
        raise ValueError("Invalid combined identities or row count")
    features = rows[combined.DEFINITIONS]
    # Convert full-precision CSV text directly to binary floats. Only empty fields are missing.
    frame = features.mask(features.eq("")).astype(float)
    if frame.isna().sum().to_dict() != meta["missing_by_feature"]:
        raise ValueError("Unexpected missing observations")
    return raw, manifest, frame


def serialize(matrices, pairs):
    files = {}
    for key, table in matrices.items():
        name = "correlation_observation_counts" if key == "counts" else key + "_correlation_matrix"
        files[name + ".csv"] = table.to_csv(lineterminator="\n").encode()
    for name, table in [
        ("feature_correlation_pairs", pairs),
        ("highly_correlated_features", pairs[pairs.potential_redundancy]),
        ("undefined_correlation_pairs", pairs[pairs.status != "defined"]),
        ("feature_group_correlations", group_summary(pairs)),
    ]:
        files[name + ".csv"] = table.to_csv(index=False, lineterminator="\n").encode()
    return files


def build(data_dir=DATA, minimum=DEFAULT_MIN, output=None):
    raw, manifest, frame = load_features(data_dir)
    matrices, pairs = calculate(frame, combined.GROUPS, minimum)
    files = serialize(matrices, pairs)
    verification = verify(raw, files, json.loads(manifest)["feature_groups"], minimum)
    metadata = {
        "schema_version": "0.6.9", "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "combined_sha256": common.digest(raw), "combined_metadata_sha256": common.digest(manifest),
        "records": len(frame), "features": len(frame.columns), "pairs": len(pairs),
        "min_observations": minimum, "missing_policy": "pairwise complete",
        "rank_method": "average ties after pairwise exclusion",
        "absolute_lower_bounds": {label: lower for lower, label in BANDS},
        "high_threshold": HIGH, "method_gap_threshold": GAP, "near_constant_mode_share": MODE_SHARE,
        "perfect_tolerance": PERFECT_TOL, "verification": verification,
        "report_sha256": {name: common.digest(payload) for name, payload in files.items()},
        **diagnostics(frame, pairs, minimum),
    }
    files[META] = (json.dumps(metadata, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    folder = data_dir / "features"
    if (folder / combined.CSV).read_bytes() != raw or (folder / combined.META).read_bytes() != manifest:
        raise ValueError("Inputs changed during analysis")
    publish_reports(data_dir / "analysis" if output is None else output, files)
    return pairs, metadata


def summary(pairs, meta):
    print(f"{meta['records']:,} rows | {meta['features']} features | {len(pairs):,} pairs | "
          f"minimum n = {meta['min_observations']}")
    print(f"Valid n {pairs.valid_count.min():,}-{pairs.valid_count.max():,} | "
          f"undefined {pairs.status.ne('defined').sum()} | high by either method {meta['flagged_pairs']} | "
          f"gap >= {GAP:.2f} for {meta['large_gap_pairs']}")
    for label in ("constant_features", "near_constant_features", "insufficient_features"):
        print(f"{label.replace('_', ' ').title()}: {', '.join(meta[label]) or 'none'}")
    for method in METHODS:
        valid = pairs.dropna(subset=[method])
        print(f"\n{method.title()} | high {valid[method].abs().ge(HIGH).sum()} | "
              f"perfect {len(meta['perfect_pairs'][method])}")
        for sign in (1, -1):
            subset = valid[valid[method] * sign > 0]
            if not subset.empty:
                row = subset.loc[subset[method].abs().idxmax()]
                print(f"{row[method]:+.6f}  {row.feature_a} / {row.feature_b}  n={row.valid_count}")


def preview(pairs, args):
    method = args.method or "pearson"
    column = "abs_" + method
    match = pairs[method].notna()
    if args.positive:
        match &= pairs[method] > 0
    if args.negative:
        match &= pairs[method] < 0
    if args.threshold is not None:
        match &= pairs[column] >= args.threshold
    if args.group:
        match &= (pairs.group_a == args.group) | (pairs.group_b == args.group)
    if args.feature:
        match &= (pairs.feature_a == args.feature) | (pairs.feature_b == args.feature)
    selected = pairs[match].sort_values(column, ascending=False, kind="stable")
    limit = args.top or (len(selected) if args.threshold is not None or args.feature else 10)
    print(f"Top {min(len(selected), limit)} of {len(selected):,} by absolute {method}")
    print(f"{'Feature A':<39} {'Feature B':<39} {'r':>9} {'n':>5}  Class")
    for row in selected.head(limit).itertuples():
        print(f"{row.feature_a:<39} {row.feature_b:<39} {getattr(row, method):+9.5f} "
              f"{row.valid_count:5}  {getattr(row, method + '_class')}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--min-observations", type=int, default=DEFAULT_MIN,
                        help="Minimum shared rows (default 30). Used alone, rebuilds reports.")
    parser.add_argument("--summary", action="store_true")
    parser.add_argument("--top", type=int)
    direction = parser.add_mutually_exclusive_group()
    direction.add_argument("--positive", action="store_true")
    direction.add_argument("--negative", action="store_true")
    parser.add_argument("--threshold", type=float, help="Minimum absolute coefficient for display")
    parser.add_argument("--group", choices=combined.GROUPS)
    parser.add_argument("--feature")
    parser.add_argument("--method", choices=METHODS)
    args = parser.parse_args(argv)
    if args.feature is not None and args.feature not in combined.DEFINITIONS:
        parser.error(f"Unknown feature {args.feature!r}")
    if args.top is not None and args.top < 1:
        parser.error("--top must be positive")
    if args.threshold is not None and not 0 <= args.threshold <= 1:
        parser.error("--threshold must be between 0 and 1")
    view = (args.top or args.positive or args.negative or args.threshold is not None
            or args.group or args.feature or args.method)
    try:
        if args.summary or view:
            _, _, frame = load_features(DATA)
            _, pairs = calculate(frame, combined.GROUPS, args.min_observations)
            if args.summary:
                summary(pairs, {"records": len(frame), "features": len(frame.columns),
                                "min_observations": args.min_observations,
                                **diagnostics(frame, pairs, args.min_observations)})
            if view:
                preview(pairs, args)
        else:
            pairs, meta = build(minimum=args.min_observations)
            summary(pairs, meta)
            print("\nSaved reports in data/analysis")
            print(json.dumps(meta["verification"], indent=2))
    except (ValueError, OSError, KeyError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
