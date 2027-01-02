"""Independent replay and edge cases for teammate features."""

import unittest
from statistics import mean

import pandas as pd

import build_teammate_features as builder
from podium.features import common
from feature_checks import PerformanceChecks, reference_finish, reference_grid, season_sample


class TeammateTests(PerformanceChecks, unittest.TestCase):
    spec = builder

    def reference(self, past, team):
        finishes, grids, gaps = [], [], []
        own = total = 0
        for row in past[-10:]:
            others = row["others"]
            rivals = [r for r in others if reference_finish(r)]
            if reference_finish(row) and len(rivals) == 1:
                rival = rivals[0]
                finishes.append(reference_finish(rival) - reference_finish(row))
                points, other = float(row["points"]), float(rival["points"])
                gaps.append(points - other)
                own += points
                total += points + other
            slots = [reference_grid(r) for r in others if reference_grid(r)]
            if reference_grid(row) and len(slots) == 1:
                grids.append(slots[0] - reference_grid(row))

        def wins(values):
            return mean(v > 0 for v in values) if values else None

        return [wins(finishes), mean(finishes) if finishes else None,
                mean(gaps) if gaps else None, wins(grids), mean(grids) if grids else None,
                own/total if total else None, len(finishes), len(grids)]

    def test_separate_pairs_zero_points_and_missing_teammate(self):
        data = season_sample()
        data.loc[:1, "points"] = 0
        data.loc[4, "status"] = "Retired"
        data.loc[8, "grid"] = 0
        rows = builder.compute_features(data)
        self.assertTrue(pd.isna(rows.iloc[4].teammate_points_share_last_10))
        self.assertEqual(rows.iloc[4].teammate_avg_finish_gap_last_10, 1)
        self.assertEqual(rows.iloc[5].teammate_avg_finish_gap_last_10, -1)
        self.assertEqual(rows.iloc[8].tolist()[-2:], [1, 2])
        self.assertEqual(rows.iloc[12].tolist()[-2:], [2, 2])
        self.assertEqual(rows.iloc[15].tolist()[-2:], [2, 2])

    def test_three_eligible_entries_and_historical_dependencies(self):
        data = season_sample()
        data.loc[2, "constructor_id"] = "r"
        rows = builder.compute_features(data)
        self.assertEqual(rows.iloc[4].tolist()[-2:], [0, 0])
        data.loc[2, "status"] = "Retired"
        changed = builder.compute_features(data)
        self.assertEqual(changed.iloc[4].tolist()[-2:], [1, 0])
        self.assertEqual(changed.iloc[6].tolist()[-2:], [0, 0])
        pd.testing.assert_frame_equal(rows.iloc[:4], changed.iloc[:4])
        # Driver b missed a race. The original event expires a round later for b.
        for driver in "abcd":
            mask = rows.driver_id.eq(driver)
            old = rows.loc[mask].reset_index(drop=True)
            new = changed.loc[mask].reset_index(drop=True)
            if driver in "ab":
                delta = new.teammate_comparison_count - old.teammate_comparison_count
                self.assertEqual(delta.iloc[:11].tolist(), [0] + [1]*10)
                pd.testing.assert_frame_equal(old.iloc[11:], new.iloc[11:])
            else:
                pd.testing.assert_frame_equal(old, new)

    def test_real_midseason_pairings_and_transfers(self):
        data = common.prepare(pd.read_csv(common.SOURCE), ["grid", "position_text"])
        finish, grid, points, total = builder.comparisons(data)
        for year, rd, driver, mate, gap, slot, score in [
            (2024, 1, "norris", "piastri", 2, 1, 4),
            (2024, 1, "hamilton", "russell", -2, -6, -4),
            (2025, 1, "hamilton", "leclerc", -2, -1, -3),
            (2024, 1, "max_verstappen", "perez", 1, 4, 8),
            (2025, 2, "max_verstappen", "lawson", 8, 16, 12),
            (2025, 3, "max_verstappen", "tsunoda", 11, 13, 25),
        ]:
            race = data[(data.season == year) & (data["round"] == rd)]
            idx = race.index[race.driver_id == driver].item()
            pair = race[race.constructor_id == data.loc[idx, "constructor_id"]]
            self.assertEqual(set(pair.driver_id), {driver, mate})
            self.assertEqual((finish[idx], grid[idx], 2*points[idx]-total[idx]), (gap, slot, score))


if __name__ == "__main__":
    unittest.main()
