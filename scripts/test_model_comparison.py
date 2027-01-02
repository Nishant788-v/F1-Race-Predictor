"""Regression checks that run from source without local experiment artifacts."""

import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from podium.evaluation import baseline_engine as engine
from podium.evaluation import baseline_metrics as metrics
import build_ml_dataset as builder
import compare_models as comparison
import logistic_inputs as inputs
from podium.evaluation import logistic_model as logistic
from podium.evaluation import ml_models as models
import model_gallery as gallery
from evaluate_baselines import csv_bytes
from podium.features.common import digest
from podium.ml_dataset import json_bytes

SPECS = [models.BY_NAME[key] for key in ("forest_compact_4", "boost_compact_2")]


class TreeFitTests(unittest.TestCase):
    def setUp(self):
        self.x = pd.DataFrame(np.arange(800, dtype=float).reshape(100, 8), columns=logistic.COMPACT)
        self.x.iloc[0, 0] = np.nan
        self.x.iloc[:, 1] = np.nan
        self.x.iloc[:, 2] = 0
        self.y = ([0] * 17 + [1] * 3) * 5
        self.field = self.x.iloc[:4].copy()
        self.field.iloc[0] = np.nan

    def test_cold_start_fold_local_imputation(self):
        for spec in SPECS:
            imputer = spec.pipeline()[0].fit(self.x)
            self.assertEqual(imputer.statistics_[0], 400.)
            p, fit, _, weights = models.fit_event(spec, self.x, self.y, self.field, [20] * 5)
            self.assertTrue(np.all((p >= 0) & (p <= 1)))
            self.assertEqual((fit["empty"], fit["constant"], fit["columns"]), (1, 1, 6))
            changed = self.field.copy()
            changed.iloc[1:] = 1e8
            other, repeat, _, w = models.fit_event(spec, self.x, self.y, changed, [20] * 5)
            self.assertEqual((fit, weights, p[0]), (repeat, w, other[0]))

    def test_deterministic_seed_and_settings(self):
        for spec in SPECS:
            self.assertEqual(spec.parameters()["random_state"], 73017)
            runs = [models.fit_event(spec, self.x, self.y, self.field, [20] * 5) for _ in range(2)]
            np.testing.assert_array_equal(runs[0][0], runs[1][0])
            self.assertEqual(runs[0][3], runs[1][3])
        with self.assertRaises(ValueError):
            replace(SPECS[0], depth=99).pipeline()

    def test_no_identity_or_reordered_columns(self):
        for x in [self.x.assign(driver_id=2), self.x.assign(podium=1), self.x.iloc[:, ::-1]]:
            with self.assertRaises(ValueError):
                models.fit_event(SPECS[0], x, self.y, self.field, [20] * 5)

    def test_loss_weights_races_equally(self):
        self.assertAlmostEqual(models.training_loss([1, 0, 0], np.array([.8, .5, .5]), [1, 2]),
                               -(np.log(.8) + np.log(.5)) / 2)

    def test_tied_auc_and_ranking(self):
        scores = [dict(event="gp", model="equal", correct=1.5, perfect=.05,
                       log_loss=.7, brier=.25, mass=3)]
        details = [dict(event="gp", equal=.5, podium=y) for y in (0, 1) * 3]
        score = comparison.summarize(scores, details, ["equal"])["scores"]["equal"]
        for k in ("auc", "average_precision", "precision_at_3"):
            self.assertEqual(score[k], .5)
        self.assertEqual(metrics.ranking([.5] * 6, [0, 1] * 3), dict(correct=1.5, perfect=.05))


