"""Transforms for held-out marginals. No training matrix or current labels accepted."""

from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logit

from podium.snapshots.v074 import EPS, MASS_TOL, MIN_RACES, TRANSFORMS


def checked(values):
    p = np.asarray(values, dtype=float)
    if p.ndim != 1 or not p.size or not np.all((p >= 0) & (p <= 1)):
        raise ValueError("Expected finite probabilities in [0, 1]")
    return p


def logits(p):
    return logit(np.clip(checked(p), EPS, 1 - EPS))


def adjust(values, complete):
    p = checked(values)
    if not complete:
        return p.copy()
    if len(p) <= 3:
        raise ValueError("Cannot constrain a field of three or fewer")
    z = logits(p)
    low, high = -80., 80.
    for _ in range(100):
        offset = (low + high) / 2
        q = expit(z + offset)
        residual = q.sum() - 3
        if abs(residual) <= MASS_TOL:
            if (np.diff(q[np.argsort(p)]) < 0).any():
                raise ArithmeticError("Ranking inversion")
            return q
        if residual < 0:
            low = offset
        else:
            high = offset
    raise ArithmeticError("Field offset failed to converge")


def fit(method, probabilities, labels):
    """Positive inverse temperature. Platt also learns a free intercept."""
    if method not in TRANSFORMS:
        raise ValueError("Unexpected calibration method")
    x = logits(probabilities)
    y = np.asarray(labels)
    if x.shape != y.shape or not np.isin(y, [0, 1]).all():
        raise ValueError("Invalid calibration targets")
    if np.ptp(x) < EPS or len(np.unique(y)) < 2:
        return None

    def objective(params):
        z = params[0] + params[1] * x
        error = expit(z) - y
        return np.sum(np.logaddexp(0, z) - y * z), [error.sum(), error @ x]

    bounds = [(-10., 10.) if method == "platt" else (0., 0.), (0.05, 10.)]
    result = minimize(objective, [0., 1.], jac=True, bounds=bounds,
                      method="L-BFGS-B", options={"ftol": 1e-13})
    if not result.success or not np.isfinite(result.x).all():
        raise ArithmeticError(result.message)
    return tuple(map(float, result.x))


@dataclass
class History:
    events: list = field(default_factory=list)
    predictions: list = field(default_factory=list)
    labels: list = field(default_factory=list)

    def check(self, event):
        if not "2023-01" <= event < "2026" or self.events and event <= self.events[-1]:
            raise ValueError("Locked or non-chronological calibration event")

    def forecast(self, event, values, complete):
        self.check(event)
        p = checked(values)
        result = {"raw": p}
        audit = dict(through=self.events[-1] if self.events else None,
                     races=len(self.events), entries=len(self.labels), adjusted=complete)
        for method in TRANSFORMS:
            params = (fit(method, self.predictions, self.labels)
                      if len(self.events) >= MIN_RACES else None)
            audit[method] = params
            result[method] = p if params is None else expit(params[0] + params[1] * logits(p))
        for name, values in list(result.items()):
            result[name + "_field"] = adjust(values, complete)
        return result, audit

    def resolve(self, event, values, labels):
        self.check(event)
        p = checked(values)
        if len(p) != len(labels) or sum(labels) != 3 or not set(labels) <= {0, 1}:
            raise ValueError("Expected resolved whole GP")
        self.events.append(event)
        self.predictions.extend(p.tolist())
        self.labels.extend(labels)
