"""Read verified V0.7.3 folds and replay nested selection without refitting estimators."""

import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

from podium.evaluation import baseline_engine as engine, baseline_metrics as metrics
from podium.evaluation import calibration, logistic_model, ml_models
from podium.features.common import digest
from podium.snapshots import v074

BUILD = Path(__file__).resolve().parents[3] / "build"
COMPARISON = "model-comparison-v0.7.3"
SETTINGS = {"driver": [5], "constructor": [5]}
CANDIDATES = {
    "logistic": {c.name: (c.family != "compact", c.indicators, c.C) for c in logistic_model.GRID},
    **{family: {c.name: (c.features != "compact", c.depth)
                for c in ml_models.PRIMARY if c.family == family}
       for family in ("forest", "boost")},
}


def verified(name):
    raw = (BUILD / name).read_bytes()
    if digest(raw) != v074.PINS[name]:
        raise ValueError(f"Unverified V0.7.3 artifact {name}")
    return raw.decode("utf8")


def columns(text, rows, names):
    reader = csv.DictReader(text.splitlines())
    if len(set(reader.fieldnames)) != len(reader.fieldnames) or not set(names) <= set(reader.fieldnames):
        raise ValueError("Invalid forecast schema")
    result = {}
    for record, row in zip(reader, rows, strict=True):
        key = row["event"], row["driver"]
        if key in result or key != (record["event"], record["driver"]) or any(
                str(v if v is not None else "") != record[k] for k, v in row.items()):
            raise ValueError(f"Forecast coverage or replay mismatch {key}")
        values = calibration.checked([record[n] for n in names])
        result[key] = dict(zip(names, values.tolist(), strict=True))
    return result


def load(races, validation, selected):
    baseline, folds = engine.replay(races, SETTINGS, validation)
    stage = "validation" if validation else "development"
    prefix = f"{COMPARISON}/{stage}"
    if json.loads(verified(f"{prefix}/folds.json")) != folds:
        raise ValueError("Training prefixes differ from verified calendar")
    rows = [r for field in baseline.values() for r in field]
    names = list(selected.values()) if validation else [
        *CANDIDATES["forest"], *CANDIDATES["boost"]]
    predictions = columns(verified(f"{prefix}/predictions.csv"), rows, names)
    if not validation:
        logistic = columns(verified("logistic-v0.7.3/development/predictions.csv"),
                           rows, list(CANDIDATES["logistic"]))
        for key, probabilities in logistic.items():
            predictions[key].update(probabilities)
    return baseline, predictions, folds


def select(history):
    """Cold start follows registry order. Only resolved development races can vote."""
    def key(name, tie):
        scores = history[name]
        return (mean(a for a, _ in scores), mean(b for _, b in scores), *tie)

    return {family: min(options, key=lambda n: key(n, options[n])) if history else next(iter(options))
            for family, options in CANDIDATES.items()}


def update(history, predictions, labels):
    for name in predictions[0]:
        pairs = [(p[name], y) for p, y in zip(predictions, labels, strict=True)]
        history[name].append((mean(metrics.loss(y, p) for p, y in pairs),
                              mean((p - y)**2 for p, y in pairs)))


def replay(races, validation, banks=None, selected=None):
    if validation and (not banks or not selected):
        raise ValueError("Validation requires frozen development history")
    banks = banks or {f: calibration.History() for f in CANDIDATES}
    saved, candidates, folds = load(races, validation, selected)
    history = defaultdict(list)
    for race, fold in zip((r for r in races if r.key in saved), folds, strict=True):
        chosen = selected if validation else select(history)
        rows = saved[race.key]
        predictions = [candidates[race.key, row["driver"]] for row in rows]
        complete = len(rows) == 20 and not race.short and not race.uncertain
        fold.update(chosen=chosen, calibration={})
        for family, name in chosen.items():
            raw = [p[name] for p in predictions]
            outputs, audit = banks[family].forecast(race.key, raw, complete)
            fold["calibration"][family] = audit
            for i, row in enumerate(rows):
                row.update({family if k == "raw" else f"{family}_{k}": float(v[i])
                            for k, v in outputs.items()})

        # No current labels enter either selection or the calibration fit above.
        labels = [race.outcomes[row["driver"]][0] for row in rows]
        for family, bank in banks.items():
            bank.resolve(race.key, [row[family] for row in rows], labels)
        if not validation:
            update(history, predictions, labels)
    return saved, folds, banks, selected if validation else select(history)
