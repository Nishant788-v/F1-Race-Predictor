"""Audit pre-start dependencies. Only the five named analysis reports are writable."""

import argparse
import csv
import io
import json
import sys

import numpy as np
import pandas as pd

import build_combined_features as combined
from podium.features import common
import historical_replay as reference
import validate_feature_inputs as inputs
from analysis_common import publish_reports
from verify_combined_features import verify

DATA = combined.DATA
NAMES = combined.DEFINITIONS
TOLERANCE = 1e-12
SUMMARY = "leakage_audit_summary.json"
REPORTS = ["leakage_by_feature.csv", "leakage_by_group.csv", "leakage_by_season.csv",
           "leakage_test_results.csv"]
OUTCOMES = ["grid", "finish_position", "position_text", "points", "status", "laps", "finish_time"]
LIMIT = "Retrospective archive, no publication or correction times"


def hashes(folder):
    result = combined.checksums(folder)
    for name in (combined.CSV, combined.META):
        result[name] = common.digest((folder / "features" / name).read_bytes())
    return result


def load_archive(folder, before):
    errors = [f"{r.dataset}: {e}" for r in inputs.validate_inputs(folder) for e in r.errors]
    if errors:
        raise ValueError("\n".join(errors))
    verify(folder)
    source, digest = inputs.read_source(folder / inputs.SOURCE)
    _, meta = common.read_pair(folder / "features", combined)
    expected = {inputs.SOURCE.name: digest, combined.CSV: meta["csv_sha256"],
                combined.META: before[combined.META], **meta["input_sha256"],
                **meta["input_metadata_sha256"]}
    if (before != expected or digest != meta["source_sha256"]
            or meta["feature_groups"] != combined.GROUPS or meta["feature_names"] != NAMES):
        raise ValueError("Inconsistent combined metadata or checksums")
    # Read decimal text directly to avoid parser-dependent floating point rounding.
    saved = inputs.read_csv((folder / "features" / combined.CSV).read_bytes())
    inputs.check_schema(saved.columns, common.CONTEXT + NAMES)
    if not saved[common.CONTEXT].equals(source[common.CONTEXT]):
        raise ValueError("Combined context or order differs from history")
    values = saved[NAMES].mask(saved[NAMES].eq("")).astype(float).to_numpy()
    return source, values


def reconstruct(source):
    rows = source.to_dict("records")
    predictions = reference.replay(rows)
    if not predictions or any(set(p) != set(NAMES) for p in predictions.values()):
        raise ValueError("Features outside the independent pre-start specification")
    return np.array([[predictions[reference.identity(r)][name] for name in NAMES]
                     for r in rows], dtype=float)


def production(source):
    """Run the actual builders and one-to-one join without calling any file writers."""
    tables = {}
    for family, builder in combined.BUILDERS.items():
        table = builder.compute_features(source.copy())
        tables[family] = table.astype("string").fillna("").astype(str)
    result = combined.combine(source, tables)
    if not result[common.CONTEXT].equals(source[common.CONTEXT]):
        raise ValueError("Production row alignment changed")
    return result[NAMES].mask(result[NAMES].eq("")).astype(float).to_numpy()


def differences(expected, actual):
    if expected.shape != actual.shape or not expected.size:
        raise ValueError("Missing or unaligned comparison data")
    if np.isinf(expected).any() or np.isinf(actual).any():
        raise ValueError("Non-finite numeric value")
    blanks = np.isnan(expected) != np.isnan(actual)
    absolute = np.nan_to_num(np.abs(expected - actual), nan=0.0)
    return blanks, absolute, blanks | (absolute > TOLERANCE)


def compare(expected, actual):
    blanks, absolute, failed = differences(expected, actual)
    numerical = int(np.count_nonzero(absolute))
    missing = int(blanks.sum())
    return dict(records_checked=len(expected), values_checked=expected.size,
                missing_checks=int(np.isnan(expected).sum()),
                exact_matches=expected.size - numerical - missing,
                numeric_differences=numerical, missing_mismatches=missing,
                max_difference=float(absolute.max()), mismatches=int(failed.sum()),
                status="FAIL" if failed.any() else "PASS")


