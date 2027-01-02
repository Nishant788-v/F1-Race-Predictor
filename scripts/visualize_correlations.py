"""Render PodiumPredict reports from verified Step 4 files, without recalculating them."""

import argparse
import csv
import io
import json
import math
import statistics
from dataclasses import dataclass
from itertools import accumulate, combinations, combinations_with_replacement
from pathlib import Path

import numpy as np

import build_combined_features as combined
from podium.features import common
from analysis_common import publish_reports
from verify_feature_correlations import verify_saved

DATA = combined.DATA
OUTPUT = DATA / "visualizations"
META = "visualization_metadata.json"
METHODS = ("pearson", "spearman")
GROUPS = combined.GROUPS
GROUP_LABELS = ["Driver form", "Constructor strength", "Circuit performance", "Reliability",
                "Grid performance", "Racecraft", "Teammate comparison", "Consistency"]
SHORT = ["Driver", "Team", "Circuit", "Reliability", "Grid", "Racecraft", "Teammate", "Consistency"]
NAMES = combined.DEFINITIONS
EDGES = [0, *accumulate(map(len, GROUPS.values()))]
OWNER = [i for i, fields in enumerate(GROUPS.values()) for _ in fields]
# Ordered exactly like the eight builder schemas. The exported key includes the raw IDs.
LABELS = [
    "Driver points · 5", "Driver finish · 5", "Wins · 5", "Podiums · 5", "Driver races · 5",
    "Team points · 5", "Team finish · 5", "Team wins · 5", "Team podiums · 5", "Team DNF rate · 5",
    "Team races · 5",
    "Track finish", "Track points", "Track wins", "Track podiums", "Track races", "Track places gained",
    "Team track points", "Team track finish", "Team track wins", "Team track podiums", "Team track races",
    "DNF rate · 5", "DNF rate · 10", "Finish rate · 10", "Finish streak", "Starts since DNF",
    "Mechanical DNF rate", "Incident DNF rate", "Team mechanical rate · 10", "Prior starts",
    "Mean grid · 5", "Mean grid · 10", "Best grid · 5", "Grid SD · 10", "Front row rate · 10",
    "Top 5 grid rate · 10", "Top 10 grid rate · 10", "Pole starts · 10", "Valid grids · 10",
    "Places gained · 5", "Places gained · 10", "Median gain · 10", "Gain rate · 10",
    "Loss rate · 10", "Hold rate · 10", "Best recovery · 10", "Worst change · 10",
    "Change SD · 10", "Valid changes · 10",
    "Teammate win rate · 10", "Finish gap · 10", "Points gap · 10", "Grid win rate · 10",
    "Grid gap · 10", "Points share · 10", "Finish pairs · 10", "Grid pairs · 10",
    "Finish SD · 5", "Finish SD · 10", "Points SD · 5", "Points SD · 10", "Median finish · 10",
    "Best finish · 10", "Worst finish · 10", "Finish range · 10", "Mean abs. deviation · 10",
    "Valid finishes · 10",
]
SIGNED = ["#54acff", "#39669d", "#262b34", "#a94448", "#ff6556"]
SEQUENTIAL = ["#151d29", "#1d4559", "#197b87", "#4ec2bd", "#c0f6db"]
MISSING = "#ffcc57"
LIMITS = (-1, 1)


@dataclass
class Reports:
    records: int
    minimum: int
    threshold: float
    matrices: dict
    groups: dict
    pairs: list
    high: list
    undefined: list
    hashes: dict
    bands: dict


