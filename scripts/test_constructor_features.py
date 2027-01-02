"""V0.6.2 tests including a separate, race-at-a-time reference calculation."""

import unittest
from collections import defaultdict, deque
from itertools import groupby
from statistics import mean

import pandas as pd

import build_constructor_features as team
from podium.features import common
from feature_checks import PairChecks, records


class ConstructorTests(PairChecks, unittest.TestCase):
    spec = team

    def test_race_weights_partial_coverage_and_double_podium(self):
        rows = self.expected.query("constructor_id == 'red'").reset_index(drop=True)
        self.assertTrue(rows.iloc[:2, -6:-1].isna().all().all())
        self.assertEqual(rows[team.COUNT].iloc[:2].tolist(), [0, 0])
        self.assertEqual(rows.iloc[2, -6:].tolist(), [40, 2, 1, 2, 0, 1])
        self.assertEqual(rows.iloc[3, -6:].tolist(), [20, 2, 1, 3, 0, 2])
        pd.testing.assert_series_equal(rows.iloc[3, -6:], rows.iloc[4, -6:], check_names=False)
        self.assertEqual(rows.iloc[5][team.FINISH], (2 + 2 + 4) / 3)

    def test_cross_season_expiration_and_zero_points(self):
        rows = self.expected.query("season == 2025 and driver_id == 'a'")
        self.assertEqual(rows[team.COUNT].tolist(), [4, 5, 5])
        self.assertEqual(rows[team.POINTS].tolist(), [10, 8, 0])
        self.assertEqual(rows[team.WINS].tolist(), [1, 1, 0])

    def test_team_change_starts_new_history(self):
        self.data.loc[self.data.season.eq(2025), "constructor_id"] = "new"
        result = team.compute_features(self.data)
        self.assertEqual(result[result.season.eq(2025)].iloc[0][team.COUNT], 0)

    def test_rate_uses_starts_instead_of_mean_of_rates(self):
        self.data.loc[:4, "status"] = ["Retired", "Disqualified", "Finished",
                                       "Lapped", "Finished"]
        self.assertAlmostEqual(team.compute_features(self.data).iloc[5][team.RATE], 1/3)
        self.data.loc[:1, "status"] = ["Did not start", "Withdrew"]
        rows = team.compute_features(self.data)
        self.assertTrue(pd.isna(rows.iloc[3][team.RATE]))
        self.assertEqual(rows.iloc[5][team.RATE], 0)
        self.data.loc[3, "status"] = "Engine"
        self.assertEqual(team.compute_features(self.data).iloc[5][team.RATE], 1)

    def test_real_status_exceptions(self):
        data = common.prepare(pd.read_csv(common.SOURCE))
        for statuses, starts, dnfs in [
            (["Lapped", "+1 Lap", "+2 Laps", "+6 Laps"], 530, 0),
            (["Did not start", "Withdrew"], 0, 0), (["Disqualified"], 10, 0),
            (["Fuel pressure"], 2, 2), (["Retired"], 244, 244)
        ]:
            group = data[data.status.isin(statuses)]
            self.assertEqual((group.started.sum(), group.dnf.sum()), (starts, dnfs))

    def test_every_saved_feature_with_independent_queues(self):
        history = defaultdict(lambda: deque(maxlen=5))
        source = sorted(records(common.SOURCE), key=lambda r: (r["race_date"], r["driver_id"]))
        saved = records(common.OUTPUT / team.CSV)
        self.assertEqual(len(source), len(saved))
        for _, race in groupby(zip(source, saved), lambda pair: pair[0]["race_date"]):
            entries = defaultdict(list)
            for row, actual in race:
                key = row["constructor_id"]
                entries[key].append(row)
                prior = history[key]
                values = [None]*5
                if prior:
                    points, finishes, wins, pods, dnfs, starts = zip(*prior)
                    values = [mean(points), mean(finishes), sum(wins), sum(pods),
                              sum(dnfs)/sum(starts) if sum(starts) else None]
                self.check_row(row, actual, [*values, len(prior)])
            for key, drivers in entries.items():
                positions = [int(r["finish_position"]) for r in drivers]
                starts = [r["status"] for r in drivers if r["status"] not in ("Withdrew", "Did not start")]
                dnfs = sum(s not in ("Finished", "Disqualified", "Lapped") and not s.startswith("+")
                           for s in starts)
                history[key].append((sum(float(r["points"]) for r in drivers), mean(positions),
                                     int(1 in positions), sum(p <= 3 for p in positions), dnfs, len(starts)))


if __name__ == "__main__":
    unittest.main()