def change_results(frame, indices, future=False):
    """Rotate complete classifications including the winner, then force a retirement."""
    order = frame.loc[indices, "finish_position"].astype(int).sort_values().index
    if len(order) < 4:
        raise ValueError("A podium and another entrant are required")
    frame.loc[order, OUTCOMES] = np.roll(frame.loc[order, OUTCOMES].to_numpy(), 1, axis=0)
    # Give the last classified finisher an engine retirement.
    ranked = frame.loc[order, "finish_position"].astype(int).sort_values().index
    eligible = [i for i in ranked[3:] if frame.at[i, "position_text"].isdigit()
                and frame.at[i, "status"] not in common.RETIREMENTS]
    if not eligible:
        raise ValueError("No classified non-podium result for the DNF probe")
    frame.loc[eligible[-1], ["status", "position_text", "points", "laps", "finish_time"]] = [
        "Engine", "R", "0", str(max(1, int(frame.at[eligible[-1], "laps"]) - 1)), ""]
    if future:
        first = order[0]
        other = next(i for i in order if frame.at[i, "constructor_id"] != frame.at[first, "constructor_id"])
        fields = ["constructor_id", "constructor_name"]
        frame.loc[[first, other], fields] = frame.loc[[other, first], fields].to_numpy()
        frame.loc[order, "circuit_id"] = "audit_track"


def races(source):
    return list(source.groupby(["season", "round"], sort=False).indices.values())


def current_probe(source, indices):
    # Keep the complete archive to exercise the same code path as normal generation.
    changed = source.copy()
    change_results(changed, indices)
    return production(changed)[indices]


