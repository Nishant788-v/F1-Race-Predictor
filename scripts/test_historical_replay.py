"""Regression cases for the outcome-free replay, independent of Pandas."""

import csv
import random
import unittest
from pathlib import Path

import historical_replay as replay


def entry(driver, number, position, team="red", track="coast", status="Finished"):
    return dict(season="2024", round=str(number), driver_id=driver, constructor_id=team,
                race_date=f"2024-03-{number:02}", circuit_id=track, finish_position=str(position),
                grid=str(position), position_text=str(position), status=status, points=str(27 - 2 * position))


class ReplayTests(unittest.TestCase):
    def test_debut_does_not_see_either_result(self):
        values = replay.replay([entry("a", 1, 1), entry("b", 1, 2)])
        for row in values.values():
            self.assertEqual(row["prior_races_count"], 0)
            self.assertEqual(row["team_prior_races_count"], 0)
            self.assertIsNone(row["teammate_win_rate_last_10"])
            self.assertIsNone(row["team_avg_points_last_5"])
            self.assertIsNone(row["races_since_last_dnf"])

    def test_first_circuit_is_separate_from_driver_form(self):
        rows = [entry("a", 1, 1), entry("a", 2, 1, track="park")]
        value = replay.replay(rows)[2024, 2, "a"]
        self.assertIsNone(value["circuit_avg_points"])
        self.assertEqual(value["team_circuit_prior_races_count"], 0)
        self.assertEqual(value["avg_points_last_5"], 25)

    def test_transfer_and_incomplete_team(self):
        rows = [entry("a", 1, 1), entry("b", 1, 2, team="blue"),
                entry("a", 2, 1, team="blue"), entry("b", 2, 2, team="blue"),
                entry("a", 3, 1)]
        values = replay.replay(rows)
        transfer = values[2024, 2, "a"]
        self.assertEqual(transfer["team_avg_finish_last_5"], 2)
        self.assertEqual(transfer["circuit_avg_finish"], 1)
        self.assertEqual(transfer["teammate_comparison_count"], 0)
        self.assertEqual(values[2024, 3, "a"]["teammate_comparison_count"], 1)
        self.assertEqual(values[2024, 3, "a"]["teammate_avg_finish_gap_last_10"], 1)

    def test_non_start_and_retirement(self):
        rows = [entry("a", 1, 1, status="Did not start"), entry("a", 2, 1, status="Retired"),
                entry("a", 3, 1)]
        values = replay.replay(rows)
        self.assertIsNone(values[2024, 2, "a"]["driver_dnf_rate_last_5"])
        last = values[2024, 3, "a"]
        self.assertEqual(last["driver_dnf_rate_last_5"], 1)
        self.assertEqual(last["driver_mechanical_dnf_rate"], 0)
        self.assertEqual(last["races_since_last_dnf"], 0)
        self.assertEqual(last["consistency_prior_valid_count"], 0)

    def test_duplicate_rejected(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            replay.replay([entry("a", 1, 1)] * 2)

    def test_dates_must_agree_with_round_order(self):
        with self.assertRaisesRegex(ValueError, "chronology"):
            replay.replay([entry("a", 1, 1), dict(entry("a", 2, 1), race_date="2024-02-02")])

    def test_shuffled_miami_history(self):
        path = Path(__file__).resolve().parents[1] / "data/historical/driver_race_results.csv"
        with path.open(encoding="utf-8", newline="") as stream:
            rows = [row for row in csv.DictReader(stream)
                    if row["season"] == "2025" and int(row["round"]) <= 6]
        ordered = replay.replay(rows)
        random.Random(6).shuffle(rows)
        self.assertEqual(ordered, replay.replay(rows))
        norris = ordered[2025, 6, "norris"]
        self.assertEqual(norris["avg_points_last_5"], (25 + 18 + 18 + 15 + 12) / 5)
        self.assertEqual(norris["avg_finish_last_5"], (1 + 2 + 2 + 3 + 4) / 5)


if __name__ == "__main__":
    unittest.main()
