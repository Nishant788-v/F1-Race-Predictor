"""Check saved or staged correlations independently with only the standard library."""

import csv
import hashlib
import io
import json
import math
import statistics
from collections import Counter
from itertools import combinations_with_replacement
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
TOLERANCE = 1e-12


def ranks(values):
    """Rank from one, giving all occurrences the midpoint of their rank interval."""
    positions = {}
    start = 1
    for value, count in sorted(Counter(values).items()):
        positions[value] = start + (count - 1) / 2
        start += count
    return [positions[value] for value in values]


def reader(raw):
    return csv.DictReader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)


def matrix(raw, names):
    rows = reader(raw)
    if rows.fieldnames != ["feature", *names]:
        raise ValueError("Incorrect matrix header")
    values = list(rows)
    if [row["feature"] for row in values] != names:
        raise ValueError("Incorrect matrix rows")
    return {row["feature"]: row for row in values}


def verify(raw, files, groups, minimum):
    owner = {name: group for group, fields in groups.items() for name in fields}
    names = list(owner)
    source = reader(raw)
    if source.fieldnames[8:] != names:
        raise ValueError("Combined feature order mismatch")
    rows = list(source)
    columns = {name: [float(row[name]) if row[name] else None for row in rows] for name in names}
    counts = matrix(files["correlation_observation_counts.csv"], names)
    matrices = {method: matrix(files[f"{method}_correlation_matrix.csv"], names)
                for method in ("pearson", "spearman")}
    pairs = {}
    for row in reader(files["feature_correlation_pairs.csv"]):
        key = row["feature_a"], row["feature_b"]
        if key in pairs or key[::-1] in pairs or key[0] == key[1]:
            raise ValueError(f"Duplicate or diagonal pair {key}")
        pairs[key] = row

    errors = dict.fromkeys(matrices, 0.0)
    mismatches = undefined = examined = 0
    for a, b in combinations_with_replacement(names, 2):
        x, y = [], []
        for left, right in zip(columns[a], columns[b]):
            if left is not None and right is not None:
                x.append(left)
                y.append(right)
        n = len(x)
        if counts[a][b] != str(n) or counts[b][a] != str(n):
            raise ValueError(f"Count mismatch for {a}, {b}")
        status = "defined"
        if n < minimum:
            status = "insufficient"
        elif min(x) == max(x) or min(y) == max(y):
            status = "constant"
        pair = None
        if a != b:
            examined += 1
            undefined += status != "defined"
            pair = pairs.get((a, b))
            if (not pair or pair["group_a"] != owner[a] or pair["group_b"] != owner[b]
                    or int(pair["valid_count"]) != n or int(pair["missing_count"]) != len(rows) - n
                    or pair["status"] != status):
                raise ValueError(f"Pair metadata mismatch for {a}, {b}")
        for method, table in matrices.items():
            text = table[a][b]
            if text != table[b][a] or (pair and pair[method] != text):
                raise ValueError(f"Asymmetric matrix or pair mismatch for {method} {a}, {b}")
            if status != "defined":
                mismatches += text != "" or bool(pair and pair["abs_" + method])
                continue
            if a == b:
                expected = 1.0
            elif method == "pearson":
                expected = statistics.correlation(x, y)
            else:
                expected = statistics.correlation(ranks(x), ranks(y))
            value = float(text)
            if not -1 <= value <= 1 or (pair and float(pair["abs_" + method]) != abs(value)):
                raise ValueError(f"Invalid coefficient for {method} {a}, {b}")
            error = abs(value - expected)
            errors[method] = max(errors[method], error)
            mismatches += error > TOLERANCE
    if examined != len(pairs) or mismatches:
        raise ValueError(f"{mismatches} coefficient mismatches, {len(pairs)} pairs vs {examined} expected")
    return {"features": len(names), "pairs_checked": examined, "coefficients_checked": 2 * examined,
            "undefined_pairs": undefined, "mismatches": mismatches,
            "max_absolute_error": errors, "absolute_tolerance": TOLERANCE}


def verify_saved(data_dir=DATA):
    folder = data_dir / "analysis"
    meta = json.loads((folder / "correlation_metadata.json").read_bytes())
    raw = (data_dir / "features/combined_features.csv").read_bytes()
    if hashlib.sha256(raw).hexdigest() != meta["combined_sha256"]:
        raise ValueError("Source checksum mismatch")
    files = {}
    for name, checksum in meta["report_sha256"].items():
        files[name] = (folder / name).read_bytes()
        if hashlib.sha256(files[name]).hexdigest() != checksum:
            raise ValueError(f"Checksum mismatch for {name}")
    manifest = (data_dir / "features/combined_metadata.json").read_bytes()
    if hashlib.sha256(manifest).hexdigest() != meta["combined_metadata_sha256"]:
        raise ValueError("Combined metadata checksum mismatch")
    result = verify(raw, files, json.loads(manifest)["feature_groups"], meta["min_observations"])
    # Different Python versions can differ in the final floating-point bits.
    for field in ("pairs_checked", "coefficients_checked", "features", "undefined_pairs", "mismatches"):
        if result[field] != meta["verification"][field]:
            raise ValueError(f"Verification metadata mismatch for {field}")
    return result


if __name__ == "__main__":
    print(json.dumps(verify_saved(), indent=2))
