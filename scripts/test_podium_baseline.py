import importlib.util
import unittest

import numpy as np
import pandas as pd

import podium_baseline as baseline


class PodiumTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = baseline.ROOT / "data"
        cls.x = pd.read_csv(data / "features/combined_features.csv")
        cls.y = pd.read_csv(data / "historical/driver_race_results.csv",
                            dtype={"position_text": str})
        cls.parts = baseline.prepare(cls.x, cls.y)

    def test_archive(self):
        end = ""
        for name, expected in zip(baseline.SPLITS, [(1359, 68), (479, 24), (506, 23)]):
            frame = self.parts[name]
            self.assertLess(end, frame.race_date.min())
            end = frame.race_date.max()
            self.assertEqual((len(frame), frame.groupby(baseline.RACE).ngroups), expected)
            self.assertTrue(frame.groupby(baseline.RACE).podium.sum().eq(3).all())
            self.assertEqual(list(frame), baseline.CONTEXT + baseline.FEATURES + ["podium"])

    def test_bad_join(self):
        for bad in [self.y.iloc[1:], pd.concat([self.y, self.y.iloc[:1]]),
                    self.y.assign(constructor_id="unknown")]:
            with self.assertRaises(ValueError):
                baseline.prepare(self.x, bad)

    def test_bad_podium(self):
        bad = self.y.copy()
        bad.loc[bad.finish_position.eq(1), ["finish_position", "position_text"]] = [2, "2"]
        with self.assertRaises(ValueError):
            baseline.prepare(self.x, bad)

    def test_join_order_and_outcomes(self):
        other = baseline.prepare(self.x.assign(grid=99, points=100, finish_position=1),
                                 self.y.iloc[::-1].assign(points=0, grid=1))
        for name, frame in self.parts.items():
            pd.testing.assert_frame_equal(frame, other[name])

    @unittest.skipUnless(importlib.util.find_spec("sklearn"), "Install requirements-ml.txt")
    def test_train_only_and_scores(self):
        train = self.parts["train"]
        model = baseline.fit(train)
        np.testing.assert_allclose(model.steps[0][1].statistics_,
                                   train[baseline.FEATURES].median())
        for name in ("validation", "retrospective"):
            frame = self.parts[name]
            pred, metrics = baseline.evaluate(train, frame, model)
            self.assertTrue(pred.logistic.between(0, 1).all())
            self.assertEqual(len(pred), len(frame))
            self.assertTrue(pred.train_rate.eq(train.podium.mean()).all())
            self.assertEqual(len(metrics), 3)
            for metric in metrics[1:]:
                self.assertTrue(0 <= metric["mean_hits_at_3"] <= 3)


if __name__ == "__main__":
    unittest.main()
