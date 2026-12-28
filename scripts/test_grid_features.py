"""Independent replay and edge cases for grid features."""

import unittest
from statistics import mean, pstdev

import pandas as pd

import build_grid_features as builder
from feature_checks import PerformanceChecks, reference_grid, season_sample


class GridTests(PerformanceChecks, unittest.TestCase):
    spec = builder

    def reference(self, past, team):
        short = list(filter(None, map(reference_grid, past[-5:])))
        long = list(filter(None, map(reference_grid, past[-10:])))
        rates = [sum(g <= k for g in long)/len(long) if long else None for k in (2, 5, 10)]
        return [mean(short) if short else None, mean(long) if long else None,
                min(short, default=None), pstdev(long) if len(long) >= 2 else None,
                *rates, long.count(1) if long else None, len(long)]

    def test_ineligible_grids_do_not_extend_window(self):
        data = season_sample()
        mask = data.driver_id.eq("a")
        data.loc[mask, "grid"] = [1] + [0]*5 + [3]*8
        rows = builder.compute_features(data)[mask].reset_index(drop=True)
        self.assertEqual(rows.iloc[5].best_grid_last_5, 1)
        self.assertTrue(pd.isna(rows.iloc[6].avg_grid_last_5))
        self.assertEqual(rows.iloc[6].avg_grid_last_10, 1)
        self.assertTrue(pd.isna(rows.iloc[6].grid_std_last_10))
        self.assertEqual(rows.iloc[10].front_row_rate_last_10, 1/5)
        self.assertEqual(rows.iloc[11].pole_start_count_last_10, 0)
        self.assertEqual(rows.iloc[11].grid_std_last_10, 0)

    def test_start_and_slot_eligibility(self):
        data = season_sample()
        data.loc[[0, 4, 8, 12], "status"] = ["Did not start", "Withdrew", "Retired", "Disqualified"]
        data.loc[15, "grid"] = 5
        rows = builder.compute_features(data)
        self.assertTrue(pd.isna(rows.iloc[8].pole_start_count_last_10))
        self.assertEqual(rows.iloc[19].grid_prior_valid_count, 2)
        for bad in [-1, "pit", 1.5, None]:
            invalid = data.astype(object)
            invalid.loc[0, "grid"] = bad
            with self.subTest(grid=bad), self.assertRaises(ValueError):
                builder.compute_features(invalid)

    def test_historical_change_expires(self):
        data = season_sample()
        original = builder.compute_features(data)
        data.loc[0, "grid"] = 3
        changed = builder.compute_features(data)
        affected = original.ne(changed) & ~(original.isna() & changed.isna())
        self.assertEqual(original[affected.any(axis=1)].driver_id.tolist(), ["a"]*10)


if __name__ == "__main__":
    unittest.main()
