"""Reviewed local V0.7.3 forecast artifacts. No predictions or scores embedded."""

VERSION = "0.7.4"
MIN_RACES = 16
EPS = 1e-12
MASS_TOL = 1e-10
BLOCK = 4
GRID_K = 5
DEV_K = (0.5, 1, 2)
FAMILIES = ("logistic", "forest", "boost")
TRANSFORMS = ("platt", "temperature")
POLICY = {
    "version": VERSION,
    "selection": "nested GP log loss then Brier, freeze at end of 2024",
    "calibration": "expanding resolved outer forecasts, refit per GP",
    "minimum": MIN_RACES,
    "fallback": "identity",
    "isotonic": "deferred: under 1000 entries and 200 positives in development",
    "promotion": "both paired loss upper bounds below zero and lower Brier vs raw",
    "field": "20 unique eligible, no coverage or DNS uncertainty",
    "epsilon": EPS,
    "mass_tolerance": MASS_TOL,
    "block": BLOCK,
    "grid": GRID_K,
    "development_only": DEV_K,
    "availability": "retrospective proxy, recorded grid diagnostic only",
}
# Original and architecture replays agree byte-for-byte on these inputs.
PINS = {
    "logistic-v0.7.3/development/predictions.csv": "df9b46b48177fb7646b22da8dc9ba2c3767b9d425f1cdc80a35d0e6528ca4ee3",
    "model-comparison-v0.7.3/development/predictions.csv": "bdd9661af16c8349d5746fbfdb3946962af2fbc3b45e273dfc4d0d861858a855",
    "model-comparison-v0.7.3/validation/predictions.csv": "3a0489d0487e402849eeeda3b0183fc02fb7d06b90c00ec9ae12845d8b015e59",
    "model-comparison-v0.7.3/development/folds.json": "8b058608f354cedeb4025732d068ea2a5e8852d9482eec3be3c02731ff5df713",
    "model-comparison-v0.7.3/validation/folds.json": "0c2f5bf0927e45665a758868b78c2bcba9ef554ce96da039cf7712596f76bb8c",
}
