"""V0.7.1 offline Grand Prix dataset contract. All historical inputs are read-only."""

import csv
import io
import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta, timezone

import analyze_missing_data as missing
import audit_data_leakage as audit
import build_combined_features as combined
import build_historical_dataset as history
from podium.features import common
import validate_feature_inputs as inputs
import verify_combined_features as check

from podium.snapshots import v071
from podium.snapshots.v071 import (
    COVERAGE, CUTOFF_MINUTES, EVIDENCE, LAPPED_R, MODE, PINS, REFERENCE, SPLITS, VERSION,
)

DATA = combined.DATA
OUTPUT = DATA / "ml" / f"v{VERSION}"
KEY = common.KEY
CONTEXT = common.CONTEXT
# Positive allowlist from the eight builders, never inferred from input headers.
# Pin the entire ordered contract independently to the reviewed metadata below.
FEATURES = list(combined.DEFINITIONS)
EVENT = history.CALENDAR_SCHEMA
HEADERS = {
    "context.csv": CONTEXT,
    "features.csv": KEY + FEATURES,
    "targets.csv": KEY + ["podium"],
    "events.csv": EVENT + ["event_index", "partition", "scheduled_start_utc", "cutoff_utc",
                           "availability_mode", "recorded", "included", "coverage"],
    "quality.csv": KEY + ["decision", "evidence", "status", "position_text", "flags",
                          "missing_cells", "missing_reasons"],
}
FILES = set(HEADERS) | {"manifest.json"}


def cutoff(scheduled_start):
    """Freeze the schedule known at issue time. Delays never move this boundary."""
    if scheduled_start is None:
        return None
    if scheduled_start.utcoffset() is None:
        raise ValueError("Scheduled start must be timezone-aware")
    return scheduled_start.astimezone(timezone.utc) - timedelta(minutes=CUTOFF_MINUTES)


class Quarantine(ValueError):
    """An entire GP is withheld from publication pending manual review."""


def classify(row):
    status, text, ordinal = (row[k] for k in ("status", "position_text", "finish_position"))
    numeric = re.fullmatch(r"[1-9][0-9]*", text)
    if not re.fullmatch(r"[1-9][0-9]*", ordinal) or (numeric and text != ordinal):
        raise Quarantine("inconsistent result ordinal")
    finished = status in {"Finished", "Lapped"} or re.fullmatch(r"\+(?:1 Lap|[2-9] Laps|[1-9]\d+ Laps)", status)
    if numeric and finished:
        return int(text in {"1", "2", "3"})
    if int(ordinal) <= 3:
        raise Quarantine("incompatible podium classification")
    if status in common.DNS and text == "W":
        return 0
    if status == "Disqualified" and (numeric or text == "D"):
        return 0
    if status in common.RETIREMENTS and (numeric or text in {"R", "N"}):
        return 0
    if status == "Not classified" and text == "N":
        return 0
    if status == "Lapped" and text == "R" and tuple(row[k] for k in KEY) in LAPPED_R:
        return 0
    raise Quarantine(f"unresolved classification {text!r} / {status!r}")


def eligibility(status, evidence):
    if evidence in {"withdrawn_by_cutoff", "dns_after_cutoff", "replaced_after_cutoff",
                    "dns_boundary_uncertain", "dns_grid_report", "dns_timing_unknown"}:
        if status not in common.DNS:
            raise Quarantine("withdrawal evidence conflicts with result")
        return "exclude" if evidence == "withdrawn_by_cutoff" else "include"
    if evidence == "replacement_after_cutoff":
        return "exclude"
    if evidence in {"replacement_by_cutoff", "recorded_only"}:
        return "include"
    raise Quarantine(f"unresolved eligibility evidence {evidence}")


def classify_event(rows, session="Grand Prix", completed=True):
    if session != "Grand Prix":
        raise Quarantine(f"out of scope session {session}")
    if not completed:
        raise Quarantine("cancelled or incomplete event")
    labels = {}
    for key, row in rows.items():
        try:
            labels[key] = classify(row)
        except Quarantine as error:
            raise Quarantine(f"{key}: {error}") from error
    positions = sorted(int(r["finish_position"]) for r in rows.values())
    if positions != list(range(1, len(rows) + 1)) or sum(labels.values()) != 3:
        raise Quarantine("incomplete field or missing unique P1/P2/P3")
    return labels


def walk_forward(events):
    """Yield expanding event-key prefixes and the next GP within training only."""
    prefix = []
    for event in events:
        if event["partition"] != SPLITS[event["season"]]:
            raise ValueError("Cross-partition event")
        if event["partition"] != "train":
            break
        key = (event["season"], event["round"])
        if prefix and tuple(map(int, key)) <= tuple(map(int, prefix[-1])):
            raise ValueError("Unordered training events")
        if event["season"] != v071.INITIAL:
            yield tuple(prefix), key
        prefix.append(key)


