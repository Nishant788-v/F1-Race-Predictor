"""Historical pre-race podium baseline. Writes only to build/ by default."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RACE = ["season", "round"]
KEY = [*RACE, "driver_id"]
CONTEXT = [*KEY, "constructor_id", "circuit_id", "race_date"]
FEATURES = [
    "avg_points_last_5", "podiums_last_5", "team_avg_points_last_5",
    "avg_grid_last_5", "driver_dnf_rate_last_10", "prior_races_count",
]
SPLITS = {"train": [2022, 2023, 2024], "validation": [2025], "retrospective": [2026]}


def prepare(features, results):
    left = features[CONTEXT + FEATURES].copy()
    right = results[CONTEXT + ["finish_position", "position_text"]].copy()
    for frame in (left, right):
        if frame[CONTEXT].isna().any().any() or frame.duplicated(KEY).any():
            raise ValueError("Missing context or duplicate driver in race")
    data = left.merge(right, on=CONTEXT, how="outer", validate="one_to_one", indicator=True)
    if not data["_merge"].eq("both").all():
        raise ValueError("Feature and result entries disagree")
    date = pd.to_datetime(data.race_date, format="%Y-%m-%d")
    if not date.dt.year.eq(data.season).all() or data.groupby(RACE).race_date.nunique().ne(1).any():
        raise ValueError("Inconsistent race dates")
    if set(data.season) != set(sum(SPLITS.values(), [])):
        raise ValueError("Expected the 2022-2026 archive")
    if not data.groupby(RACE).circuit_id.nunique().eq(1).all():
        raise ValueError("Multiple circuits for one race")
    data[FEATURES] = data[FEATURES].apply(pd.to_numeric, errors="raise")
    if np.isinf(data[FEATURES].to_numpy(dtype=float)).any():
        raise ValueError("Infinite feature")
    finish = pd.to_numeric(data.finish_position, errors="raise")
    if not ((finish >= 1) & (finish % 1 == 0)).all():
        raise ValueError("Invalid finishing position")
    for rank in (1, 2, 3):
        match = finish.eq(rank)
        if not np.array_equal(match, data.position_text.astype(str).eq(str(rank))):
            raise ValueError("Podium classification mismatch")
        if not match.groupby([data.season, data["round"]]).sum().eq(1).all():
            raise ValueError("Expected exactly one P1, P2 and P3 per race")
    data["podium"] = finish.le(3).astype(int)
    clean = data[CONTEXT + FEATURES + ["podium"]].sort_values(["race_date", "driver_id"])
    return {name: clean[clean.season.isin(years)].reset_index(drop=True)
            for name, years in SPLITS.items()}


def fit(train):
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    if train[FEATURES].isna().all().any():
        raise ValueError("A feature has no training history")
    model = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                          LogisticRegression(max_iter=1000))
    return model.fit(train[FEATURES], train.podium)


def evaluate(train, frame, model):
    from sklearn.metrics import brier_score_loss, log_loss

    scored = frame[CONTEXT + ["podium"]].copy()
    scored["train_rate"] = train.podium.mean()
    scored["logistic"] = model.predict_proba(frame[FEATURES])[:, 1]
    metrics = []
    for name in ("train_rate", "logistic"):
        prob = scored[name]
        metrics.append(dict(model=name, brier=brier_score_loss(frame.podium, prob),
                            log_loss=log_loss(frame.podium, prob)))
    metrics.append(dict(model="recent_points"))
    for metric, column in zip(metrics[1:], ["logistic", "avg_points_last_5"]):
        scores = scored if column == "logistic" else frame
        picks = scores.sort_values([column, "driver_id"], ascending=[False, True])
        hits = picks.groupby(RACE).head(3).groupby(RACE).podium.sum()
        metric.update(hits_at_3=int(hits.sum()), mean_hits_at_3=hits.mean())
    return scored, metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    splits = prepare(pd.read_csv(ROOT / "data/features/combined_features.csv"),
                     pd.read_csv(ROOT / "data/historical/driver_race_results.csv",
                                 dtype={"position_text": str}))
    out = ROOT / "build/podium_baseline"
    out.mkdir(parents=True, exist_ok=True)
    for name, frame in splits.items():
        frame.to_csv(out / f"{name}.csv", index=False)
        print(name, len(frame), "entries,", frame.groupby(RACE).ngroups, "GPs,",
              frame.podium.sum(), "podiums")
    if args.prepare_only:
        return
    train = splits.pop("train")
    model = fit(train)
    rows = []
    for name, frame in splits.items():
        predictions, metrics = evaluate(train, frame, model)
        predictions.to_csv(out / f"{name}_predictions.csv", index=False)
        rows.extend(dict(split=name, **row) for row in metrics)
    report = pd.DataFrame(rows)
    report.to_csv(out / "metrics.csv", index=False)
    print(report.to_string(index=False))


if __name__ == "__main__":
    main()
