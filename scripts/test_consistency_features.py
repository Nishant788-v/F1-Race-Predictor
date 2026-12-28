"""Independent replay and edge cases for consistency features."""

import unittest
from statistics import mean, median, pstdev

import pandas as pd

import build_consistency_features as builder
from feature_checks import PerformanceChecks, reference_finish, season_sample


class ConsistencyTests(PerformanceChecks, unittest.TestCase):
    spec = builder

    def reference(self, past, team):
        def spread(values):
            return pstdev(values) if len(values) >= 2 else None

        short = list(filter(None, map(reference_finish, past[-5:])))
        long = list(filter(None, map(reference_finish, past[-10:])))
        points = [float(r["points"]) for r in past if r["status"] not in ("Withdrew", "Did not start")]
        distance = None
        if len(long) >= 2:
            center = mean(long)
            distance = mean(abs(x-center) for x in long)
        return [spread(short), spread(long), spread(points[-5:]), spread(points[-10:]),
                median(long) if long else None, min(long, default=None), max(long, default=None),
                max(long)-min(long) if len(long) >= 2 else None, distance, len(long)]

    def test_one_observation_and_consistent_p18(self):
        data = season_sample()
        data.loc[data.driver_id.eq("a"), ["finish_position", "position_text", "points"]] = [18, "18", 0]
        rows = builder.compute_features(data)
        self.assertTrue(rows.iloc[4, 8:12].isna().all())
        self.assertTrue(rows.iloc[4, -3:-1].isna().all())
        self.assertEqual(rows.iloc[4].median_finish_last_10, 18)
        self.assertEqual(rows.iloc[8].tolist()[-10:], [0, 0, 0, 0, 18, 18, 18, 0, 0, 2])

    def test_start_window_skips_dns_and_keeps_dsq_and_dnf(self):
        data = season_sample()
        mask = data.driver_id.eq("a")
        data.loc[mask, "points"] = [10] + [0]*13
        data.loc[[4, 8, 12, 15], "status"] = ["Did not start", "Disqualified", "Engine", "Lapped"]
        rows = builder.compute_features(data)[mask].reset_index(drop=True)
        self.assertTrue(pd.isna(rows.iloc[2].points_std_last_5))
        self.assertEqual(rows.iloc[3].points_std_last_5, 5)
        self.assertEqual(rows.iloc[6].points_std_last_5, 4)
        self.assertEqual(rows.iloc[7].points_std_last_5, 0)
        self.assertEqual(rows.iloc[11].points_std_last_10, 3)
        self.assertEqual(rows.iloc[12].points_std_last_10, 0)
        self.assertEqual(rows.iloc[5].consistency_prior_valid_count, 2)
        self.assertTrue(pd.isna(rows.iloc[4].finish_std_last_5))
        # The lapped P1 and subsequent P2 are both eligible in this window.
        self.assertEqual(rows.iloc[6].finish_std_last_5, 0.5)

    def test_first_race_has_no_starts(self):
        data = season_sample()
        data["status"] = "Withdrew"
        rows = builder.compute_features(data)
        self.assertTrue(rows.iloc[:, 8:-1].isna().all().all())
        self.assertTrue(rows.consistency_prior_valid_count.eq(0).all())


if __name__ == "__main__":
    unittest.main()