def source_hashes(data):
    paths = [*PINS, *(f"historical/seasons/{s}/race_calendar.csv" for s in SPLITS),
             *(f"analysis/{name}" for name in audit.REPORTS)]
    for builder in combined.BUILDERS.values():
        paths.extend([f"features/{builder.CSV}", f"features/{builder.META}"])
    return {name: common.digest((data / name).read_bytes()) for name in paths}


def read_csv(raw, columns, name):
    reader = csv.reader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
    if next(reader, None) != columns:
        raise ValueError(f"{name}: unexpected schema")
    rows = []
    for fields in reader:
        if len(fields) != len(columns):
            raise ValueError(f"{name}: malformed row {reader.line_num}")
        rows.append(dict(zip(columns, fields)))
    return rows


def join_calendar(data, results):
    calendar = {}
    previous = date.min
    for season in SPLITS:
        path = data / "historical" / "seasons" / season / "race_calendar.csv"
        for number, row in enumerate(read_csv(path.read_bytes(), EVENT, path), 1):
            day = date.fromisoformat(row["race_date"])
            event = (season, str(number))
            if ((row["season"], row["round"]) != event or day <= previous
                    or str(day.year) != season or "Grand Prix" not in row["race_name"]
                    or "sprint" in row["race_name"].lower()):
                raise ValueError(f"Invalid Grand Prix calendar at {event}")
            calendar[event] = row
            previous = day
    groups = defaultdict(dict)
    for key, row in results.items():
        event = key[:2]
        if event not in calendar or any(row[c] != calendar[event][c] for c in EVENT):
            raise ValueError(f"Calendar mismatch at {key}")
        groups[event][key] = row
    if calendar.keys() != groups.keys():
        raise Quarantine(f"Missing results for {calendar.keys() - groups.keys()}")
    return calendar, groups


def validate_features(raw, results):
    header, features = check.index_csv(raw, "features")
    if header != CONTEXT + FEATURES:
        raise ValueError("Unexpected predictor schema")
    check.check_context("features", results, features)
    blanks = {}
    for key, row in features.items():
        blanks[key] = [c for c in FEATURES if row[c] == ""]
        for c in FEATURES:
            if row[c] and not math.isfinite(float(row[c])):
                raise ValueError(f"Non-finite {c} at {key}")
    return features, blanks


@dataclass
class Snapshot:
    hashes: dict
    results: dict
    features: dict
    calendar: dict
    labels: dict
    blanks: dict
    causes: dict
    quality: dict
    events: list

    @property
    def included(self):
        return [k for k, row in self.quality.items() if row["decision"] == "include"]


def review(calendar, groups, blanks, reasons):
    quality, events = {}, []
    for index, (event, race) in enumerate(calendar.items(), 1):
        rows = groups[event]
        expected = 19 if event in COVERAGE else v071.FIELD_SIZE[event[0]]
        if len(rows) != expected:
            raise Quarantine(f"Unexpected coverage at {event}: {len(rows)}")
        included = 0
        for key in sorted(rows):
            row = rows[key]
            status = row["status"]
            evidence = EVIDENCE.get(key, "dns_timing_unknown" if status in common.DNS else "recorded_only")
            decision = eligibility(status, evidence)
            included += decision == "include"
            flags = []
            if status == "Lapped" and row["position_text"] == "R":
                flags.append("lapped_with_R")
            if int(row["grid"]) > len(rows):
                flags.append("grid_outside_recorded_field")
            quality[key] = dict(zip(KEY, key), decision=decision, evidence=evidence,
                                status=status, position_text=row["position_text"], flags="|".join(flags),
                                missing_cells=str(len(blanks[key])), missing_reasons=reasons[key])
        events.append(dict(race, event_index=str(index), partition=SPLITS[event[0]],
                           scheduled_start_utc="", cutoff_utc="", availability_mode=MODE,
                           recorded=str(len(rows)), included=str(included),
                           coverage=COVERAGE.get(event, "roster_unverified")))
    if EVIDENCE.keys() - quality.keys():
        raise ValueError("Unmatched roster evidence")
    return quality, events


def validate_sources(data, hashes):
    for path, expected in PINS.items():
        if hashes[path] != expected:
            raise ValueError(f"Unreviewed source checksum change in {path}")
    meta = json.loads((data / "features" / combined.META).read_bytes())
    if (meta["feature_names"] != FEATURES or meta["feature_groups"] != combined.GROUPS
            or meta["feature_schema_version"] != combined.VERSION
            or meta["primary_key"] != KEY or meta["context_columns"] != CONTEXT):
        raise ValueError("Feature allowlist or identity contract changed")
    summary, _ = audit.read_reports(data)
    if (summary["executed_checks"] != "PASS" or summary["replay"]["mismatches"]
            or summary["current"]["mismatches"] or summary["future_mismatches"]):
        raise ValueError("Leakage checks did not pass")
    report = check.verify(data)
    for field, value in v071.ARCHIVE.items():
        if report[field] != value:
            raise ValueError(f"{field}: expected {value}, observed {report[field]}")
    for result in inputs.validate_inputs(data):
        if result.errors:
            raise ValueError(f"{result.dataset}: {result.errors}")


