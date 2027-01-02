"""Reproducible V0.7.3 comparison. Development and frozen validation only."""

import argparse
import csv
import io
import json
import platform
from pathlib import Path
from statistics import mean

import numpy as np
import pandas as pd
import sklearn
import xgboost
from sklearn.metrics import roc_auc_score

from podium.evaluation import baseline_engine as engine
from podium.snapshots import v071
from podium.evaluation import baseline_metrics as metrics
import evaluate_baselines as base
import evaluate_logistic as lr
import logistic_inputs as inputs
from podium.evaluation import logistic_model as logistic
from podium.evaluation import ml_models as models
from analysis_common import publish_reports
from podium.features.common import digest
from podium.ml_dataset import json_bytes

OUTPUT = inputs.OUTPUT.parent / "model-comparison-v0.7.3"
REFERENCES = lr.REFERENCES
DEVELOPMENT = list(v071.DEVELOPMENT)
DETERMINISTIC = {"predictions.csv", "per_race.csv", "metrics.json", "folds.json", "importance.csv",
                 "fits.csv", "frozen.json", "conditions.json"}


def conditions():
    scripts = [Path(m.__file__) for m in (models, lr, logistic, engine, base, inputs, metrics, v071)]
    scripts.append(Path(__file__))
    return dict(version="0.7.3", dataset=engine.MANIFEST, history=inputs.VERSION,
                code={p.name: digest(p.read_bytes().replace(b"\r\n", b"\n")) for p in scripts},
                python=platform.python_version(), packages=dict(numpy=np.__version__, pandas=pd.__version__,
                sklearn=sklearn.__version__, xgboost=xgboost.__version__), policy=models.policy(),
                bootstrap=dict(unit="GP", draws=metrics.DRAWS, seed=metrics.SEED),
                selection="mean GP log loss, Brier, compact first, shallower first",
                timing="separate wall-clock measurements, milliseconds per field")


def select(scores, lr_choice):
    """Only the fixed primary seed can select settings. Companions measure variability."""
    candidates = {}
    if {row["event"] for row in scores} != set(DEVELOPMENT):
        raise ValueError("Selection requires exactly 2023 and 2024")
    for spec in models.PRIMARY:
        records = [r for r in scores if r["model"] == spec.name]
        if [r["event"] for r in records] != DEVELOPMENT:
            raise ValueError("Missing, duplicated or unordered development GP")
        losses = [float(r["log_loss"]) for r in records]
        errors = [float(r["brier"]) for r in records]
        if not np.isfinite(losses + errors).all() or min(losses + errors) < 0 or max(errors) > 1:
            raise ValueError("Invalid selection metric")
        candidates[spec.name] = dict(log_loss=mean(losses), brier=mean(errors))

    def key(c):
        s = candidates[c.name]
        return s["log_loss"], s["brier"], c.features != "compact", c.depth

    winners = {f: min((c for c in models.PRIMARY if c.family == f), key=key).name
               for f in ("forest", "boost")}
    return dict(selected=dict(logistic=lr_choice["primary"], **winners),
                logistic_freeze=digest(json_bytes(lr_choice)), development=candidates,
                conditions=digest(json_bytes(conditions())), last_selection_gp=DEVELOPMENT[-1])


def verify_files(folder):
    meta = json.loads((folder / "manifest.json").read_bytes())
    if set(meta["outputs"]) != DETERMINISTIC or meta["stage"] != folder.name:
        raise ValueError("Incomplete experiment")
    for name, checksum in meta["outputs"].items():
        if digest((folder / name).read_bytes()) != checksum:
            raise ValueError(f"Experiment checksum mismatch: {name}")
    if (folder / "conditions.json").read_bytes() != json_bytes(conditions()):
        raise ValueError("Code, environment or model settings changed")
    return meta


def read_freeze(folder, lr_choice):
    verify_files(folder)
    scores = list(csv.DictReader(io.StringIO((folder / "per_race.csv").read_text(encoding="utf8"))))
    recomputed = select(scores, lr_choice)
    if (folder / "frozen.json").read_bytes() != json_bytes(recomputed):
        raise ValueError("Invalid frozen configuration")
    return recomputed


def candidates(lr_choice, frozen):
    lr_specs = [logistic.BY_NAME[k] for k in lr_choice["finalists"]]
    if frozen is None:
        return lr_specs + list(models.TREES)
    winners = frozen["selected"]
    forest = models.BY_NAME[winners["forest"]]
    repeats = [c for c in models.TREES if (c.family, c.features, c.depth) ==
               (forest.family, forest.features, forest.depth)]
    return [logistic.BY_NAME[winners["logistic"]], *repeats, models.BY_NAME[winners["boost"]]]


