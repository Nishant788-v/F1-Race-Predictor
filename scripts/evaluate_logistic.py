"""Development search and separately frozen validation for the V0.7.3 local experiment."""

import argparse
import csv
import io
import json
import platform
from importlib.metadata import version
from pathlib import Path
from statistics import mean

import numpy as np
import pandas as pd

from podium.evaluation import baseline_engine as engine
from podium.snapshots import v071
from podium.evaluation import baseline_metrics as metrics
import evaluate_baselines as base
import logistic_inputs as inputs
from podium.evaluation import logistic_model as model
from podium import ml_dataset as ml
from analysis_common import publish_reports

OUTPUT = inputs.OUTPUT
DRAWS = metrics.DRAWS
SEED = metrics.SEED
BLOCK = 4
REFERENCES = ["equal", "driver_5", "constructor_5", "form"]
EXAMPLES = ("2023-01", "2024-02", "2024-03", "2024-21", "2025-01", "2025-12")


def choose(scored):
    """Require every development candidate at every GP before selecting any winners."""
    expected = set(v071.DEVELOPMENT)
    if {m["event"] for m in scored} != expected:
        raise ValueError("Selection must use only development")
    records = []
    for c in model.GRID:
        subset = [m for m in scored if m["model"] == c.name]
        if len(subset) != 46 or {r["event"] for r in subset} != expected:
            raise ValueError("Incomplete candidate history")
        records.append(dict(name=c.name, family=c.family, indicators=c.indicators, C=c.C,
                            log_loss=mean(r["log_loss"] for r in subset),
                            brier=mean(r["brier"] for r in subset),
                            loss_2023=mean(r["log_loss"] for r in subset if r["event"].startswith("2023")),
                            loss_2024=mean(r["log_loss"] for r in subset if r["event"].startswith("2024"))))
    records.sort(key=lambda r: (r["log_loss"], r["brier"], r["family"] != "compact", r["indicators"], r["C"]))
    finalists = [next(r["name"] for r in records if r["family"] == f) for f in model.SETS]
    return dict(primary=records[0]["name"], finalists=finalists, development=records,
                policy=model.configuration(), history=inputs.VERSION, bootstrap=[DRAWS, SEED, BLOCK],
                dataset=engine.MANIFEST, references=REFERENCES)