def load(data=DATA):
    hashes = source_hashes(data)
    columns, results = check.index_csv((data / inputs.SOURCE).read_bytes(), "results")
    if columns != history.SCHEMA:
        raise ValueError("Unexpected historical schema")
    features, blanks = validate_features((data / "features" / combined.CSV).read_bytes(), results)
    calendar, groups = join_calendar(data, results)
    labels = {}
    for event, rows in groups.items():
        try:
            labels.update(classify_event(rows))
        except Quarantine as error:
            raise Quarantine(f"Quarantine GP {event}: {error}") from error
    validate_sources(data, hashes)
    frame, _ = inputs.read_source(data / inputs.SOURCE)
    causes, reasons = missing.classify(frame, blanks)
    if any("unexpected" in counts for counts in causes.values()):
        raise ValueError("Unexplained missing values")
    quality, events = review(calendar, groups, blanks, reasons)
    snapshot = Snapshot(hashes, results, features, calendar, labels, blanks, causes, quality, events)
    for season, reference in REFERENCE.items():
        stats = counts(snapshot, [k for k in results if k[0] == season])
        actual = tuple(stats[c] for c in ("events", "rows", "positive", "negative", "missing"))
        if actual != reference:
            raise ValueError(f"{season}: expected {reference}, observed {actual}")
    return snapshot


def counts(snapshot, keys):
    positive = sum(snapshot.labels[k] for k in keys)
    return dict(events=len({k[:2] for k in keys}), rows=len(keys), positive=positive,
                negative=len(keys) - positive, cells=len(keys) * len(FEATURES),
                missing=sum(len(snapshot.blanks[k]) for k in keys),
                incomplete_rows=sum(bool(snapshot.blanks[k]) for k in keys))


def population(snapshot, keys):
    blanks = Counter(name for k in keys for name in snapshot.blanks[k])
    return {
        "total": counts(snapshot, keys),
        "drivers": len({k[2] for k in keys}),
        "constructors": len({snapshot.results[k]["constructor_id"] for k in keys}),
        "circuits": len({snapshot.results[k]["circuit_id"] for k in keys}),
        "by_season": {s: counts(snapshot, [k for k in keys if k[0] == s]) for s in SPLITS},
        "by_partition": {p: counts(snapshot, [k for k in keys if SPLITS[k[0]] == p])
                         for p in sorted(set(SPLITS.values()))},
        "without_19_driver_events": counts(snapshot, [k for k in keys if k[:2] not in COVERAGE]),
        "missing_by_feature": {name: blanks[name] for name in FEATURES},
        "missing_by_family": {f: sum(blanks[c] for c in names) for f, names in combined.GROUPS.items()},
    }


def manifest(snapshot, hashes):
    included = snapshot.included
    excluded = [k for k, row in snapshot.quality.items() if row["decision"] == "exclude"]
    return {
        "dataset_version": VERSION, "builder_version": VERSION, "feature_schema_version": combined.VERSION,
        "availability_mode": MODE, "cutoff_minutes_before_scheduled_start_utc": CUTOFF_MINUTES,
        "delays": "freeze scheduled start at issue",
        "time_evidence": "date only; entry lists, publication and correction times incomplete",
        "eligibility": "Recorded GP results with reviewed cutoff exceptions. Unknown DNS timing retained.",
        "target": "podium = 1 for official numeric P1/P2/P3 with finished or lapped status, else 0 for resolved outcomes",
        "status_policy": {
            "classified": ["Finished", "Lapped", "+N Lap(s)"],
            "non_finish": sorted(common.RETIREMENTS),
            "other_negatives": ["Did not start", "Withdrew", "Disqualified", "Not classified"],
            "unresolved": "quarantine entire GP and block publication",
        },
        "key": KEY, "context": CONTEXT, "predictors": FEATURES, "feature_groups": combined.GROUPS,
        "schemas": HEADERS, "source_sha256": snapshot.hashes, "artifact_sha256": hashes,
        "partitions": SPLITS, "walk_forward_training_folds": len(list(walk_forward(snapshot.events))),
        "archive": population(snapshot, list(snapshot.results)), "eligible": population(snapshot, included),
        "archive_missing_reasons_by_feature": snapshot.causes,
        "evidence_counts": Counter(row["evidence"] for row in snapshot.quality.values()),
        "without_uncertain_dns": counts(snapshot, [
            k for k in included if snapshot.quality[k]["evidence"] not in
            {"dns_boundary_uncertain", "dns_timing_unknown", "dns_grid_report"}
        ]),
        "excluded": [dict(zip(KEY, k), reason=snapshot.quality[k]["evidence"]) for k in excluded],
        "quarantined_events": [],  # Any unresolved event blocks the entire release.
        "flags": Counter(row["flags"] for row in snapshot.quality.values() if row["flags"]),
    }


def json_bytes(document):
    return (json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode()
