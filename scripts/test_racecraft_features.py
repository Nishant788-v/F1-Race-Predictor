"""Independent replay and edge cases for racecraft features."""

import unittest
from statistics import mean, median, pstdev

import pandas as pd

import build_racecraft_features as builder
from feature_checks import PerformanceChecks, reference_finish, reference_grid, season_sample


class RacecraftTests(PerformanceChecks, unittest.TestCase):
    spec = builder

    def reference(self, past, team):
        def changes(rows):
            return [reference_grid(r) - reference_finish(r) for r in rows
                    if reference_grid(r) and reference_finish(r)]

        short, long = changes(past[-5:]), changes(past[-10:])
        n = len(long)
        if not n:
            return [None]*9 + [0]
        positive = [v for v in long if v > 0]
        return [mean(short) if short else None, mean(long), median(long),
                len(positive)/n, sum(v < 0 for v in long)/n, long.count(0)/n,
                max(positive, default=None), min(long), pstdev(long) if n >= 2 else None, n]

    def test_recovery_is_positive_and_expires(self):
        data = season_sample()
        data.loc[0, "grid"] = 4
        rows = builder.compute_features(data).query("driver_id == 'a'").reset_index(drop=True)
        self.assertEqual(rows.iloc[1].best_recovery_last_10, 3)
        self.assertEqual(rows.iloc[10].best_recovery_last_10, 3)
        self.assertTrue(pd.isna(rows.iloc[11].best_recovery_last_10))
        self.assertEqual(rows.iloc[11].worst_position_change_last_10, -3)
        self.assertEqual(rows.iloc[5].avg_positions_gained_last_5, -0.6)
        self.assertEqual(rows.iloc[6].avg_positions_gained_last_5, -1.4)

    def test_ineligible_outcomes_and_lapped_finish(self):
        data = season_sample()
        data.loc[[0, 4, 8, 12, 15], "status"] = [
            "Disqualified", "Retired", "Did not start", "Lapped", "+1 Lap"]
        data.loc[12, "position_text"] = "R"
        data.loc[19, "grid"] = 0
        rows = builder.compute_features(data)
        self.assertTrue(pd.isna(rows.iloc[15].avg_positions_gained_last_10))
        self.assertEqual(rows.iloc[23].racecraft_prior_valid_count, 1)
        self.assertEqual(rows.iloc[23].position_retention_rate_last_10, 1)
        self.assertTrue(pd.isna(rows.iloc[23].positions_gained_std_last_10))


if __name__ == "__main__":
    unittest.main()