def records(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8")), strict=True))


def read_matrix(raw, counts=False):
    reader = csv.reader(io.StringIO(raw.decode("utf-8")), strict=True)
    if next(reader, []) != ["feature", *NAMES]:
        raise ValueError("Unexpected feature order")
    rows = list(reader)
    if [row[0] for row in rows] != NAMES:
        raise ValueError("Unexpected matrix rows")
    parse = int if counts else lambda value: float(value) if value else math.nan
    matrix = np.array([[parse(v) for v in row[1:]] for row in rows])
    if matrix.shape != (len(NAMES), len(NAMES)) or not np.array_equal(matrix, matrix.T, equal_nan=True):
        raise ValueError("Matrix dimensions or symmetry mismatch")
    if not counts and np.any(np.abs(matrix) > 1):
        raise ValueError("Correlation outside [-1, 1]")
    return matrix


def group_matrices(rows, pairs):
    """Audit each reported mean against unique, defined pairs before mirroring it."""
    keys = list(GROUPS)
    grouped = {(a, b): [] for a, b in combinations_with_replacement(keys, 2)}
    for pair in pairs:
        grouped[pair["group_a"], pair["group_b"]].append(pair)
    result = {m: np.full((len(keys), len(keys)), np.nan) for m in METHODS}
    for row in rows:
        a, b = row["group_a"], row["group_b"]
        bucket = grouped.pop((a, b))
        valid = [p for p in bucket if p["status"] == "defined"]
        if len(bucket) != int(row["pairs"]) or len(bucket) - len(valid) != int(row["undefined"]):
            raise ValueError("Group totals disagree")
        for m in METHODS:
            value = row[m + "_mean_abs"]
            if not valid and not value:
                continue
            mean = statistics.fmean(abs(float(p[m])) for p in valid)
            if not math.isclose(float(value), mean, abs_tol=1e-12, rel_tol=0):
                raise ValueError(f"Incorrect group mean for {a}, {b}")
            i, j = keys.index(a), keys.index(b)
            result[m][i, j] = result[m][j, i] = float(value)
    if grouped:
        raise ValueError("Missing group combinations")
    return result


def load_reports(data_dir=DATA):
    folder = data_dir / "analysis"
    raw = (folder / "correlation_metadata.json").read_bytes()
    meta = json.loads(raw)
    checksums = meta["report_sha256"]
    files = {}
    for name, checksum in checksums.items():
        files[name] = (folder / name).read_bytes()
        if common.digest(files[name]) != checksum:
            raise ValueError(f"Checksum mismatch for {name}")
    matrices = {m: read_matrix(files[m + "_correlation_matrix.csv"]) for m in METHODS}
    matrices["counts"] = read_matrix(files["correlation_observation_counts.csv"], True)
    pairs = records(files["feature_correlation_pairs.csv"])
    high = records(files["highly_correlated_features.csv"])
    undefined = records(files["undefined_correlation_pairs.csv"])
    size = len(NAMES)
    if len(set(LABELS)) != size or len(LABELS) != size or size != meta["features"]:
        raise ValueError("Invalid label mapping")
    if len(pairs) != math.comb(size, 2) or len(pairs) != meta["pairs"]:
        raise ValueError("Incorrect pair count")
    for (i, j), pair in zip(combinations(range(size), 2), pairs, strict=True):
        if (pair["feature_a"], pair["feature_b"]) != (NAMES[i], NAMES[j]):
            raise ValueError("Unexpected or duplicate pair")
        if int(pair["valid_count"]) + int(pair["missing_count"]) != meta["records"]:
            raise ValueError("Observation count mismatch")
    if (high != [p for p in pairs if any(p[m] and abs(float(p[m])) >= meta["high_threshold"]
                                         for m in METHODS)] or len(high) != meta["flagged_pairs"]
            or undefined != [p for p in pairs if p["status"] != "defined"]):
        raise ValueError("Incorrect flagged or undefined subset")
    groups = group_matrices(records(files["feature_group_correlations.csv"]), pairs)
    # Independently verify the entire saved set against the original combined rows.
    audit = verify_saved(data_dir)
    if audit["undefined_pairs"] != len(undefined) or meta["records"] != len(
            records((data_dir / "features" / combined.CSV).read_bytes())):
        raise ValueError("Record or undefined pair count mismatch")
    hashes = {**checksums, "correlation_metadata.json": common.digest(raw)}
    return Reports(meta["records"], meta["min_observations"], meta["high_threshold"],
                   matrices, groups, pairs, high, undefined, hashes, meta["absolute_lower_bounds"])


def rank_pairs(pairs, direction, method="pearson"):
    sign = {"positive": 1, "negative": -1, "absolute": 0}[direction]
    valid = [p for p in pairs if p[method] and (not sign or sign * float(p[method]) > 0)]
    return sorted(valid, key=lambda p: -abs(float(p[method])))[:15 if sign else 20]


def label_key():
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["index", "group", "label", "feature"])
    for i, name in enumerate(NAMES):
        writer.writerow([i + 1, GROUP_LABELS[OWNER[i]], LABELS[i], name])
    return output.getvalue().encode()


def publish(reports, files, output=OUTPUT):
    """For partial builds keep only hashes for verified siblings from the same source."""
    old = output / META
    hashes = {}
    if old.exists():
        previous = json.loads(old.read_bytes())
        if previous["source_sha256"] == reports.hashes:
            for name, checksum in previous["output_sha256"].items():
                path = output / name
                if path.is_file() and common.digest(path.read_bytes()) == checksum:
                    hashes[name] = checksum
    hashes.update({name: common.digest(raw) for name, raw in files.items()})
    meta = {"schema_version": "0.6.9", "source_sha256": reports.hashes, "output_sha256": hashes,
            "features": len(NAMES), "group_boundaries": EDGES, "records": reports.records,
            "pairs": len(reports.pairs), "flagged": len(reports.high), "undefined": len(reports.undefined),
            "minimum": reports.minimum, "threshold": reports.threshold, "signed_scale": LIMITS,
            "group_scale": [0, 1], "ranking_method": "pearson"}
    files[META] = (json.dumps(meta, indent=2, sort_keys=True) + "\n").encode()
    publish_reports(output, files)


def explorer(reports):
    """Inline the full-precision tables. JSON null represents an undefined coefficient."""
    data = {
        "names": NAMES, "labels": LABELS, "groups": GROUP_LABELS, "owner": OWNER,
        "records": reports.records, "palette": SIGNED, "missing": MISSING,
        "bands": sorted(reports.bands.items(), key=lambda item: -item[1]),
        "minimum": reports.minimum,
        **{key: np.where(np.isfinite(table), table, None).tolist()
           for key, table in reports.matrices.items()},
    }
    payload = json.dumps(data, separators=(",", ":"), allow_nan=False).replace("<", r"\u003c")
    template = Path(__file__).with_name("correlation_explorer.html").read_text(encoding="utf-8")
    return template.replace("<!--DATA-->", payload).encode()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    options = ("pearson", "spearman", "groups", "top", "redundancy", "coverage", "interactive", "all")
    for option in options:
        parser.add_argument("--" + option, action="store_true")
    args = parser.parse_args(argv)
    selected = {key for key in options if getattr(args, key)}
    if not selected or "all" in selected:
        selected = set(options) - {"all"}
    try:
        reports = load_reports()
        print(f"Verified {len(NAMES)} features, {len(reports.pairs):,} pairs, "
              f"{len(reports.high)} flagged, {len(reports.undefined)} undefined")
        files = {"feature_labels.csv": label_key()}
        if "interactive" in selected:
            files["correlation_explorer.html"] = explorer(reports)
        if selected - {"interactive"}:
            from correlation_charts import render
            files.update(render(reports, selected))
        publish(reports, files)
        for name in files:
            print(f"  {name:<43} {len(files[name]):>9,} bytes")
    except (OSError, ValueError, csv.Error, KeyError, ImportError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
