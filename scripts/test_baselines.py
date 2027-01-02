"""Regression tests for chronological evaluation and probability diagnostics."""

import json
import math
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from podium.evaluation import baseline_engine as engine
from podium.evaluation import baseline_metrics as metrics
import build_ml_dataset as builder
import evaluate_baselines as run
from podium import ml_dataset as ml


class MetricTests(unittest.TestCase):
    def test_equal_field_uniform_tie(self):
        for n in (19, 20):
            scores = metrics.ranking([3 / n] * n, [1] * 3 + [0] * (n - 3))
            self.assertAlmostEqual(scores["correct"], 9 / n)
            self.assertAlmostEqual(scores["perfect"], 1 / math.comb(n, 3))

    def test_tied_boundary_and_missing_scores(self):
        self.assertEqual(metrics.ranking([5, 4, 4, 4, None], [1, 1, 1, 0, 0]),
                         dict(correct=1 + 4 / 3, perfect=1 / 3))
        self.assertEqual(metrics.ranking([None, 0, 1, 2], [0, 1, 1, 1]), dict(correct=3, perfect=1))
        self.assertEqual(metrics.ranking([1, 2, 2, 2], [1, 1, 0, 1]), dict(correct=2, perfect=0))

    def test_pr_ties_and_loss(self):
        self.assertEqual(metrics.average_precision([(0.1, 1), (0.1, 0)]), .5)
        self.assertAlmostEqual(metrics.average_precision([(.6, 1), (.5, 0), (.4, 1)]), 5 / 6)
        self.assertAlmostEqual(metrics.loss(0, .9), -math.log(.1))
        self.assertEqual(metrics.loss(1, 1.), 0)
        self.assertTrue(math.isfinite(metrics.loss(1, 0)))

    def test_calibration_identity_and_degenerate_case(self):
        pairs = [(.25, y) for y in (1, 0, 0, 0)] + [(.75, y) for y in (0, 1, 1, 1)]
        self.assertEqual(metrics.calibration(pairs), (0., 1.))
        self.assertEqual(metrics.calibration(pairs[:4]), (None, None))
        self.assertEqual(metrics.reliability([(1., 0)])[0]["upper"], 1.)
        intercept, slope = metrics.calibration([(.1 if p < .5 else .9, y) for p, y in pairs])
        self.assertAlmostEqual(intercept, 0)
        self.assertAlmostEqual(slope, .5)

    def test_paired_whole_event_intervals(self):
        scores = [dict(model=m, event=e, correct=v + offset)
                  for e, v in [("A", 0.), ("B", 2.)] for m, offset in [("a", 0.), ("b", .5)]]
        ci = metrics.intervals(scores, ["a", "b"])[0]
        self.assertEqual((ci["races"], ci["low"], ci["high"]), (2, .5, .5))

    def test_race_weighting(self):
        scores = [dict(event=e, model="equal", correct=1, perfect=0, log_loss=x, brier=x, mass=3)
                  for e, x in [("a", .1), ("b", .3)]]
        rows = [dict(event=e, equal=.5, podium=0) for e in ("a", "a", "b")]
        report = metrics.summarize(scores, rows, ["equal"])["scores"]["equal"]
        self.assertAlmostEqual(report["log_loss"], .2)
        self.assertEqual(report["skill"], 0)


class ChronologyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # A checkout has no published ML artifacts. Exercise the actual builder
        # without depending on or replacing a developer's local snapshot.
        with tempfile.TemporaryDirectory() as folder:
            dataset = Path(folder) / "dataset"
            builder.build(dataset)
            cls.races, cls.manifest = engine.load_races(validation=True, directory=dataset)
        cls.dev = cls.races[:68]
        cls.saved, cls.folds = engine.replay(cls.dev, run.GRID)
        cls.files, cls.frozen, cls.summary = run.experiment(cls.dev, cls.manifest)

    def test_boundaries_and_complete_fields(self):
        self.assertEqual((len(self.folds), sum(map(len, self.saved.values()))), (46, 918))
        for i, fold in enumerate(self.folds, 22):
            self.assertEqual(fold["train"], [r.key for r in self.dev[:i]])
            self.assertEqual(fold["test"], self.dev[i].key)
            self.assertEqual({r["driver"] for r in self.saved[fold["test"]]},
                             {e.driver for e in self.dev[i].roster})
        self.assertEqual(self.saved["2024-03"][0]["equal"], 3 / 19)
        self.assertEqual(self.saved["2023-15"][0]["equal"], 3 / 19)
        self.assertEqual(self.saved["2023-01"][0]["equal"], 3 / 20)

    def test_current_and_future_mutation_isolation(self):
        for i in (22, 40, 67):
            race = self.dev[i]
            labels = list(race.outcomes.values())
            shifted = dict(zip(race.outcomes, labels[1:] + labels[:1]))
            changed = self.dev.copy()
            changed[i] = replace(race, outcomes=shifted)
            # Synthetic later form values differ from the frozen source after mutation.
            replay, _ = engine.replay(changed, run.GRID, check_form=False)
            for event in self.dev[22:i + 1]:
                self.assertEqual(replay[event.key], self.saved[event.key])
            if i < 67:
                self.assertNotEqual(replay[self.dev[i + 1].key], self.saved[self.dev[i + 1].key])

    def test_history_prior_isolation(self):
        for fold in self.folds:
            self.assertEqual(fold["positives"], len(fold["train"]) * 3)
            for row in self.saved[fold["test"]]:
                self.assertEqual(row["prior"], fold["positives"] / fold["entries"])
        self.assertEqual(self.folds[0]["entries"], 439)
        self.assertEqual(self.folds[1]["entries"], 459)

    def test_reject_missing_reordered_or_cross_partition_fields(self):
        for wrong in (self.dev[:-1], self.dev[::-1], self.races,
                      [replace(self.dev[0], partition="validation"), *self.dev[1:]]):
            with self.assertRaises(ValueError):
                engine.replay(wrong, run.GRID)

    def test_locked_season_isolation(self):
        fake = replace(self.races[-1], season=2026, partition="locked_evaluation")
        with self.assertRaises(ValueError):
            engine.replay(self.races + [fake], run.GRID, validation=True)
        with self.assertRaises(ValueError):
            engine.History().resolve(fake)
        with self.assertRaises(ValueError):
            metrics.evaluate([fake], {fake.key: []}, ["equal"])
        self.assertEqual({r.season for r in self.races}, {2022, 2023, 2024, 2025})

    def test_selection_is_development_only(self):
        scores, _ = metrics.evaluate(self.dev, self.saved, engine.model_names(run.GRID))
        with self.assertRaises(ValueError):
            run.select(scores + [dict(scores[0], event="2025-01")])
        with self.assertRaises(ValueError):
            run.select(scores[:-2])
        self.assertEqual(run.select(scores), self.frozen)
        files, settings, result = run.experiment(self.races, self.manifest, self.frozen)
        self.assertEqual(settings, self.frozen)
        self.assertEqual((result["events"], result["entries"]), (24, 479))
        self.assertEqual(json.loads(files["folds.json"])[0]["entries"], 1357)
        self.assertNotIn(b"2026-", files["predictions.csv"])

    def test_invalid_freeze_blocks_validation(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "development"
            target.mkdir()
            for name, raw in self.files.items():
                (target / name).write_bytes(raw)
            (target / "frozen.json").write_bytes(b"{}")
            with patch.object(engine, "load_races", return_value=(self.dev, self.manifest)) as loader:
                with self.assertRaisesRegex(ValueError, "frozen"):
                    run.run(True, target.parent)
                loader.assert_called_once_with()

    def test_rookie_and_new_team_fallback(self):
        r = next(r for r in self.saved["2024-02"] if r["driver"] == "bearman")
        self.assertIsNone(r["form"])
        self.assertEqual(r["driver_5"], r["prior"])
        self.assertEqual(r["constructor_5"], engine.rate(30, 90, r["prior"], 5))
        new = next(r for r in self.saved["2024-01"] if not r["constructor_entries"])
        self.assertEqual(new["constructor_5"], new["prior"])

    def test_transfer_and_teammate_history(self):
        rows = [r for r in self.saved["2023-01"] if r["constructor"] == "aston_martin"]
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["constructor_5"], rows[1]["constructor_5"])
        alonso = next(r for r in rows if r["driver"] == "alonso")
        self.assertTrue(alonso["transfer"])
        self.assertEqual(alonso["previous_team"], "alpine")
        self.assertEqual((alonso["driver_entries"], alonso["constructor_entries"]), (22, 44))
        # Melbourne had one Williams entrant, so the team gained just one entry.
        counts = [next(r["constructor_entries"] for r in self.saved[e] if r["constructor"] == "williams")
                  for e in ("2024-03", "2024-04")]
        self.assertEqual(counts[1] - counts[0], 1)

    def test_eligible_form_and_raw_mass(self):
        corrected = [(e, r["driver"]) for e, rows in self.saved.items() for r in rows
                     if r["archived_form"] != r["form"]]
        self.assertEqual(corrected, [("2023-17", "stroll"), ("2023-18", "stroll")])
        self.assertNotAlmostEqual(sum(r["driver_5"] for r in self.saved["2023-01"]), 3)

    def test_missing_duplicate_and_invalid_forecasts(self):
        race = self.dev[22]
        rows = list(self.saved[race.key])
        for candidate in (rows[:-1], rows[1:] + rows[1:2], rows + rows[:1]):
            with self.assertRaises(ValueError):
                engine.validate_predictions(race.roster, candidate, run.GRID)
        for value in (-.01, 1.01, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                engine.validate_predictions(race.roster, [dict(rows[0], driver_5=value), *rows[1:]], run.GRID)

    def test_corrupted_dataset(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            for name in ml.FILES:
                (path / name).write_bytes(self.files.get(name, b""))
            (path / "manifest.json").write_bytes(ml.json_bytes({"artifact_sha256": {"context.csv": "bad"}}))
            with self.assertRaisesRegex(ValueError, "Checksum"):
                engine.load_races(directory=path)

    def test_artifact_determinism(self):
        files, _, _ = run.experiment(self.dev, self.manifest)
        self.assertEqual(files, self.files)
        self.assertNotIn(b"podium,", files["predictions.csv"].splitlines()[0])
        for key, digest in json.loads(files["experiment.json"])["sha256"].items():
            self.assertEqual(ml.common.digest(files[key]), digest)


if __name__ == "__main__":
    unittest.main()
