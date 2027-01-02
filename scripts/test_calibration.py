"""Source-only checks. No saved forecasts or historical evaluation required."""

import tempfile
import unittest
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

import evaluate_calibration as study
from podium.evaluation import baseline_engine as engine, baseline_metrics as metrics
from podium.evaluation import calibration as cal, grid_diagnostic as grid, held_out, robustness
from podium.evaluation import logistic_model as logistic
from podium.snapshots import v074


class GridTests(unittest.TestCase):
    def setUp(self):
        self.state = grid.Slots()
        for slot, y in enumerate([1, 1, 0, 1, 0], 1):
            self.state.resolve(slot, False, y)

    def test_same_prior_and_unseen(self):
        self.assertEqual(self.state.forecast(8, False, [5])["grid_5"], .6)
        self.assertAlmostEqual(self.state.forecast(1, False, [5])["grid_5"], 4/6)

    def test_strength(self):
        result = self.state.forecast(3, False, [1, 2, 5])
        self.assertLess(result["grid_1"], result["grid_2"])
        self.assertLess(result["grid_2"], result["grid_5"])

    def test_zero_is_category_and_ranks_last(self):
        self.state.resolve(0, True, 0)
        result = self.state.forecast(0, True, [5])
        self.assertIsNone(result["direct"])
        self.assertEqual(result["grid_clean"], .5)
        self.assertAlmostEqual(result["grid_5"], 2.5/6)

    def test_slot_flags(self):
        reasons = grid.inspect([0, 1, 1, 5])
        self.assertTrue(reasons[0]["zero"])
        self.assertTrue(reasons[1]["duplicate"] and reasons[2]["duplicate"])
        self.assertTrue(reasons[3]["outside"])

    def test_invalid(self):
        for slots in ([], [-1], [1.3], [None], [True]):
            with self.assertRaises(ValueError):
                grid.inspect(slots)

    def test_direct_boundary_tie(self):
        values = [self.state.forecast(x, False, [5])["direct"] for x in [1, 3, 2, 3, 0]]
        self.assertEqual(metrics.ranking(values, [1, 1, 1, 0, 0]), dict(correct=2.5, perfect=.5))

    def test_no_grid_leakage(self):
        self.assertNotIn("grid", study.ml.FEATURES)
        self.assertEqual(len(study.ml.FEATURES), 68)
        with self.assertRaises(ValueError):
            logistic.check_matrix(pd.DataFrame(columns=[*study.ml.FEATURES, "grid"]))

    def test_duplicate_grid_record(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder)/"grid.csv"
            source.write_text("season,round,driver_id,grid\n2023,1,d,2\n2023,1,d,3\n")
            with patch.object(grid, "SOURCE", source), self.assertRaises(ValueError):
                grid.read_grid([engine.Race(2023, 1, "", "", "train", (), {})])

    def test_whole_field_before_update(self):
        entrants = tuple(engine.Entrant(d, "a", None) for d in "abcd")
        races = [engine.Race(y, 1, "", "", "train", entrants,
                             {e.driver: (int(e.driver != "d"), 0) for e in entrants})
                 for y in (2022, 2023)]
        slots = {r.key: dict.fromkeys("abcd", 1) for r in races}
        with patch.object(grid, "validate_calendar"), patch.object(grid, "read_grid", return_value=slots):
            results, _ = grid.replay(races, False)
            self.assertEqual({v["grid_5"] for v in results["2023-01"].values()}, {.75})


class TransformTests(unittest.TestCase):
    p = [.8, .65, .55, .25, .1]
    y = [1, 0, 1, 1, 0]

    def test_constraint_and_order(self):
        p = [.91, .17, .17, .009, .08]
        q = cal.adjust(p, True)
        self.assertAlmostEqual(q.sum(), 3, delta=v074.MASS_TOL)
        np.testing.assert_array_equal(np.argsort(p), np.argsort(q))
        self.assertEqual(q[1], q[2])
        self.assertLess(np.ptp(cal.logits(q) - cal.logits(p)), 1e-9)

    def test_extremes(self):
        for p in [[0]*20, [1]*20, [0, 1, 0, 1, 1e-30]]:
            q = cal.adjust(p, True)
            self.assertTrue(np.all(np.isfinite(q) & (q >= 0) & (q <= 1)))
            self.assertAlmostEqual(q.sum(), 3, delta=v074.MASS_TOL)

    def test_skip_short(self):
        np.testing.assert_array_equal(cal.adjust(self.p, False), self.p)
        with self.assertRaises(ValueError):
            cal.adjust([.1]*3, True)

    def test_bad_probabilities(self):
        for p in ([], [np.nan], [np.inf], [-.01], [1.1]):
            with self.assertRaises(ValueError):
                cal.adjust(p, False)

    def test_insufficient(self):
        bank = cal.History()
        for n in range(1, v074.MIN_RACES):
            bank.resolve(f"2023-{n:02}", self.p, self.y)
        forecasts, audit = bank.forecast("2023-16", self.p, False)
        self.assertIsNone(audit["temperature"])
        np.testing.assert_array_equal(forecasts["platt"], self.p)

    def test_fit_before_resolve(self):
        bank = cal.History()
        for n in range(1, v074.MIN_RACES+1):
            bank.resolve(f"2023-{n:02}", self.p, self.y)
        output, audit = bank.forecast("2023-17", self.p, True)
        self.assertEqual(audit["through"], "2023-16")
        self.assertEqual(audit["temperature"][0], 0.)
        self.assertGreater(audit["platt"][1], 0.)
        self.assertAlmostEqual(sum(output["platt_field"]), 3.)
        bank.resolve("2023-17", self.p, self.y)
        with self.assertRaises(ValueError):
            bank.forecast("2023-17", self.p, True)

    def test_degenerate_fallback(self):
        self.assertIsNone(cal.fit("platt", [.1]*5, self.y))

    def test_time_reversal_and_duplicate(self):
        bank = cal.History()
        bank.resolve("2024-05", self.p, self.y)
        for event in ("2023-01", "2024-05", "2026-01"):
            with self.assertRaises(ValueError):
                bank.resolve(event, self.p, self.y)

    def test_missing_labels(self):
        with self.assertRaises(ValueError):
            cal.History().resolve("2023-01", self.p, self.y[:-1])