class FreezeTests(unittest.TestCase):
    def setUp(self):
        self.lr = dict(primary="full_0.01", finalists=["full_0.01"])
        self.rows = [dict(model=c.name, event=e, log_loss=.3, brier=.1)
                     for c in models.PRIMARY for e in comparison.DEVELOPMENT]

    def test_secondary_seeds_cannot_select(self):
        extra = [dict(r, model="forest_full_6_seed73019", log_loss=0) for r in self.rows[:46]]
        frozen = comparison.select(self.rows + extra, self.lr)
        self.assertEqual(frozen["selected"], dict(logistic="full_0.01", forest="forest_compact_4",
                                                  boost="boost_compact_2"))
        self.assertEqual(len(comparison.candidates(self.lr, frozen)), 5)

    def test_no_partial_duplicate_invalid_or_later_folds(self):
        for rows in [self.rows[1:], self.rows[::-1], self.rows + self.rows[:1],
                     [dict(self.rows[0], brier=np.nan)] + self.rows[1:],
                     self.rows + [dict(self.rows[0], event="2025-01")],
                     self.rows + [dict(self.rows[0], event="2026-01")]]:
            with self.assertRaises(ValueError):
                comparison.select(rows, self.lr)

    def test_freeze_reconstruction_and_tamper_detection(self):
        frozen = comparison.select(self.rows, self.lr)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "development"
            files = dict.fromkeys(comparison.DETERMINISTIC, b"")
            files["per_race.csv"] = csv_bytes(self.rows)
            files["frozen.json"] = json_bytes(frozen)
            files["conditions.json"] = json_bytes(comparison.conditions())

            def write():
                meta = dict(stage=folder.name, outputs={k: digest(v) for k, v in files.items()})
                comparison.publish_reports(folder, {**files, "manifest.json": json_bytes(meta)})

            write()
            self.assertEqual(comparison.read_freeze(folder, self.lr), frozen)
            with patch.dict(models.BOOST, n_estimators=10), self.assertRaisesRegex(ValueError, "settings"):
                comparison.read_freeze(folder, self.lr)
            (folder / "predictions.csv").write_bytes(b"new")
            with self.assertRaisesRegex(ValueError, "checksum"):
                comparison.read_freeze(folder, self.lr)
            frozen["selected"]["boost"] = "boost_full_3"
            files["frozen.json"] = json_bytes(frozen)
            write()
            with self.assertRaisesRegex(ValueError, "frozen"):
                comparison.read_freeze(folder, self.lr)

    def test_reference_alignment_and_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            row = dict(event="2023-01", driver="a", equal=.15, driver_5=.25, constructor_5=.2, form=None)
            data = csv_bytes([row])
            (folder / "predictions.csv").write_bytes(data)
            (folder / "frozen.json").write_bytes(json_bytes(self.lr))
            (folder / "experiment.json").write_text(json.dumps({"outputs": {"predictions.csv": digest(data)}}))
            self.assertEqual(comparison.check_reference([row], [], folder, self.lr), digest(data))
            for bad in (dict(row, equal=.2), dict(row, driver="b"), dict(row, form=0)):
                with self.assertRaises(ValueError):
                    comparison.check_reference([bad], [], folder, self.lr)
            (folder / "predictions.csv").write_bytes(b"")
            with self.assertRaisesRegex(ValueError, "ledger"):
                comparison.check_reference([row], [], folder, self.lr)


class ComparisonReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            dataset = Path(tmp) / "data"
            builder.build(dataset)
            cls.races, _ = engine.load_races(directory=dataset)
            cls.x, _ = inputs.modeling_inputs(cls.races, False, dataset)
        cls.settings = {"driver": [5], "constructor": [5]}

    def test_rebuild_development_reports_from_temporary_snapshot(self):
        # A reduced registry exercises the actual writer without any prebuilt forecasts.
        lr = logistic.BY_NAME["full_0.01"]
        choice = dict(primary=lr.name, finalists=[lr.name])
        ledgers, *_ = logistic.replay(self.races, self.x, self.settings, [lr])
        payload = csv_bytes([row for field in ledgers.values() for row in field])
        with tempfile.TemporaryDirectory() as tmp, patch.object(models, "PRIMARY", SPECS), \
                patch.object(models, "TREES", SPECS), patch.dict(models.FOREST, n_estimators=5), \
                patch.dict(models.BOOST, n_estimators=5):
            folder = Path(tmp)
            (folder / "predictions.csv").write_bytes(payload)
            (folder / "frozen.json").write_bytes(json_bytes(choice))
            (folder / "experiment.json").write_bytes(json_bytes({"outputs": {"predictions.csv": digest(payload)}}))
            args = (self.races, self.x, self.settings, choice, None, folder)
            files, times, sha = comparison.assemble(*args)
            self.assertEqual(sha, digest(payload))
            self.assertEqual(set(files), comparison.DETERMINISTIC)
            self.assertEqual(len(times), 46 * 3)
            self.assertEqual(files, comparison.assemble(*args)[0])
            report = json.loads(files["metrics.json"])
            self.assertEqual((report["events"], report["entries"], report["positives"]), (46, 918, 138))
            self.assertEqual(set(report["seasons"]), {"2023", "2024"})
            self.assertEqual(set(report["field_size"]), {"19", "20"})
            selected = [lr.name, *(spec.name for spec in SPECS)]
            self.assertEqual(gallery.score_table(report, selected, "Test").count("<tr>"), 8)
            self.assertIn(b"<svg", gallery.uncertainty([report, report], selected))

    def test_current_and_future_mutation_preserves_earlier_predictions(self):
        races = self.races.copy()
        for i in (30, 50):
            outcomes = races[i].outcomes
            labels = [y for y, _ in outcomes.values()]
            races[i] = replace(races[i], outcomes={d: (labels[j - 1], points)
                                                  for j, (d, (_, points)) in enumerate(outcomes.items())})
        x = self.x.copy()
        x.iloc[-1] = 1e9
        # Small trees keep the unit test quick. The real experiment repeats the complete grid.
        with patch.dict(models.FOREST, n_estimators=5), patch.dict(models.BOOST, n_estimators=5):
            original, folds, fits, _, weights = models.replay(self.races, self.x, self.settings, SPECS)
            changed, boundaries, refits, _, new = models.replay(races, x, self.settings, SPECS)
        self.assertEqual((len(original), sum(map(len, original.values()))), (46, 918))
        self.assertEqual(folds, boundaries)
        self.assertEqual(folds[0]["entries"], 439)
        for r in races[22:31]:
            self.assertEqual(original[r.key], changed[r.key])
            self.assertEqual(len(original[r.key]), len(r.roster))
        self.assertEqual(fits[:18], refits[:18])
        self.assertEqual(*[[v for v in records if v["event"] <= races[30].key] for records in (weights, new)])
        self.assertNotEqual(fits[18:], refits[18:])

    def test_locked_calendar_or_misaligned_features(self):
        future = replace(self.races[-1], season=2026, partition="locked_evaluation")
        for races, x in [(self.races + [future], self.x), (self.races[:-1], self.x),
                         (self.races, self.x.iloc[::-1]), (self.races, self.x.assign(grid=1)),
                         (self.races, self.x.assign(avg_points_last_5=np.inf))]:
            with self.assertRaises(ValueError):
                models.replay(races, x, self.settings, SPECS)
        with self.assertRaises(ValueError):
            models.replay(self.races, self.x, self.settings, SPECS * 2)

    def test_reject_bad_probabilities_and_length(self):
        for prob in (np.nan, 1.01, -1., np.inf):
            with patch.object(models, "fit_event", return_value=(np.full(20, prob), {}, {}, {})):
                with self.assertRaisesRegex(ValueError, "probability"):
                    models.replay(self.races, self.x, self.settings, SPECS)
        with patch.object(models, "fit_event", return_value=([.1], {}, {}, {})), self.assertRaises(ValueError):
            models.replay(self.races, self.x, self.settings, SPECS)


if __name__ == "__main__":
    unittest.main()
