"""Offline V0.6.3 tests. Check published values using lists of earlier results."""

import unittest
from collections import defaultdict
from itertools import groupby
from statistics import mean

import pandas as pd

import build_circuit_features as circuit
from podium.features import common
from feature_checks import PairChecks, records


class CircuitTests(PairChecks, unittest.TestCase):
    spec = circuit

    def test_first_visit_and_all_prior_visits_despite_name_changes(self):
        driver = self.expected.query("driver_id == 'a'")
        self.assertEqual(driver[circuit.DRIVER_COUNT].tolist(), list(range(7)))
        self.assertEqual(driver[circuit.TEAM_COUNT].tolist(), list(range(7)))
        self.assertTrue(driver.iloc[0].drop(common.CONTEXT + [
            circuit.DRIVER_COUNT, circuit.TEAM_COUNT]).isna().all())
        self.assertEqual(driver.iloc[-1].circuit_avg_points, 25/6)
        self.assertEqual(driver.iloc[-1].circuit_wins, 1)
        self.assertEqual(driver.iloc[-1].team_circuit_avg_points, 40/6)

    def test_same_name_different_track(self):
        self.data["race_name"] = "Same GP"
        self.data.loc[:2, "circuit_id"] = "other"
        next_race = circuit.compute_features(self.data).iloc[3]
        self.assertEqual(next_race[circuit.DRIVER_COUNT], 0)
        self.assertEqual(next_race[circuit.TEAM_COUNT], 0)
        self.assertTrue(pd.isna(next_race.circuit_avg_points))

    def test_driver_isolation_and_shared_team(self):
        self.data.loc[0, "points"] = 20
        rows = circuit.compute_features(self.data)
        self.assertEqual(rows.iloc[6].circuit_avg_points, 15)
        self.assertEqual(rows.iloc[6].team_circuit_avg_points, 17.5)
        self.assertEqual(rows.iloc[5].team_circuit_avg_points, 17.5)
        self.assertEqual(rows.iloc[6].team_circuit_avg_finish, 2)
        self.assertEqual(rows.iloc[6].team_circuit_podiums, 3)

    def test_transfer_keeps_driver_history(self):
        self.data.loc[3, "constructor_id"] = "new"
        row = circuit.compute_features(self.data).iloc[3]
        self.assertEqual(row.circuit_avg_points, 25)
        self.assertEqual(row[circuit.TEAM_COUNT], 0)
        self.assertTrue(pd.isna(row.team_circuit_avg_finish))

    def test_bad_grid(self):
        for value in [-1, 1.5, None, "pit", ""]:
            bad = self.data.astype(object)
            bad.loc[0, "grid"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                circuit.compute_features(bad)

    def test_pit_lane_unclassified_and_non_starts(self):
        for grid, status, marker in [(0, "Finished", "1"), (4, "Finished", "1"),
                                     (1, "Retired", "R"), (1, "Did not start", "W"),
                                     (1, "Disqualified", "1"), (1, "Lapped", "R")]:
            self.data.loc[0, ["grid", "status", "position_text"]] = [grid, status, marker]
            rows = circuit.compute_features(self.data)
            with self.subTest(status=status, grid=grid):
                self.assertTrue(pd.isna(rows.iloc[3][circuit.GAIN]))
                self.assertEqual(rows.iloc[3][circuit.DRIVER_COUNT], 1)
                self.assertEqual(rows.iloc[5][circuit.GAIN], -1)

    def test_classified_lapped_gain(self):
        self.data.loc[0, ["grid", "status"]] = [3, "+1 Lap"]
        rows = circuit.compute_features(self.data)
        self.assertEqual(rows.iloc[3][circuit.GAIN], 2)
        self.assertEqual(rows.iloc[5][circuit.GAIN], 0.5)

    def test_every_saved_feature_with_independent_lists(self):
        source = sorted(records(common.SOURCE), key=lambda r: (r["race_date"], r["driver_id"]))
        saved = records(common.OUTPUT / circuit.CSV)
        self.assertEqual(len(source), len(saved))
        drivers, teams = defaultdict(list), defaultdict(list)
        for _, group in groupby(zip(source, saved), lambda pair: pair[0]["race_date"]):
            race = list(group)
            entries = defaultdict(list)
            for row, actual in race:
                track = row["circuit_id"]
                key = (track, row["constructor_id"])
                prior = drivers[track, row["driver_id"]]
                team = teams[key]
                personal = [None]*4 + [0, None]
                shared = [None]*4 + [0]
                if prior:
                    finishes, points, gains = zip(*prior)
                    valid = [g for g in gains if g is not None]
                    personal = [mean(finishes), mean(points), finishes.count(1),
                                sum(f <= 3 for f in finishes), len(prior), mean(valid) if valid else None]
                if team:
                    totals, averages, wins, pods = zip(*team)
                    shared = [mean(totals), mean(averages), sum(wins), sum(pods), len(team)]
                self.check_row(row, actual, personal + shared)
                grid, finish = int(row["grid"]), int(row["finish_position"])
                pts = float(row["points"])
                eligible = (0 < grid <= len(race) and row["position_text"].isdigit() and
                            row["status"] in ("Finished", "Lapped", "+1 Lap", "+2 Laps", "+6 Laps"))
                prior.append((finish, pts, grid - finish if eligible else None))
                entries[key].append((finish, pts))
            for key, results in entries.items():
                positions, points = zip(*results)
                teams[key].append((sum(points), mean(positions), int(1 in positions),
                                   sum(p <= 3 for p in positions)))


if __name__ == "__main__":
    unittest.main()
