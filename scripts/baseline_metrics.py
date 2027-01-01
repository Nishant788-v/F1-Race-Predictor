"""Race-weighted scores, tie-aware rankings and paired whole-race intervals."""

import math
from collections import defaultdict
from itertools import groupby
from statistics import mean

import numpy as np

SEED = 72017
DRAWS = 10000
EPS = 1e-15


def loss(y, p):
    """Clip only for scoring the log, leaving all stored forecasts untouched."""
    return -math.log(max(EPS, p if y else 1 - p))


def ranking(values, outcomes):
    """Uniform sampling within a boundary tie, with no arbitrary driver-ID advantage."""
    if len(values) != len(outcomes) or sum(outcomes) != 3:
        raise ValueError("Expected one complete race with three podiums")
    scores = [-math.inf if s is None else s for s in values]
    boundary = sorted(scores, reverse=True)[2]
    above = sum(s > boundary for s in scores)
    fixed = sum(y for y, s in zip(outcomes, scores) if s > boundary)
    tied = scores.count(boundary)
    hits = sum(y for y, s in zip(outcomes, scores) if s == boundary)
    slots = 3 - above
    perfect = 1 / math.comb(tied, slots) if fixed == above and hits == slots else 0.0
    return dict(correct=fixed + slots * hits / tied, perfect=perfect)


def average_precision(pairs):
    """Pooled non-interpolated PR area, grouping identical scores before computing precision."""
    tp = seen = 0
    area = 0.0
    for _, group in groupby(sorted(pairs, reverse=True), key=lambda pair: pair[0]):
        outcomes = [y for _, y in group]
        hits = sum(outcomes)
        tp += hits
        seen += len(outcomes)
        area += hits * tp / seen
    return area / tp if tp else None


def calibration(pairs):
    """Joint intercept/slope diagnostic via the two binomial score moments.

    This operates on saved probabilities only. No recalibrated predictions are used.
    Return undefined parameters for a singular or separated sample.
    """
    p, y = np.asarray(pairs, dtype=float).T
    p = np.clip(p, EPS, 1 - EPS)
    x = np.log(p / (1 - p))
    if np.ptp(x) < 1e-10 or np.ptp(y) == 0:
        return None, None
    intercept, slope = 0., 1.
    for _ in range(60):
        fitted = 1 / (1 + np.exp(-np.clip(intercept + slope * x, -40, 40)))
        w = fitted * (1 - fitted)
        residual = y - fitted
        a, b, c = w.sum(), w @ x, w @ (x * x)
        det = a * c - b * b
        if det <= 1e-12:
            return None, None
        u, v = residual.sum(), residual @ x
        if max(abs(u), abs(v)) < 1e-9:
            return float(intercept), float(slope)
        intercept += (u * c - b * v) / det
        slope += (v * a - b * u) / det
    return None, None


def reliability(pairs):
    bins = defaultdict(list)
    for p, y in pairs:
        bins[min(int(p * 10), 9)].append((p, y))
    return [dict(lower=i / 10, upper=(i + 1) / 10, n=len(group),
                 predicted=mean(p for p, _ in group), observed=mean(y for _, y in group))
            for i, group in sorted(bins.items())]


def evaluate(races, saved, models):
    """Join outcomes only after the prediction ledger has closed."""
    metrics, details = [], []
    for race in races:
        if race.key not in saved:
            continue
        if race.season >= 2026:
            raise ValueError("Locked race")
        rows = saved[race.key]
        if len(rows) != len(race.roster) or {r["driver"] for r in rows} != race.outcomes.keys():
            raise ValueError("Prediction coverage mismatch")
        outcomes = [race.outcomes[r["driver"]][0] for r in rows]
        for row, y in zip(rows, outcomes):
            details.append(dict(row, podium=y, short=race.short, uncertain=row["driver"] in race.uncertain))
        for model in models:
            values = [r[model] for r in rows]
            score = dict(event=race.key, model=model, n=len(rows), **ranking(values, outcomes))
            if model not in {"form", "archived_form"}:
                pairs = list(zip(values, outcomes))
                score.update(log_loss=mean(loss(y, p) for p, y in pairs),
                             brier=mean((p - y) ** 2 for p, y in pairs), mass=sum(values))
            metrics.append(score)
    if {m["event"] for m in metrics} != saved.keys():
        raise ValueError("Unmatched forecast event")
    return metrics, details


