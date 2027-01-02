"""Reconcile the versioned dataset against the frozen archive without writing files."""

import argparse
import csv
from pathlib import Path

from podium import ml_dataset as ml
from podium.validation.dataset import read_tables as read_tables, verify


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