def paired(scores, winner, finalists):
    """Whole-race bootstrap plus overlapping contiguous blocks with shared indices."""
    events = sorted({s["event"] for s in scores})
    by_key = {(s["event"], s["model"]): s for s in scores}
    comparisons = [(winner, "driver_5", "log_loss"), (winner, "driver_5", "brier"),
                   (winner, "form", "correct"), (finalists[0], finalists[1], "log_loss")]
    n = len(events)
    results = []
    for size in (1, BLOCK):
        starts = np.random.default_rng(SEED).integers(0, n - size + 1, (DRAWS, (n + size - 1) // size))
        indices = (starts[:, :, None] + np.arange(size)).reshape(DRAWS, -1)[:, :n]
        for a, b, metric in comparisons:
            delta = np.array([by_key[e, a][metric] - by_key[e, b][metric] for e in events])
            low, high = np.quantile(delta[indices].mean(axis=1), [.025, .975])
            results.append(dict(model=a, reference=b, metric=metric, block=size, races=n,
                                delta=float(delta.mean()), low=float(low), high=float(high)))
    return results


def explain(row, weights, intercept, probability):
    parts = []
    for w in weights:
        name = w["feature"]
        raw = row[name.removeprefix("missingindicator_")]
        value = int(pd.isna(raw)) if name.startswith("missingindicator_") else raw
        if pd.isna(value):
            value = float(w["median"])
        z = (value - w["center"]) / w["scale"]
        parts.append((name, float(value), float(z * w["coefficient"])))
    log_odds = intercept + sum(t[2] for t in parts)
    if not np.isclose(1 / (1 + np.exp(-log_odds)), probability, atol=1e-10, rtol=0):
        raise ValueError("Contributions do not reproduce forecast")
    return sorted(parts, key=lambda t: -abs(t[-1]))


def analysis(races, x, raw, detail, winner, diagnostics, weights):
    source = raw.set_index(ml.KEY)
    lookup = {r.key: r for r in races}
    coefs = {}
    for w in weights:
        if w["model"] == winner:
            coefs.setdefault(w["event"], []).append(w)
    bias = {d["event"]: d["intercept"] for d in diagnostics if d["model"] == winner}
    report, effects = [], []
    for r in detail:
        event, driver = r["event"], r["driver"]
        race = lookup[event]
        key = (str(race.season), str(race.number), driver)
        values, actual = x.loc[key], source.loc[key]
        outcome = actual.position_text if actual.position_text.isdigit() else actual.status
        if actual.status == "Disqualified" or actual.status in ml.common.RETIREMENTS:
            outcome = actual.status
        p = r[winner]
        report.append(dict(event=event, race=race.name, driver=driver, name=actual.driver_name,
                           team=actual.constructor_name, historical=r["driver_5"], constructor=r["constructor_5"],
                           logistic=p, result=outcome, podium=r["podium"], loss=metrics.loss(r["podium"], p),
                           missing=int(values.isna().sum()), first_circuit=bool(values.circuit_prior_races_count == 0),
                           retirement=actual.status in ml.common.RETIREMENTS, transfer=r["transfer"],
                           entries=r["driver_entries"], short=r["short"], uncertain=r["uncertain"]))
        if event in EXAMPLES:
            for name, value, delta in explain(values, coefs[event], bias[event], p):
                effects.append(dict(event=event, driver=driver, feature=name, value=value,
                                    contribution=delta, intercept=bias[event]))
    df = pd.DataFrame(report)
    df["rank"] = df.groupby("event").logistic.rank(method="min", ascending=False).astype(int)
    df = df.sort_values(["event", "rank", "driver"])
    groups = dict(archive_debut=df.entries == 0, limited=df.entries.between(1, 4),
                  experienced=df.entries >= 5, transfer=df.transfer, first_circuit=df.first_circuit,
                  short=df.short, incomplete=df.groupby("event").driver.transform("size") < 20,
                  missing_10_plus=df.missing >= 10, uncertain_dns=df.uncertain,
                  unexpected_podium=(df.historical < .10) & (df.podium == 1),
                  contender_retired=(df.historical >= .40) & df.retirement)
    summary = {}
    for label, mask in groups.items():
        subset = df[mask]
        ref = [metrics.loss(y, p) for y, p in zip(subset.podium, subset.historical)]
        by = subset.assign(reference=ref).groupby("event")[["loss", "reference"]].mean()
        summary[label] = dict(entries=len(subset), races=len(by), positives=int(subset.podium.sum()),
                              loss=float(by.loss.mean()) if len(by) else None,
                              reference=float(by.reference.mean()) if len(by) else None)
    return df, effects, summary


def baseline_replay(races, manifest, validation):
    # Compare saved ledgers against a separately regenerated V0.7.2 experiment.
    folder = base.OUTPUT / ("validation" if validation else "development")
    frozen = json.loads((base.OUTPUT / "development/frozen.json").read_bytes())
    files, _, _ = base.experiment(races, manifest, frozen if validation else None)
    for name, payload in files.items():
        if (folder / name).read_bytes() != payload:
            raise ValueError(f"Baseline drift in {name}")
    if engine.model_names(frozen["settings"]) != REFERENCES:
        raise ValueError("Unreviewed baseline selection")
    return frozen["settings"], ml.common.digest(files["predictions.csv"])


def run_experiment(races, manifest, x, raw, settings, frozen=None):
    validation = frozen is not None
    candidates = [model.BY_NAME[n] for n in frozen["finalists"]] if validation else model.GRID
    saved, folds, diagnostics, weights = model.replay(races, x, settings, candidates, validation)
    names = REFERENCES + [c.name for c in candidates]
    scores, detail = metrics.evaluate(races, saved, names)
    if not validation:
        frozen = choose(scores)
    winner = frozen["primary"]
    summary = metrics.summarize(scores, detail, names)
    summary["intervals"] = paired(scores, winner, frozen["finalists"])
    summary["by_year"] = {}
    for year in (["2025"] if validation else ["2023", "2024"]):
        summary["by_year"][year] = metrics.summarize(
            [s for s in scores if s["event"].startswith(year)],
            [r for r in detail if r["event"].startswith(year)], names)
    forecasts, effects, groups = analysis(races, x, raw, detail, winner, diagnostics, weights)
    summary["groups"] = groups
    for name, mask in [("without_short", lambda r: r.short),
                       ("without_uncertain_dns_gp", lambda r: bool(r.uncertain))]:
        events = {r.key for r in races if not mask(r)}
        summary[name] = metrics.summarize([s for s in scores if s["event"] in events],
                                          [r for r in detail if r["event"] in events], REFERENCES + [winner])
    # Save the final development training correlation matrix only, never a future or test row.
    files = {
        "predictions.csv": base.csv_bytes([row for rows in saved.values() for row in rows]),
        "forecasts.csv": forecasts.to_csv(index=False, lineterminator="\n").encode(),
        "contributions.csv": base.csv_bytes(effects), "coefficients.csv": base.csv_bytes(weights),
        "folds.json": ml.json_bytes(folds), "fits.json": ml.json_bytes(diagnostics),
        "metrics.json": ml.json_bytes(summary), "per_race.csv": base.csv_bytes(scores),
        "frozen.json": ml.json_bytes(frozen),
        "eligible_features.csv": x.to_csv(lineterminator="\n").encode(),
    }
    if not validation:
        prefix = x.iloc[:folds[-1]["entries"]]
        files["training_correlations.csv"] = prefix.corr().to_csv(lineterminator="\n").encode()
    return files, summary, frozen


def configuration_hashes():
    return {p.name: ml.common.digest(p.read_bytes().replace(b"\r\n", b"\n"))
            for p in map(Path, [__file__, model.__file__, inputs.__file__, base.__file__,
                                metrics.__file__, engine.__file__, v071.__file__])}


def read_freeze(folder):
    experiment = json.loads((folder / "experiment.json").read_bytes())
    if experiment["code"] != configuration_hashes() or experiment["stage"] != "development":
        raise ValueError("Review code and repeat development before validation")
    for name, digest in experiment["outputs"].items():
        if ml.common.digest((folder / name).read_bytes()) != digest:
            raise ValueError(f"Development file changed: {name}")
    scores = list(csv.DictReader(io.StringIO((folder / "per_race.csv").read_text(encoding="utf8"))))
    for score in scores:
        for key in ("log_loss", "brier"):
            if score[key]:
                score[key] = float(score[key])
    selected = choose(scores)
    if ml.json_bytes(selected) != (folder / "frozen.json").read_bytes():
        raise ValueError("Frozen model differs from development selection")
    return selected


def run(validation=False):
    frozen = read_freeze(OUTPUT / "development") if validation else None
    audit = json.loads((inputs.AUDIT / "audit.json").read_bytes())
    if (audit["manifest"] != engine.MANIFEST or audit["eligible_replay"]["mismatches"]
            or audit["original_replay"]["mismatches"] or audit["version"] != inputs.VERSION
            or audit["changes_sha256"] != ml.common.digest((inputs.AUDIT / "changes.csv").read_bytes())):
        raise ValueError("Repeat the eligibility audit")
    races, manifest = engine.load_races(validation)
    settings, baseline_hash = baseline_replay(races, manifest, validation)
    x, raw = inputs.modeling_inputs(races, validation)
    files, summary, selection = run_experiment(races, manifest, x, raw, settings, frozen)
    stage = "validation" if validation else "development"
    metadata = dict(stage=stage, code=configuration_hashes(), python=platform.python_version(),
                    packages={p: version(p) for p in ["scikit-learn", "scipy", "pandas", "numpy",
                                                       "threadpoolctl", "joblib"]},
                    inputs=manifest["source_sha256"], snapshot=engine.MANIFEST,
                    eligibility_audit=ml.common.digest(ml.json_bytes(audit)), baseline=baseline_hash,
                    outputs={name: ml.common.digest(raw) for name, raw in files.items()})
    files["experiment.json"] = ml.json_bytes(metadata)
    publish_reports(OUTPUT / stage, files)
    print(stage, summary["events"], "GPs", summary["entries"], "drivers across events")
    print("Primary", selection["primary"], "finalists", selection["finalists"])
    for name, score in summary["scores"].items():
        print(name, score.get("log_loss"), score.get("brier"), score["correct"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate", action="store_true", help="Score only frozen finalists on 2025")
    run(parser.parse_args().validate)
