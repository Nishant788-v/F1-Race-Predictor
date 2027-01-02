"""All contrasts use the same event draws. Group losses preserve GP weighting."""

from collections import defaultdict
from statistics import mean

import numpy as np
from sklearn.metrics import roc_auc_score

from podium.evaluation import baseline_metrics as metrics
from podium.snapshots.v074 import BLOCK, FAMILIES


def indices(n, block):
    if not 1 <= block <= n:
        raise ValueError("Invalid race block")
    rng = np.random.default_rng(metrics.SEED)
    starts = rng.integers(n - block + 1, size=(metrics.DRAWS, (n + block - 1) // block))
    return (starts[:, :, None] + np.arange(block)).reshape(metrics.DRAWS, -1)[:, :n]


def contrasts(names):
    basic = ["equal", "driver_5", "constructor_5", "form", *FAMILIES, "grid_5", "direct"]
    for i, name in enumerate(basic):
        for ref in basic[:i]:
            yield name, ref
    for name in names:
        if name in basic:
            continue
        ref = "grid_5" if name.startswith("grid_") else name.split("_")[0]
        yield name, ref


def intervals(per_race, names):
    events = sorted({r["event"] for r in per_race})
    index = {(r["event"], r["model"]): r for r in per_race}
    if len(index) != len(per_race) or len(index) != len(names) * len(events):
        raise ValueError("Unpaired or duplicate race")
    draws = {k: indices(len(events), k) for k in (1, BLOCK)}
    results = []
    for metric in ("log_loss", "brier", "correct"):
        values = {m: np.array([index[e, m][metric] for e in events])
                  for m in names if metric in index[events[0], m]}
        for name, ref in contrasts(names):
            if name not in values or ref not in values:
                continue
            diff = values[name] - values[ref]
            for k, sample in draws.items():
                low, high = np.quantile(diff[sample].mean(axis=1), [.025, .975])
                results.append(dict(model=name, reference=ref, metric=metric, block=k,
                                    events=len(events), difference=float(diff.mean()),
                                    low=float(low), high=float(high)))
    return results


def groups(rows, models):
    output = metrics.slices(rows, models)
    for group, condition in {
        "no_missing": lambda r: not r["missing"],
        "any_missing": lambda r: r["missing"] > 0,
        "missing_10_plus": lambda r: r["missing"] >= 10,
        "full_field": lambda r: r["field"] == 20,
        "adjustable": lambda r: r["adjustable"],
        "uncertain_event": lambda r: r["uncertain_event"],
        "suspect_grid": lambda r: r["suspect"],
        "possible_rebrand": lambda r: (r["previous_team"], r["constructor"]) in {
            ("alfa", "sauber"), ("alphatauri", "rb")
        },
        "after_warmup": lambda r: r["ready"],
    }.items():
        races = defaultdict(list)
        for row in rows:
            if condition(row):
                races[row["event"]].append(row)
        scores = {}
        for name in models if races else ():
            scores[name] = dict(
                log_loss=mean(mean(metrics.loss(r["podium"], r[name]) for r in field)
                              for field in races.values()),
                brier=mean(mean((r[name] - r["podium"])**2 for r in field)
                           for field in races.values()))
        output[group] = dict(events=len(races), entries=sum(map(len, races.values())),
                             positives=sum(r["podium"] for field in races.values() for r in field),
                             scores=scores)
    return output


def summarize(per_race, rows, names):
    report = metrics.summarize(per_race, rows, names)
    for name, score in report["scores"].items():
        if "brier" not in score:
            continue
        probabilities = [r[name] for r in rows]
        labels = [r["podium"] for r in rows]
        score.update(
            auc=float(roc_auc_score(labels, probabilities)),
            ece=sum(b["n"] * abs(b["predicted"] - b["observed"])
                    for b in score["reliability"]) / len(rows),
            top3_share=mean(r["top3_share"] for r in per_race if r["model"] == name),
            extreme=sum(p <= .05 or p >= .95 for p in probabilities),
            extreme_errors=sum(abs(p - y) >= .95 for p, y in zip(probabilities, labels)),
        )
    return report


def evaluate(races, saved, models):
    per_race, rows = metrics.evaluate(races, saved, [*models, "form"])
    for score in per_race:
        if "mass" in score:
            values = sorted(r[score["model"]] for r in saved[score["event"]])
            score["top3_share"] = sum(values[-3:]) / score["mass"] if score["mass"] else 0.
    by_event = defaultdict(list)
    for row in rows:
        by_event[row["event"]].append(row)
    for event, field in by_event.items():
        rank = metrics.ranking([r["direct"] for r in field], [r["podium"] for r in field])
        per_race.append(dict(event=event, model="direct", n=len(field), **rank))
    names = [*models, "form", "direct"]
    report = summarize(per_race, rows, names)
    report["groups"] = groups(rows, models)
    report["intervals"] = intervals(per_race, names)
    report["seasons"] = {
        year: summarize([r for r in per_race if r["event"].startswith(year)],
                        [r for r in rows if r["event"].startswith(year)], names)
        for year in sorted({e[:4] for e in by_event})
    }
    return report, per_race, rows


def promote(report):
    """Development only. Require improvement under both resampling schemes."""
    if set(report["seasons"]) != {"2023", "2024"}:
        raise ValueError("Development only")
    result = {}
    scores = report["scores"]
    for family in FAMILIES:
        eligible = [family]
        for name in scores:
            if not name.startswith(family + "_"):
                continue
            upper = {c["block"]: c["high"] for c in report["intervals"]
                     if c["model"] == name and c["reference"] == family and c["metric"] == "log_loss"}
            if (set(upper) == {1, BLOCK} and max(upper.values()) < 0
                    and scores[name]["brier"] < scores[family]["brier"]):
                eligible.append(name)
        result[family] = min(eligible, key=lambda n: (scores[n]["log_loss"], scores[n]["brier"]))
    return result
