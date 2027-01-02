"""V0.7.4 offline experiment. Reproduce the complete development freeze before validation."""

import argparse
import csv
import io
import json
import platform
from importlib.metadata import version
from pathlib import Path

import xgboost
from threadpoolctl import threadpool_limits

from podium import ml_dataset as ml
from podium.evaluation import baseline_engine as engine, baseline_metrics as metrics
from podium.evaluation import grid_diagnostic, held_out, robustness
from podium.features.common import digest
from podium.snapshots import v071, v074

OUTPUT = held_out.BUILD / "calibration-v0.7.4"
SCRIPTS = Path(__file__).resolve().parent


def conditions():
    code = [Path(__file__).resolve(), *(SCRIPTS / "podium").rglob("*.py")]
    packages = {k: version(k) for k in ("numpy", "scipy", "pandas", "scikit-learn", "threadpoolctl")}
    # The xgboost-cpu distribution on Linux exposes the same Python module.
    packages["xgboost"] = xgboost.__version__
    return dict(policy=v074.POLICY, dataset=v071.MANIFEST, inputs=v074.PINS,
                draws=metrics.DRAWS, seed=metrics.SEED, python=platform.python_version(),
                packages=packages,
                sources={p.relative_to(SCRIPTS).as_posix(): digest(p.read_bytes()) for p in code})


def table(rows):
    stream = io.StringIO()
    keys = list(dict.fromkeys(k for row in rows for k in row))
    writer = csv.DictWriter(stream, keys, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


def missing_counts(races):
    allowed = {r.key for r in races}
    with (ml.OUTPUT / "features.csv").open(encoding="utf8", newline="") as stream:
        return {(key, r["driver_id"]): sum(not r[c] for c in ml.FEATURES)
                for r in csv.DictReader(stream)
                if (key := f"{r['season']}-{int(r['round']):02}") in allowed}


def experiment(validation=False, banks=None, freeze=None):
    races, _ = engine.load_races(validation)
    saved, folds, banks, selected = held_out.replay(
        races, validation, banks, freeze["selected"] if validation else None)
    # Join the result-derived diagnostic only after closing the historical ledger.
    grid, quality = grid_diagnostic.replay(races, validation)
    missing = missing_counts(races)
    for fold in folds:
        key = fold["test"]
        race = next(r for r in races if r.key == key)
        audit = fold["calibration"]["logistic"]
        for row in saved[key]:
            driver = row["driver"]
            row.update(grid[key][driver], missing=missing[key, driver],
                       adjustable=audit["adjusted"], uncertain_event=bool(race.uncertain),
                       ready=audit["races"] >= v074.MIN_RACES)
    first = next(iter(saved.values()))[0]
    models = ["equal", "driver_5", "constructor_5",
              *(k for k in first if k.startswith((*v074.FAMILIES, "grid_")))]
    report, per_race, rows = robustness.evaluate(races, saved, models)
    if not validation:
        freeze = dict(selected=selected, retained=robustness.promote(report),
                      conditions=conditions())
    files = {"folds.json": ml.json_bytes(folds), "frozen.json": ml.json_bytes(freeze),
             "metrics.json": ml.json_bytes(report), "grid_quality.json": ml.json_bytes(quality),
             "observations.csv": table(rows), "per_race.csv": table(per_race)}
    files["manifest.json"] = ml.json_bytes({k: digest(v) for k, v in files.items()})
    return files, banks, freeze


def verify(folder, expected=None):
    files = {p.name: p.read_bytes() for p in folder.iterdir()}
    manifest = json.loads(files["manifest.json"])
    if (manifest != {k: digest(v) for k, v in files.items() if k != "manifest.json"}
            or expected is not None and files != expected):
        raise ValueError(f"Experiment or freeze changed in {folder}")
    return files


def publish(folder, files):
    if folder.exists():
        verify(folder, files)
        return
    folder.mkdir(parents=True)
    for name, raw in files.items():
        (folder / name).write_bytes(raw)
    verify(folder, files)


def run(validation=False, output=OUTPUT):
    with threadpool_limits(limits=1):
        files, banks, freeze = experiment()
        if validation:
            verify(output / "development", files)
            files, _, _ = experiment(True, banks, freeze)
        stage = "validation" if validation else "development"
        publish(output / stage, files)
        print(stage, digest(files["frozen.json"]), freeze["selected"], freeze["retained"])
        for name, score in json.loads(files["metrics.json"])["scores"].items():
            print(f"{name:32} {score.get('log_loss', 'ranking only')!s:22} {score['correct']:.5f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate", action="store_true", help="Recheck freeze and replay 2025")
    run(parser.parse_args().validate)
