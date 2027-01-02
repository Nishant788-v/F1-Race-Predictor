"""Fold-local preprocessing and L2 podium classifiers. No persisted estimator."""

import math
import warnings
from dataclasses import asdict, dataclass

import numpy as np
from sklearn.exceptions import ConvergenceWarning
from sklearn.feature_selection import VarianceThreshold
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from podium.evaluation import baseline_engine as engine
from podium import ml_dataset as ml

COMPACT = ("avg_points_last_5", "team_avg_points_last_5", "avg_grid_last_5",
           "driver_dnf_rate_last_10", "podiums_last_5", "reliability_prior_starts",
           "circuit_avg_points", "team_circuit_avg_points")
SETS = {"compact": COMPACT, "full": tuple(ml.FEATURES)}
STRENGTHS = (.001, .01, .1, 1., 10.)
SEED = 73017
OPTIONS = dict(solver="lbfgs", max_iter=2000, tol=1e-8, random_state=SEED,
               class_weight=None, l1_ratio=0.0)


@dataclass(frozen=True)
class Candidate:
    family: str
    indicators: bool
    C: float

    @property
    def name(self):
        return f"{self.family}{'_flags' if self.indicators else ''}_{self.C:g}"

    def pipeline(self):
        if self not in GRID:
            raise ValueError("Unknown candidate")
        return Pipeline([
            ("impute", SimpleImputer(strategy="median", add_indicator=self.indicators,
                                     keep_empty_features=False)),
            ("varying", VarianceThreshold()),
            ("scale", StandardScaler()),
            ("model", LogisticRegression(C=self.C, **OPTIONS)),
        ])


GRID = tuple(Candidate(f, indicator, c) for f in SETS for indicator in (False, True) for c in STRENGTHS)
BY_NAME = {c.name: c for c in GRID}


def configuration():
    return dict(version="0.7.3", features=SETS, estimator=OPTIONS, penalty="L2",
                imputation="training median", scaling="training population SD",
                constant_policy="drop after imputation", empty_policy="drop in fold",
                candidates={c.name: asdict(c) for c in GRID}, refit="each GP",
                objective="race log loss, Brier, smaller family, no indicators, smaller C")


def check_matrix(x):
    if tuple(x.columns) != SETS["full"] or not x.index.is_unique:
        raise ValueError("Predictor order or identity mismatch")
    if any(dtype.kind not in "fiu" for dtype in x.dtypes) or np.isinf(x.to_numpy()).any():
        raise ValueError("Invalid numeric predictors")


def fit_fold(candidate, train, labels, field):
    names = SETS[candidate.family]
    if tuple(train.columns) != names or tuple(field.columns) != names:
        raise ValueError("Not an ordered allowlist")
    model = candidate.pipeline()
    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("always")
        warnings.filterwarnings("ignore", message="Skipping features without any observed values.*",
                                category=UserWarning)
        model.fit(train, labels)
        p = model.predict_proba(field)[:, 1]
        columns = model[:-1].get_feature_names_out()
    if any(issubclass(w.category, ConvergenceWarning) for w in notices):
        raise ValueError(f"Unconverged fit {candidate.name}: {notices[0].message}")
    if notices:
        raise ValueError(f"Review preprocessing or estimator warning: {notices[0].message}")
    if not np.isfinite(p).all() or np.any((p < 0) | (p > 1)):
        raise ValueError("Invalid probability")
    imputer, varying, scaler, clf = model
    before = imputer.get_feature_names_out()
    medians = dict(zip(names, imputer.statistics_, strict=True))
    records = []
    for name, weight, center, sd in zip(columns, clf.coef_[0], scaler.mean_, scaler.scale_, strict=True):
        records.append(dict(feature=name, coefficient=float(weight), odds_ratio=math.exp(weight),
                            center=float(center), scale=float(sd), median=medians.get(name, "")))
    diagnostic = dict(intercept=float(clf.intercept_[0]), iterations=int(clf.n_iter_[0]),
                      empty=[n for n, v in medians.items() if np.isnan(v)],
                      constant=before[~varying.get_support()].tolist(), warnings=[])
    return p, records, diagnostic


def validate_field(roster, rows, names):
    if (len(roster) != len(rows) or len({r["driver"] for r in rows}) != len(rows)
            or [e.driver for e in roster] != [r["driver"] for r in rows]):
        raise ValueError("Duplicate, missing or reordered forecasts")
    for row in rows:
        for name in names:
            p = row.get(name)
            if p is None or not math.isfinite(p) or not 0 <= p <= 1:
                raise ValueError(f"Invalid probability for {name}")


def replay(races, x, settings, candidates, validation=False):
    engine.validate_calendar(races, validation)
    check_matrix(x)
    ids = [(str(r.season), str(r.number), e.driver) for r in races for e in r.roster]
    if x.index.tolist() != ids:
        raise ValueError("Feature and field alignment mismatch")
    names = [c.name for c in candidates]
    if not names or len(set(names)) != len(names):
        raise ValueError("Missing or duplicate candidates")
    saved, folds = engine.replay(races, settings, validation)
    history, labels, diagnostics, coefficients = [], [], [], []
    # Only released labels are present in labels. All candidates share the
    # same unmodified baseline forecast rows and the exact same training prefix.
    with threadpool_limits(limits=1):
        views = {f: x.loc[:, list(columns)] for f, columns in SETS.items()}
        for race in races:
            start = len(labels)
            stop = start + len(race.roster)
            if race.key in saved:
                fold = folds[len(diagnostics) // len(names)]
                if fold["train"] != history or fold["test"] != race.key or fold["entries"] != start:
                    raise ValueError("Invalid expanding prefix")
                rows = saved[race.key]
                for c in candidates:
                    view = views[c.family]
                    p, weights, diag = fit_fold(c, view.iloc[:start], labels, view.iloc[start:stop])
                    diagnostics.append(dict(event=race.key, model=c.name, **diag))
                    coefficients.extend(dict(event=race.key, model=c.name, **w) for w in weights)
                    for row, value in zip(rows, p, strict=True):
                        row[c.name] = float(value)
                validate_field(race.roster, rows, names)
            labels.extend(race.outcomes[e.driver][0] for e in race.roster)
            history.append(race.key)
    return saved, folds, diagnostics, coefficients