def check_reference(rows, specs, folder, lr_choice):
    """Compare every baseline and LR probability against the previous frozen study."""
    hashes = json.loads((folder / "experiment.json").read_bytes())["outputs"]
    payload = (folder / "predictions.csv").read_bytes()
    if digest(payload) != hashes["predictions.csv"] or (folder / "frozen.json").read_bytes() != json_bytes(lr_choice):
        raise ValueError("Changed reference ledger")
    reference = list(csv.DictReader(io.StringIO(payload.decode())))
    methods = REFERENCES + [c.name for c in specs if isinstance(c, logistic.Candidate)]
    for a, b in zip(rows, reference, strict=True):
        if (a["event"], a["driver"]) != (b["event"], b["driver"]):
            raise ValueError("Reference alignment changed")
        for name in methods:
            if a[name] is None and b[name] == "":
                continue
            if b[name] == "" or a[name] is None or abs(a[name] - float(b[name])) > 1e-12:
                raise ValueError(f"Reference mismatch in {name}")
    return digest(payload)


def summarize(scores, details, names):
    summary = metrics.summarize(scores, details, names)
    for name in names:
        if name != "form":
            summary["scores"][name]["auc"] = float(roc_auc_score(
                [r["podium"] for r in details], [r[name] for r in details]))
    return summary


def reports(scores, details, names, fits, chosen):
    report = summarize(scores, details, names)
    methods = REFERENCES + list(chosen.values())
    report["groups"] = metrics.slices(details, methods)
    report["paired"] = metrics.intervals(scores, methods)
    report["seasons"] = {}
    for year in sorted({row["event"][:4] for row in details}):
        report["seasons"][year] = summarize([r for r in scores if r["event"].startswith(year)],
                                            [r for r in details if r["event"].startswith(year)], names)
    for size in sorted({row["field"] for row in details}):
        subset = [row for row in details if row["field"] == size]
        report.setdefault("field_size", {})[str(size)] = summarize(
            [s for s in scores if s["n"] == size], subset, methods)
    for name in names:
        entries = [r for r in fits if r["model"] == name]
        if entries:
            report["scores"][name]["training_loss"] = mean(r["training_loss"] for r in entries)
    return report


def assemble(races, x, settings, lr_choice, frozen, reference_folder):
    specs = candidates(lr_choice, frozen)
    names = REFERENCES + [s.name for s in specs]
    saved, folds, fits, times, weights = models.replay(races, x, settings, specs, frozen is not None)
    rows = [row for field in saved.values() for row in field]
    lr_hash = check_reference(rows, specs, reference_folder, lr_choice)
    scores, details = metrics.evaluate(races, saved, names)
    if frozen is None:
        frozen = select(scores, lr_choice)
    report = reports(scores, details, names, fits, frozen["selected"])
    files = {"predictions.csv": base.csv_bytes(rows), "per_race.csv": base.csv_bytes(scores),
             "metrics.json": json_bytes(report), "folds.json": json_bytes(folds),
             "importance.csv": base.csv_bytes(weights), "fits.csv": base.csv_bytes(fits),
             "frozen.json": json_bytes(frozen), "conditions.json": json_bytes(conditions())}
    return files, times, lr_hash


def run(validation=False, output=OUTPUT):
    stage = "validation" if validation else "development"
    lr_choice = lr.read_freeze(inputs.OUTPUT / "development")
    frozen = read_freeze(output / "development", lr_choice) if validation else None
    races, manifest = engine.load_races(validation)
    settings, baseline_hash = lr.baseline_replay(races, manifest, validation)
    x, _ = inputs.modeling_inputs(races, validation)
    files, times, lr_hash = assemble(races, x, settings, lr_choice, frozen, inputs.OUTPUT / stage)
    meta = dict(stage=stage, baseline_sha256=baseline_hash, logistic_sha256=lr_hash,
                sources=manifest["source_sha256"], dataset=engine.MANIFEST,
                eligible_sha256=digest(x.to_csv(lineterminator="\n").encode()),
                outputs={k: digest(v) for k, v in files.items()})
    files["manifest.json"] = json_bytes(meta)
    files["wall_clock.csv"] = base.csv_bytes(times)
    publish_reports(output / stage, files)
    verify_files(output / stage)
    report = json.loads(files["metrics.json"])
    print(stage, report["events"], "GPs", report["entries"], "entrants")
    print("Selected", json.loads(files["frozen.json"])["selected"])
    for name, score in report["scores"].items():
        print(name, score.get("log_loss"), score.get("brier"), score["correct"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate", action="store_true", help="Require the development freeze and score 2025")
    run(parser.parse_args().validate)
