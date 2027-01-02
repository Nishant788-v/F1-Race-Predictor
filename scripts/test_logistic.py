"""Isolation, reproducibility and temporal regression tests for the first fitted model."""

import math
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from podium.evaluation import baseline_engine as engine
import build_ml_dataset as builder
import evaluate_logistic as evaluation
import logistic_gallery as gallery
import logistic_inputs as inputs
from podium.evaluation import logistic_model as model
from podium import ml_dataset as ml


class FitTests(unittest.TestCase):
    def setUp(self):
        self.x = pd.DataFrame(np.arange(80, dtype=float).reshape(10, 8), columns=model.COMPACT)
        self.x.iloc[2, 0] = np.nan
        self.x.iloc[:, 1] = np.nan
        self.x.iloc[:, 2] = 12
        self.y = [1, 0, 0, 1, 0, 1, 0, 0, 0, 0]
        self.field = self.x.iloc[:3].copy()
        self.c = model.BY_NAME["compact_flags_0.1"]

    def test_fold_median_and_scaling_keep_zero(self):
        _, weights, _ = model.fit_fold(self.c, self.x, self.y, self.field)
        form = weights[0]
        self.assertEqual(form["median"], 40.)
        values = self.x.iloc[:, 0].fillna(40)
        self.assertAlmostEqual(form["center"], values.mean())
        self.assertAlmostEqual(form["scale"], values.std(ddof=0))
        self.assertEqual(values.iloc[0], 0.)

    def test_entirely_missing_and_constant(self):
        self.field.iloc[:, 1] = 999
        p, weights, diag = model.fit_fold(self.c, self.x, self.y, self.field)
        self.assertEqual(diag["empty"], [model.COMPACT[1]])
        self.assertIn(model.COMPACT[2], diag["constant"])
        self.assertNotIn(model.COMPACT[1], [w["feature"] for w in weights])
        self.assertIn("missingindicator_avg_points_last_5", [w["feature"] for w in weights])
        self.assertTrue(np.all(np.isfinite(p)))

    def test_test_field_cannot_fit_transformers(self):
        p, w, d = model.fit_fold(self.c, self.x, self.y, self.field)
        self.field.iloc[1:, :] = 1e12
        other, weights, diag = model.fit_fold(self.c, self.x, self.y, self.field)
        self.assertEqual((w, d), (weights, diag))
        self.assertEqual(p[0], other[0])

    def test_schema_rejection(self):
        for bad in (self.x.iloc[:, ::-1], self.x.assign(podium=0), self.x.assign(driver_id="a")):
            with self.assertRaises(ValueError):
                model.fit_fold(self.c, bad, self.y, self.field)

    def test_invalid_numeric(self):
        frame = pd.DataFrame(np.zeros((5, 68)), columns=ml.FEATURES)
        model.check_matrix(frame)
        for invalid in (np.inf, -np.inf, "unavailable"):
            bad = frame.copy()
            bad[ml.FEATURES[0]] = invalid
            with self.assertRaises(ValueError):
                model.check_matrix(bad)

    def test_convergence_and_warning_rejection(self):
        _, _, diag = model.fit_fold(self.c, self.x, self.y, self.field)
        self.assertEqual(diag["warnings"], [])
        self.assertLess(diag["iterations"], model.OPTIONS["max_iter"])
        with patch.dict(model.OPTIONS, max_iter=1), self.assertRaisesRegex(ValueError, "Unconverged"):
            model.fit_fold(self.c, self.x, self.y, self.field)

    def test_reconstruction_including_indicator(self):
        p, w, diag = model.fit_fold(self.c, self.x, self.y, self.field)
        for (_, row), value in zip(self.field.iterrows(), p):
            effects = evaluation.explain(row, w, diag["intercept"], value)
            self.assertEqual(len(effects), len(w))
        with self.assertRaisesRegex(ValueError, "Contributions"):
            evaluation.explain(self.field.iloc[0], w, diag["intercept"], p[0] + .1)

    def test_probability_and_coverage(self):
        roster = [engine.Entrant(d, "a", None) for d in "abc"]
        rows = [dict(driver=d, p=.5) for d in "abc"]
        model.validate_field(roster, rows, ["p"])
        for invalid in [rows[:2], rows[:2] + rows[:1], rows[::-1]]:
            with self.assertRaises(ValueError):
                model.validate_field(roster, invalid, ["p"])
        for value in [math.nan, math.inf, -.01, 1.01, None]:
            with self.assertRaises(ValueError):
                model.validate_field(roster, [dict(rows[0], p=value), *rows[1:]], ["p"])