def future_cutoffs(source):
    """Return exclusive row offsets after early, middle, late and season-end races."""
    offsets = []
    for _, season in source.groupby("season", sort=False):
        ends = [int(g.index[-1]) + 1 for _, g in season.groupby("round", sort=False)]
        for end in sorted({ends[0], ends[len(ends) // 2], ends[max(0, len(ends) - 2)], ends[-1]}):
            if end < len(source):
                offsets.append(end)
    return offsets


def future_probe(source, end):
    changed = source.copy()
    for indices in races(source):
        if indices[0] >= end:
            change_results(changed, indices, future=True)
    return production(changed)[:end], production(source.iloc[:end].copy())


def teammate_probe(source):
    """Change the winner while holding the other McLaren driver's result fixed."""
    race = source[(source.season == "2025") & (source["round"] == "6")]
    if set(race[race.constructor_id == "mclaren"].driver_id) != {"norris", "piastri"}:
        raise ValueError("Expected 2025 Miami McLaren entries")
    partner = race[race.driver_id == "piastri"].index[0]
    rivals = race[race.constructor_id != "mclaren"]
    pair = [partner, rivals.finish_position.astype(int).idxmin()]
    changed = source.copy()
    changed.loc[pair, OUTCOMES] = source.loc[pair[::-1], OUTCOMES].to_numpy()
    return race.index, production(changed)[race.index]


def scenario():
    """Controlled history with a missed GP, a DNS, a transfer and returning circuits."""
    records = []
    for event in range(18):
        year = 2024 if event < 6 else 2025
        number = event + 1 if event < 6 else event - 5
        for pos, driver in enumerate("bcdefa" if event != 3 else "bcdef", 1):
            team = ("rrbbgg" if event < 6 else "brrbgg")["abcdef".index(driver)]
            status = "Finished"
            if driver == "a" and event in (0, 4):
                status = "Engine" if event == 0 else "Did not start"
            finished = status == "Finished"
            records.append(dict(
                season=str(year), round=str(number), race_date=f"{year}-03-{number:02}",
                race_name=f"Test GP {event}", circuit_id=("east", "west")[event % 2],
                driver_id=driver, driver_name=driver.upper(), constructor_id=team,
                constructor_name=team.upper(), car_number=str(ord(driver) - 96),
                grid=str(pos), finish_position=str(pos),
                position_text=str(pos) if finished else ("R" if event == 0 else "W"),
                status=status, laps="50" if finished else ("1" if event == 0 else "0"),
                finish_time=("1:30:00.000" if pos == 1 else f"+{pos}.000") if finished else "",
                points=str([25, 18, 15, 12, 10, 8][pos - 1]) if finished else "0"))
    original = pd.DataFrame(records).sort_values(["race_date", "driver_id"], ignore_index=True)
    changed = original.copy()
    mask = (changed.driver_id == "a") & (changed.race_name == "Test GP 1")
    changed.loc[mask, ["status", "position_text", "points", "laps", "finish_time"]] = [
        "Engine", "R", "0", "1", ""]
    return original, changed


def dependency_check():
    original, changed = scenario()
    before, after = production(original), production(changed)
    first, second = reconstruct(original), reconstruct(changed)
    result = compare(np.vstack([first, second]), np.vstack([before, after]))
    expected = differences(first, second)[2]
    actual = differences(before, after)[2]
    result["expected_changes"] = int(expected.sum())
    result["wrong_dependencies"] = int((actual != expected).sum())
    if not expected.any() or result["wrong_dependencies"]:
        result["status"] = "FAIL"
    return result


def positive_controls(source, saved):
    """Deliberate contamination confined to one disposable column per probe."""
    drivers = source.groupby("driver_id", sort=False)
    points = source.points.astype(float)
    baseline = saved[:, NAMES.index("avg_points_last_5")]
    candidates = {
        "current points": points,
        "next points": drivers.points.shift(-1).astype(float),
        "season mean": points.groupby([source.driver_id, source.season]).transform("mean"),
        "six appearances": points.groupby(source.driver_id).transform(
            lambda s: s.shift().rolling(6, min_periods=1).mean()),
        "other driver": pd.Series(baseline).groupby(source.race_date).shift(),
        "global standardization": (baseline - np.nanmean(baseline)) / np.nanstd(baseline),
        "future fill": pd.Series(baseline).groupby(source.driver_id).bfill(),
    }
    results = []
    for label, values in candidates.items():
        stats = compare(baseline, np.asarray(values))
        # A positive control succeeds only if the comparator rejects the bad column.
        detected = stats.pop("mismatches")
        stats.update(status="PASS" if detected else "FAIL", detected_cells=detected,
                     mismatches=int(not detected), limitation="Injected in memory, differences expected")
        results.append(dict(method=f"Detect {label}", **stats))
    return results


def partitions(source):
    """Assign whole races and verify disjoint identities and strict date boundaries."""
    if source.duplicated(common.KEY).any():
        raise ValueError("Duplicate identity in chronological split")
    plans = {"training": ["2022", "2023", "2024"], "validation": ["2025"], "evaluation": ["2026"]}
    if set(source.season) != {year for years in plans.values() for year in years}:
        raise ValueError("Review evaluation periods for this archive")
    result = {}
    last = ""
    for name, years in plans.items():
        part = source[source.season.isin(years)]
        if last >= part.race_date.min():
            raise ValueError("Overlapping evaluation dates")
        last = part.race_date.max()
        result[name] = dict(first=part.race_date.min(), last=last, records=len(part),
                            races=len(races(part)))
    return result


def mutation_checks(source, saved):
    events = races(source)
    current = np.empty_like(saved)
    for i, indices in enumerate(events, 1):
        current[indices] = current_probe(source, indices)
        if i % 10 == 0 or i == len(events):
            print(f"Current race {i}/{len(events)}", flush=True)
    rows = [dict(method="Current GP", **compare(saved, current))]
    indices, teammate = teammate_probe(source)
    rows.append(dict(method="Miami teammate", **compare(saved[indices], teammate)))
    # Count repeat comparisons separately from the unique replay cells.
    future_checks = np.zeros(len(source), dtype=int)
    future_failures = np.zeros_like(saved, dtype=int)
    for end in future_cutoffs(source):
        date = source.at[end - 1, "race_date"]
        changed, truncated = future_probe(source, end)
        for label, candidate in [("Change future", changed), ("Remove future", truncated)]:
            rows.append(dict(method=f"{label} after {date}", **compare(saved[:end], candidate)))
            future_checks[:end] += 1
            future_failures[:end] += differences(saved[:end], candidate)[2]
        print(f"Future after {date}", flush=True)
    return rows, current, future_checks, future_failures


def breakdown(source, reference_values, saved, current, future_checks, future_failures):
    def stats(rows, columns=slice(None)):
        replay = compare(reference_values[rows, columns], saved[rows, columns])
        mutated = compare(saved[rows, columns], current[rows, columns])
        future_errors = int(future_failures[rows, columns].sum())
        count = replay["values_checked"] // replay["records_checked"]
        if mutated["mismatches"] or future_errors:
            replay["status"] = "FAIL"
        return dict(method="Pre-start replay", **replay,
                    current_mutation_mismatches=mutated["mismatches"],
                    future_values_checked=int(future_checks[rows].sum()) * count,
                    future_mismatches=future_errors, limitation=LIMIT)

    features, groups = [], []
    for group, names in combined.GROUPS.items():
        indices = [NAMES.index(n) for n in names]
        groups.append(dict(group=group, features=len(names), **stats(slice(None), indices)))
        for name, index in zip(names, indices):
            features.append(dict(feature=name, group=group, **stats(slice(None), index)))
    seasons = [dict(season=year, **stats(idx)) for year, idx in source.groupby("season").indices.items()]
    drivers = {driver: stats(idx) for driver, idx in source.groupby("driver_id").indices.items()}
    return features, groups, seasons, drivers


def csv_bytes(rows):
    stream = io.StringIO()
    columns = list(dict.fromkeys(key for row in rows for key in row))
    writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def audit(folder=DATA):
    before = hashes(folder)
    source, saved = load_archive(folder, before)
    split = partitions(source)
    replay = reconstruct(source)
    checks = [
        dict(method="Checksums, schema and alignment", status="PASS", records_checked=len(source),
             values_checked=saved.size, mismatches=0),
        dict(method="Chronological partitions", status="PASS", records_checked=len(source), mismatches=0),
        dict(method="Independent pre-start replay", **compare(replay, saved)),
        dict(method="Production rebuild", **compare(saved, production(source))),
        dict(method="Historical dependency", **dependency_check()),
        *positive_controls(source, saved),
    ]
    for check in checks:
        print(f'{check["status"]:<12} {check["method"]}', flush=True)
    mutations, current, future_checks, future_failures = mutation_checks(source, saved)
    checks.extend(mutations)
    checks.extend([
        dict(method="Original availability", status="INCONCLUSIVE", limitation=LIMIT),
        dict(method="Future model preprocessing", status="NOT TESTED", limitation="No model or fitted transforms"),
    ])
    features, groups, seasons, drivers = breakdown(
        source, replay, saved, current, future_checks, future_failures)
    payload = {name: csv_bytes(rows) for name, rows in zip(
        REPORTS, [features, groups, seasons, checks], strict=True)}
    summary = dict(
        version="0.6.9-step-6", cutoff="Immediately before the Grand Prix starts",
        inputs_sha256=before, reports_sha256={k: common.digest(v) for k, v in payload.items()},
        absolute_tolerance=TOLERANCE, partitions=split, drivers=drivers, races=len(races(source)),
        features=len(NAMES), replay=compare(replay, saved), future_cutoffs=len(future_cutoffs(source)),
        future_values_checked=int(future_checks.sum()) * len(NAMES),
        future_mismatches=int(future_failures.sum()),
        current=compare(saved, current),
        executed_checks="FAIL" if any(r["status"] == "FAIL" for r in checks) else "PASS",
        limitations=[r for r in checks if r["status"] in ("INCONCLUSIVE", "NOT TESTED")])
    payload[SUMMARY] = (json.dumps(summary, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if hashes(folder) != before:
        raise ValueError("Audit inputs changed before publication")
    publish_reports(folder / "analysis", payload)
    return summary


def read_reports(folder=DATA):
    location = folder / "analysis"
    summary = json.loads((location / SUMMARY).read_bytes())
    if summary["inputs_sha256"] != hashes(folder):
        raise ValueError("Inputs changed since the audit. Run the full audit again.")
    reports = {}
    for name in REPORTS:
        raw = (location / name).read_bytes()
        if common.digest(raw) != summary["reports_sha256"][name]:
            raise ValueError(f"Report checksum mismatch for {name}")
        reports[name] = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
    return summary, reports


def table(rows, field):
    print(f"{field.title():<38} {'Rows':>6} {'Cells':>8} {'Blanks':>7} {'Replay':>7} {'Current':>8} {'Future':>7}  Status")
    for row in rows:
        print(f"{row[field]:<38} {row['records_checked']:>6} {row['values_checked']:>8} "
              f"{row['missing_checks']:>7} {row['mismatches']:>7} "
              f"{row['current_mutation_mismatches']:>8} {row['future_mismatches']:>7}  {row['status']}")
    print("Replay, Current and Future show mismatch counts.")


def show_summary(summary):
    result = summary["replay"]
    print(f"Executed checks  {summary['executed_checks']}  |  {summary['races']} GPs  |  "
          f"{summary['features']} features  |  {summary['future_cutoffs']} future cutoffs")
    print(f"Replay  {result['records_checked']:,} rows  |  {result['values_checked']:,} cells  |  "
          f"{result['missing_checks']:,} blanks  |  {result['mismatches']} mismatches")
    print(f"Exact  {result['exact_matches']:,}  |  numerical differences  "
          f"{result['numeric_differences']:,}  |  maximum  {result['max_difference']:.3g}")
    for row in summary["limitations"]:
        print(f"{row['status']:<13} {row['method']}  |  {row['limitation']}")


def main(argv=None, folder=DATA):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    for name in ("full", "summary", "by-feature", "by-group", "by-season", "failures"):
        mode.add_argument("--" + name, action="store_true")
    mode.add_argument("--driver", type=str.lower)
    mode.add_argument("--season", type=int)
    options = sys.argv[1:] if argv is None else argv
    args = parser.parse_args(options)
    if args.full or not options:
        summary = audit(folder)
        show_summary(summary)
    else:
        summary, reports = read_reports(folder)
        if args.summary:
            show_summary(summary)
        elif args.failures:
            problems = [r for r in reports[REPORTS[3]] if r["status"] != "PASS"]
            if not any(r["status"] == "FAIL" for r in problems):
                print("No failed checks.")
            for row in problems:
                print(f"{row['status']:<13} {row['method']}  {row['limitation'] or row['mismatches']}")
        elif args.driver is not None:
            if args.driver not in summary["drivers"]:
                raise ValueError(f"Unknown driver {args.driver!r}")
            table([dict(driver=args.driver, **summary["drivers"][args.driver])], "driver")
        elif args.by_feature:
            table(reports[REPORTS[0]], "feature")
        elif args.by_group:
            table(reports[REPORTS[1]], "group")
        else:
            rows = [r for r in reports[REPORTS[2]]
                    if args.season is None or r["season"] == str(args.season)]
            if not rows:
                raise ValueError(f"Unknown season {args.season}")
            table(rows, "season")
    return int(summary["executed_checks"] == "FAIL")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, csv.Error) as error:
        sys.exit(f"Audit blocked: {error}")
