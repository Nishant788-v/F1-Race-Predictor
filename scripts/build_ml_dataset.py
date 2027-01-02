"""Prepare and verify all V0.7.1 artifacts offline before replacing any previous set."""

import argparse
import csv
import shutil
from pathlib import Path
from uuid import uuid4

from podium import ml_dataset as ml
import verify_ml_dataset as verifier


def write_tables(stage, snapshot):
    keys = snapshot.included
    tables = {
        "context.csv": (snapshot.results[k] for k in keys),
        "features.csv": (snapshot.features[k] for k in keys),
        "targets.csv": (dict(zip(ml.KEY, k), podium=snapshot.labels[k]) for k in keys),
        "events.csv": snapshot.events,
        "quality.csv": snapshot.quality.values(),
    }
    hashes = {}
    for name, rows in tables.items():
        path = stage / name
        with path.open("x", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            columns = ml.HEADERS[name]
            writer.writerow(columns)
            writer.writerows([row[c] for c in columns] for row in rows)
        hashes[name] = ml.common.digest(path.read_bytes())
    (stage / "manifest.json").write_bytes(ml.json_bytes(ml.manifest(snapshot, hashes)))


def check_destination(output, data):
    if output.is_symlink() or output.resolve() == data.resolve():
        raise ValueError("Unsafe output path")
    resolved = output.resolve()
    if resolved.is_relative_to(data.resolve()) and resolved != (data / "ml" / f"v{ml.VERSION}").resolve():
        raise ValueError("Only the versioned dataset may be written under data")
    backup = output.with_name(f".{output.name}.backup")
    if backup.exists() or backup.is_symlink():
        raise ValueError(f"Review pending backup {backup} before rebuilding")
    if output.exists() and any(output.iterdir()):
        paths = list(output.iterdir())
        if ({p.name for p in paths} != ml.FILES or any(p.is_symlink() or not p.is_file() for p in paths)):
            raise ValueError("Refusing to replace unrelated files or incomplete dataset")
        # Reject a directory that merely shares our filenames.
        verifier.read_tables(output)


def build(output=ml.OUTPUT, data=ml.DATA):
    output = output.absolute()
    check_destination(output, data)
    source = ml.load(data)
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = output.with_name(f".{output.name}.{uuid4().hex}.stage")
    stage.mkdir()
    try:
        write_tables(stage, source)
        document = verifier.verify(stage, data, source)
        check_destination(output, data)
        ml.history._publish_staged_directory(stage, output)
        return document
    finally:
        if stage.exists():
            shutil.rmtree(stage)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ml.OUTPUT)
    try:
        verifier.report(build(parser.parse_args().output_dir))
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as error:
        raise SystemExit(f"FAIL: {error}") from error