class SelectionTests(unittest.TestCase):
    def setUp(self):
        self.scores = [dict(event=f"{year}-{r:02}", model=c.name, log_loss=c.C, brier=.1)
                       for year, n in [(2023, 22), (2024, 24)] for r in range(1, n + 1) for c in model.GRID]

    def test_no_validation_selection_or_partial_scores(self):
        selected = evaluation.choose(self.scores)
        self.assertEqual(selected["primary"], "compact_0.001")
        for scores in [self.scores[:-1], self.scores + [self.scores[0]],
                       self.scores + [dict(self.scores[0], event="2025-01", log_loss=0)]]:
            with self.assertRaises(ValueError):
                evaluation.choose(scores)

    def test_freeze_integrity_even_after_rehash(self):
        frozen = evaluation.choose(self.scores)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "per_race.csv").write_bytes(evaluation.base.csv_bytes(self.scores))
            for selected in [frozen, dict(frozen, primary="full_10")]:
                (root / "frozen.json").write_bytes(ml.json_bytes(selected))
                files = {name: ml.common.digest((root / name).read_bytes()) for name in ["per_race.csv", "frozen.json"]}
                meta = dict(stage="development", code=evaluation.configuration_hashes(), outputs=files)
                (root / "experiment.json").write_bytes(ml.json_bytes(meta))
                if selected == frozen:
                    self.assertEqual(evaluation.read_freeze(root)["primary"], frozen["primary"])
                else:
                    with self.assertRaisesRegex(ValueError, "Frozen model"):
                        evaluation.read_freeze(root)

    def test_paired_intervals_use_same_events(self):
        rows = [dict(event=str(i), model=m, log_loss=i + v, brier=i + v, correct=i + v)
                for i in range(10) for m, v in [("a", .5), ("b", 0), ("driver_5", 0), ("form", 0)]]
        intervals = evaluation.paired(rows, "a", ["a", "b"])
        self.assertEqual({r["block"] for r in intervals}, {1, 4})
        self.assertTrue(all(r["low"] == r["high"] == .5 for r in intervals))

    def test_diagnostic_fallback_preserves_predictions(self):
        rows = [dict(event="2023-01", driver=str(n), model=.01 if n < 4 else .99)
                for n in range(8)]
        labels = [dict(row, podium=y) for row, y in zip(rows, [0, 0, 1, 0, 1, 1, 0, 1])]
        data = dict(predictions=rows, forecasts=labels,
                    metrics={"scores": {"model": {"slope": None, "correct": 1.5}}})
        before = ml.json_bytes(data)
        table = gallery.development_diagnostics(data, {"development": [{"name": "model"}]})
        self.assertAlmostEqual(float(table.decode().splitlines()[1].split(",")[2]), math.log(3) / math.log(99))
        self.assertEqual(ml.json_bytes(data), before)


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as folder:
            dataset = Path(folder) / "dataset"
            builder.build(dataset)
            cls.races, _ = engine.load_races(directory=dataset)
            cls.x, cls.raw = inputs.modeling_inputs(cls.races, False, dataset)
            with patch.object(inputs, "AUDIT", Path(folder) / "audit"):
                cls.audit = inputs.reconcile(dataset)
        cls.settings = {"driver": [5], "constructor": [5]}
        cls.candidates = [model.BY_NAME["full_0.01"]]
        cls.result = model.replay(cls.races, cls.x, cls.settings, cls.candidates)

    def test_eligible_history_reconciles(self):
        self.assertEqual(self.audit["differences"], dict(cells=346, rows=38, columns=43))
        self.assertEqual(self.audit["by_withdrawal"], dict(mick_schumacher=53, stroll=293))
        self.assertEqual(self.audit["eligible_replay"]["mismatches"], 0)
        self.assertEqual(self.audit["by_feature"]["avg_points_last_5"], 2)
        self.assertEqual(self.x.loc[("2023", "17", "stroll"), "avg_points_last_5"], .6)
        self.assertEqual(self.x.loc[("2023", "18", "stroll"), "avg_points_last_5"], .4)
        self.assertEqual(self.x.shape, (1357, 68))

    def test_real_current_and_future_feature_mutation(self):
        changed = self.raw.copy()
        race = ml.audit.races(changed)[32]
        ml.audit.change_results(changed, race)
        values, _ = inputs.rebuild(changed)
        end = race[-1] + 1
        np.testing.assert_allclose(self.x.iloc[:end].to_numpy(), values[:end], rtol=0, atol=1e-12, equal_nan=True)
        self.assertTrue(ml.audit.differences(self.x.to_numpy()[end:], values[end:])[2].any())

    def test_current_and_future_outcomes_and_future_extremes(self):
        races = self.races.copy()
        for i in (32, 54):
            race = races[i]
            results = list(race.outcomes.values())
            races[i] = replace(race, outcomes={d: (results[j - 1][0], p)
                                               for j, (d, (_, p)) in enumerate(race.outcomes.items())})
        x = self.x.copy()
        x.iloc[-1, :] = 1e10
        saved, folds, diagnostics, weights = model.replay(races, x, self.settings, self.candidates)
        before, original_folds, fits, coefficients = self.result
        self.assertEqual(folds, original_folds)
        for race in races[22:33]:
            self.assertEqual(before[race.key], saved[race.key])
        self.assertEqual(diagnostics[:11], fits[:11])
        self.assertEqual([w for w in weights if w["event"] <= races[32].key],
                         [w for w in coefficients if w["event"] <= races[32].key])
        self.assertNotEqual(saved[races[33].key], before[races[33].key])

    def test_deterministic_replay(self):
        result = model.replay(self.races, self.x, self.settings, self.candidates)
        self.assertEqual(self.result, result)
        saved, folds, diagnostics, _ = result
        self.assertEqual((len(saved), len(folds), sum(map(len, saved.values()))), (46, 46, 918))
        self.assertEqual(folds[0]["entries"], 439)
        self.assertEqual(len(diagnostics[0]["empty"]), 9)

    def test_locked_or_invalid_inputs_rejected(self):
        future = replace(self.races[-1], season=2026, partition="locked_evaluation")
        for races, x in [(self.races + [future], self.x), (self.races, self.x.iloc[::-1]),
                         (self.races, self.x.assign(grid=4)), (self.races, self.x.iloc[:, ::-1])]:
            with self.assertRaises(ValueError):
                model.replay(races, x, self.settings, self.candidates)


if __name__ == "__main__":
    unittest.main()