class EvidenceTests(unittest.TestCase):
    def test_manifest_uses_installed_xgboost_module(self):
        def distribution_version(name):
            if name == "xgboost":
                raise AssertionError("Linux installs xgboost-cpu")
            return "test"

        with patch.object(study, "version", side_effect=distribution_version):
            self.assertEqual(study.conditions()["packages"]["xgboost"], study.xgboost.__version__)

    def test_validation_does_not_read_forecasts_before_freeze_agrees(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(study, "experiment") as replay:
            replay.return_value = ({"frozen.json": b"recomputed"}, {}, {})
            dev = Path(folder) / "development"
            dev.mkdir()
            (dev / "manifest.json").write_text("{}")
            with self.assertRaises(ValueError):
                study.run(True, Path(folder))
            replay.assert_called_once_with()

    def test_locked_season(self):
        race = engine.Race(2026, 1, "", "", "locked_evaluation", (), {})
        with self.assertRaises(ValueError):
            grid.replay([race], True)
        with self.assertRaises(ValueError):
            cal.History().forecast(race.key, [.1]*20, True)

    def test_validation_has_no_fitting_authority(self):
        with self.assertRaises(ValueError):
            held_out.replay([], True)
        with self.assertRaises(ValueError):
            robustness.promote({"seasons": {"2025": {}}})

    def test_ledger_alignment(self):
        row = dict(event="2023-01", driver="d")
        text = "event,driver,p\n2023-01,d,0.3\n"
        self.assertEqual(held_out.columns(text, [row], ["p"])[("2023-01","d")]["p"], .3)
        for rows in ([], [row, row], [dict(row, event="2025-01")]):
            with self.assertRaises(ValueError):
                held_out.columns(text, rows, ["p"])

    def test_tampered_prediction(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(held_out, "BUILD", Path(folder)):
            name = next(iter(v074.PINS))
            path = Path(folder) / name
            path.parent.mkdir(parents=True)
            path.write_text("training probabilities")
            with self.assertRaises(ValueError):
                held_out.verified(name)

    def test_nested_choice(self):
        history = defaultdict(list)
        before = held_out.select(history)
        rows = [{n: .9 if n == before[f] else .1
                 for f, options in held_out.CANDIDATES.items() for n in options} for _ in range(20)]
        held_out.update(history, rows, [1]*3 + [0]*17)
        self.assertTrue(all(before[k] != v for k,v in held_out.select(history).items()))

    def test_future_preprocessing_isolated(self):
        frame = pd.DataFrame(np.arange(320.).reshape(40, 8), columns=logistic.COMPACT)
        frame.iloc[2, 0] = np.nan
        field = frame.iloc[:4].copy()
        def run():
            return logistic.fit_fold(logistic.GRID[0], frame, [1, 0]*20, field)
        first, params, _ = run()
        field.iloc[1:] = 1e9
        other, changed, _ = run()
        self.assertEqual(params, changed)
        self.assertAlmostEqual(first[0], other[0])

    def test_freeze_rejects_even_rehashed_change(self):
        with tempfile.TemporaryDirectory() as folder:
            def files(value):
                raw = study.ml.json_bytes(value)
                return {"frozen.json": raw,
                        "manifest.json": study.ml.json_bytes({"frozen.json": study.digest(raw)})}
            path = Path(folder)/"development"
            study.publish(path, files(1))
            study.publish(path, files(1))
            with self.assertRaises(ValueError):
                study.verify(path, files(2))
            with self.assertRaises(ValueError):
                study.publish(path, files(2))

    def test_contiguous_and_repeatable(self):
        sample = robustness.indices(10, 4)
        np.testing.assert_array_equal(sample, robustness.indices(10, 4))
        self.assertTrue((np.diff(sample[:, :4]) == 1).all())

    def test_paired_coverage(self):
        row = dict(event="2023-01", model="equal")
        with self.assertRaises(ValueError):
            robustness.intervals([row, row], ["equal"])

    def test_metrics(self):
        rows = [dict(event="2024-01", equal=.75, podium=y) for y in [1, 1, 1, 0]]
        scores = [dict(event="2024-01", model="equal", correct=2.25, perfect=.25,
                       brier=.1875, mass=3, log_loss=.5623, top3_share=.75)]
        summary = robustness.summarize(scores, rows, ["equal"])["scores"]["equal"]
        self.assertEqual((summary["ece"], summary["auc"], summary["skill"]), (0., .5, 0.))
        self.assertEqual(summary["average_precision"], .75)
