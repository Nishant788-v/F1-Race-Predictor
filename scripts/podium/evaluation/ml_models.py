"""Model definitions and whole-field, expanding-window fits for comparison."""

import warnings
from dataclasses import asdict, dataclass
from time import perf_counter

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_selection import VarianceThreshold
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from threadpoolctl import threadpool_limits
from xgboost import XGBClassifier

from podium.evaluation import baseline_engine as engine
from podium.evaluation import logistic_model as logistic

SEEDS = (73017, 73018, 73019)
FOREST = dict(n_estimators=100, bootstrap=True, n_jobs=1, class_weight=None,
              criterion="gini", min_samples_split=2)
BOOST = dict(n_estimators=80, learning_rate=.05, min_child_weight=4, reg_lambda=5.,
             reg_alpha=.1, subsample=.9, colsample_bytree=.8, objective="binary:logistic",
             tree_method="hist", max_bin=64, n_jobs=1, device="cpu", importance_type="gain")


@dataclass(frozen=True)
class Spec:
    family: str
    features: str
    depth: int
    seed: int = SEEDS[0]

    @property
    def name(self):
        main = f"{self.family}_{self.features}_{self.depth}"
        return main if self.seed == SEEDS[0] else f"{main}_seed{self.seed}"

    def parameters(self):
        if self not in TREES:
            raise ValueError("Unknown tree configuration")
        params = dict(max_depth=self.depth, random_state=self.seed)
        if self.family == "forest":
            return dict(FOREST, **params, min_samples_leaf=12 if self.depth == 4 else 6,
                        max_features="sqrt" if self.depth == 4 else .5)
        return dict(BOOST, **params)

    def pipeline(self):
        estimator = RandomForestClassifier if self.family == "forest" else XGBClassifier
        return Pipeline([("impute", SimpleImputer(strategy="median", keep_empty_features=False)),
                         ("varying", VarianceThreshold()), ("model", estimator(**self.parameters()))])


TREES = tuple(Spec("forest", f, d, s) for f in logistic.SETS for d in (4, 6) for s in SEEDS)
TREES += tuple(Spec("boost", f, d) for f in logistic.SETS for d in (2, 3))
BY_NAME = {c.name: c for c in TREES}
PRIMARY = [c for c in TREES if c.seed == SEEDS[0]]


def policy():
    return dict(models={c.name: dict(asdict(c), parameters=c.parameters()) for c in TREES},
                logistic=logistic.configuration(), primary_seed=SEEDS[0],
                preprocessing="fold median, omit empty and constant columns, scale LR only",
                fit="expanding prefix, one refit per GP, one thread, natural prevalence",
                importance="standardized coefficient, normalized impurity reduction or normalized gain")


def training_loss(targets, probabilities, sizes):
    """Same equal-GP weighting as the out-of-fold loss. Diagnostic only."""
    correct = np.where(np.asarray(targets) == 1, probabilities, 1 - probabilities)
    losses = -np.log(np.maximum(correct, 1e-15))
    return float(np.mean(np.add.reduceat(losses, np.cumsum([0] + sizes[:-1])) / sizes))


def fit_event(spec, train, targets, field, sizes):
    """Time the training pipeline and one batch prediction separately from diagnostics."""
    is_lr = isinstance(spec, logistic.Candidate)
    expected = logistic.SETS[spec.family if is_lr else spec.features]
    if tuple(train.columns) != expected or tuple(field.columns) != expected:
        raise ValueError("Unexpected feature set or order")
    pipeline = spec.pipeline()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        warnings.filterwarnings("ignore", message="Skipping features without any observed values.*",
                                category=UserWarning)
        start = perf_counter()
        pipeline.fit(train, targets)
        fitted = perf_counter()
        p = pipeline.predict_proba(field)[:, 1].astype(float)
        predicted = perf_counter()
        in_sample = pipeline.predict_proba(train)[:, 1].astype(float)
        names = pipeline[:-1].get_feature_names_out()
    estimator = pipeline[-1]
    weights = estimator.coef_[0] if is_lr else estimator.feature_importances_
    if not np.isfinite(weights).all() or not np.isfinite(in_sample).all():
        raise ValueError("Invalid fit")
    fit = dict(model=spec.name, columns=len(names),
               empty=int(np.isnan(pipeline[0].statistics_).sum()),
               constant=int((~pipeline[1].get_support()).sum()),
               training_loss=training_loss(targets, in_sample, sizes))
    timing = dict(model=spec.name, fit_ms=(fitted - start) * 1000,
                  predict_ms=(predicted - fitted) * 1000)
    return p, fit, timing, dict(zip(names, map(float, weights), strict=True))


def replay(races, x, settings, specs, validation=False):
    """Save a complete field before releasing that GP to the training prefix."""
    engine.validate_calendar(races, validation)
    logistic.check_matrix(x)
    expected = [(str(r.season), str(r.number), e.driver) for r in races for e in r.roster]
    if x.index.tolist() != expected:
        raise ValueError("Predictors not aligned to approved entrants")
    names = [c.name for c in specs]
    if len(names) != len(set(names)) or not names:
        raise ValueError("Missing or duplicate model")
    saved, folds = engine.replay(races, settings, validation)
    views = {key: x.loc[:, list(columns)] for key, columns in logistic.SETS.items()}
    history, targets, sizes = [], [], []
    fits, times, importance = [], [], []
    with threadpool_limits(limits=1):
        for race in races:
            i = len(targets)
            if race.key in saved:
                fold = folds[len(fits) // len(specs)]
                if (race.key, history, i) != (fold["test"], fold["train"], fold["entries"]):
                    raise ValueError("Incorrect training boundary")
                rows = saved[race.key]
                for c in specs:
                    data = views[c.features if isinstance(c, Spec) else c.family]
                    p, fit, timing, weights = fit_event(c, data.iloc[:i], targets,
                                                        data.iloc[i:i + len(rows)], sizes)
                    for row, prob in zip(rows, p, strict=True):
                        row[c.name] = float(prob)
                    fits.append(dict(event=race.key, **fit))
                    times.append(dict(event=race.key, **timing))
                    importance.extend(dict(event=race.key, model=c.name, feature=k, weight=v)
                                      for k, v in weights.items())
                logistic.validate_field(race.roster, rows, names)
            history.append(race.key)
            sizes.append(len(race.roster))
            targets.extend(race.outcomes[e.driver][0] for e in race.roster)
    return saved, folds, fits, times, importance
