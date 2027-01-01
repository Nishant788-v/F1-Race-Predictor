"""Reconcile the versioned dataset against the frozen archive without writing files."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import ml_dataset as ml


def read_tables(directory):
    if {p.name for p in directory.iterdir()} != ml.FILES:
        raise ValueError("Unexpected or incomplete artifact set")
    raw = (directory / "manifest.json").read_bytes()
    manifest = json.loads(raw)
    tables, hashes = {}, {}
    for name, columns in ml.HEADERS.items():
        payload = (directory / name).read_bytes()
        hashes[name] = ml.common.digest(payload)
        if manifest["artifact_sha256"][name] != hashes[name]:
            raise ValueError(f"Checksum mismatch for {name}")
        tables[name] = ml.read_csv(payload, columns, name)
    return tables, hashes, raw


def verify(directory=ml.OUTPUT, data=ml.DATA, snapshot=None):
    tables, hashes, raw = read_tables(directory)
    source = snapshot if snapshot is not None else ml.load(data)
    if ml.source_hashes(data) != source.hashes:
        raise ValueError("Source checksums changed during build")
    ordered = sorted(source.results, key=lambda k: (source.results[k]["race_date"], k[2]))
    keys = [k for k in ordered if source.quality[k]["decision"] == "include"]
    for name in ("features.csv", "context.csv", "targets.csv", "quality.csv"):
        expected = ordered if name == "quality.csv" else keys
        if [tuple(row[c] for c in ml.KEY) for row in tables[name]] != expected:
            raise ValueError(f"{name}: missing, duplicate, unexpected or unordered identity")
    if tables["quality.csv"] != [source.quality[k] for k in ordered]:
        raise ValueError("Inconsistent eligibility or quality flags")

    positives = Counter()
    for key, context, features, target in zip(keys, tables["context.csv"], tables["features.csv"],
                                              tables["targets.csv"], strict=True):
        result = source.results[key]
        if any(context[c] != result[c] for c in ml.CONTEXT):
            raise ValueError(f"Context mismatch at {key}")
        if any(features[c] != source.features[key][c] for c in ml.FEATURES):
            raise ValueError(f"Predictor mismatch at {key}")
        # Re-derive directly from validated official text. Never use a display rank.
        podium = result["position_text"] in {"1", "2", "3"}
        if podium and result["status"] != "Finished":
            raise ValueError(f"Review changed podium status at {key}")
        if target["podium"] != str(int(podium)):
            raise ValueError(f"Incorrect podium target at {key}")
        positives[key[:2]] += int(podium)

    if tables["events.csv"] != source.events:
        raise ValueError("Event metadata or partition mismatch")
    counts = Counter(k[:2] for k in keys)
    for event in tables["events.csv"]:
        key = event["season"], event["round"]
        year = int(event["race_date"][:4])
        partition = "train" if year < 2025 else "validation" if year == 2025 else "locked_evaluation"
        if event["partition"] != partition or int(event["included"]) != counts[key]:
            raise ValueError(f"Partition or row count mismatch at {key}")
        if positives[key] != 3:
            raise ValueError(f"Review podium coverage at {key}")
    expected = ml.manifest(source, hashes)
    if raw != ml.json_bytes(expected):
        raise ValueError("Manifest does not reconcile with archive and artifacts")
    return expected


def report(document):
    for name in ("archive", "eligible"):
        print(name, document[name]["total"])
    for split, stats in document["eligible"]["by_partition"].items():
        print(split, stats)
    print("Excluded", document["excluded"], "Quarantined", document["quarantined_events"])
    print("PASS  manifest SHA-256", ml.common.digest(ml.json_bytes(document)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ml.OUTPUT)
    try:
        report(verify(parser.parse_args().output_dir))
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as error:
        raise SystemExit(f"FAIL: {error}") from error