def summarize(metrics, details, models):
    scores = {}
    reference = mean(m["brier"] for m in metrics if m["model"] == "equal")
    for model in models:
        races = [m for m in metrics if m["model"] == model]
        correct = mean(m["correct"] for m in races)
        scores[model] = dict(correct=correct, precision_at_3=correct / 3,
                             perfect=mean(m["perfect"] for m in races))
        if "brier" not in races[0]:
            continue
        pairs = [(row[model], row["podium"]) for row in details]
        brier = mean(m["brier"] for m in races)
        a, b = calibration(pairs)
        mass = [m["mass"] for m in races]
        scores[model].update(log_loss=mean(m["log_loss"] for m in races),
                             brier=brier, skill=1 - brier / reference,
                             average_precision=average_precision(pairs), intercept=a, slope=b,
                             reliability=reliability(pairs), mean_probability=mean(p for p, _ in pairs),
                             mean_mass=mean(mass), min_mass=min(mass), max_mass=max(mass))
    return dict(events=len({r["event"] for r in details}), entries=len(details),
                positives=sum(r["podium"] for r in details), scores=scores)


def intervals(metrics, models):
    """Paired percentile bootstrap. Reuse each sampled GP vector across methods."""
    events = sorted({r["event"] for r in metrics})
    index = {(r["event"], r["model"]): r for r in metrics}
    draws = np.random.default_rng(SEED).integers(0, len(events), size=(DRAWS, len(events)))
    results = []
    for field in ("log_loss", "brier", "correct"):
        values = {m: np.array([index[e, m][field] for e in events]) for m in models
                  if field in index[events[0], m]}
        for i, m in enumerate(values):
            for ref in list(values)[:i]:
                diff = values[m] - values[ref]
                lo, hi = np.quantile(diff[draws].mean(axis=1), [.025, .975])
                results.append(dict(metric=field, model=m, reference=ref, races=len(events),
                                    difference=float(diff.mean()), low=float(lo), high=float(hi)))
    return results


def slices(details, models):
    """Within-subgroup race averages. Never reinterpret a subgroup as a whole field."""
    groups = {
        "archive_debut": lambda r: r["driver_entries"] == 0,
        "limited_1_to_4": lambda r: 0 < r["driver_entries"] < 5,
        "experienced_5_plus": lambda r: r["driver_entries"] >= 5,
        "first_after_team_change": lambda r: r["transfer"],
        "new_constructor_id": lambda r: r["constructor_entries"] == 0,
        "short_archive_field": lambda r: r["short"],
        "eligible_field_below_20": lambda r: r["field"] < 20,
        "uncertain_dns": lambda r: r["uncertain"],
    }
    report = {}
    for label, condition in groups.items():
        grouped = defaultdict(list)
        for row in details:
            if condition(row):
                grouped[row["event"]].append(row)
        report[label] = dict(events=len(grouped), entries=sum(map(len, grouped.values())),
                             positives=sum(r["podium"] for rows in grouped.values() for r in rows),
                             scores={})
        if grouped:
            for m in models:
                if m == "form":
                    continue
                report[label]["scores"][m] = {
                    "log_loss": mean(mean(loss(r["podium"], r[m]) for r in rows)
                                     for rows in grouped.values()),
                    "brier": mean(mean((r[m] - r["podium"]) ** 2 for r in rows)
                                  for rows in grouped.values()),
                }
    return report
