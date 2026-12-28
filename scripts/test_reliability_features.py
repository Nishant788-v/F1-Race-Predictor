"""Independent replay and edge cases for reliability features."""

import unittest

import pandas as pd

import build_reliability_features as builder
from feature_checks import PerformanceChecks, season_sample


class ReliabilityTests(PerformanceChecks, unittest.TestCase):
    spec = builder

    def reference(self, past, team):
        def started(r):
            return r["status"] not in ("Did not start", "Withdrew")

        def finished(r):
            return r["status"] in ("Finished", "Lapped") or r["status"].startswith("+")

        def retired(r):
            return started(r) and not finished(r) and r["status"] != "Disqualified"

        def mechanical(r):
            return retired(r) and r["status"] not in {
                "Retired", "Collision", "Collision damage", "Spun off", "Accident",
                "Undertray", "Suspension", "Vibrations", "Power loss", "Front wing",
            }

        def incident(r):
            return r["status"].startswith("Collision") or r["status"] in ("Accident", "Spun off")

        def rate(rows, test):
            starts = [r for r in rows if started(r)]
            return sum(map(test, starts)) / len(starts) if starts else None

        starts = [r for r in past if started(r)]
        streak = 0
        for r in reversed(starts):
            if not finished(r):
                break
            streak += 1
        since = next((i for i, r in enumerate(reversed(starts)) if retired(r)), None)
        entries = [r for race in team[-10:] for r in race]
        return [rate(past[-5:], retired), rate(past[-10:], retired), rate(past[-10:], finished),
                streak, since, rate(past, mechanical), rate(past, incident),
                rate(entries, mechanical), len(starts)]

    def test_causes_streak_distance_and_team_window(self):
        frame = season_sample()
        mask = frame.driver_id.eq("a")
        frame.loc[mask, "status"] = ["Engine", "Collision", "Retired", "Disqualified",
                                     "Lapped", "Withdrew", "Finished"] + ["Finished"]*7
        rows = builder.compute_features(frame)[mask].reset_index(drop=True)
        self.assertTrue(pd.isna(rows.iloc[0].races_since_last_dnf))
        self.assertEqual(rows.iloc[1].races_since_last_dnf, 0)
        self.assertEqual(rows.iloc[7].tolist()[-9:], [0.25, 0.5, 2/6, 2, 3, 1/6, 1/6, 0, 6])
        self.assertEqual(rows.iloc[10].driver_dnf_rate_last_10, 3/9)
        self.assertEqual(rows.iloc[11].driver_dnf_rate_last_10, 2/9)
        self.assertEqual(rows.iloc[1].team_mechanical_dnf_rate_last_10, 0.5)
        red = builder.compute_features(frame).query("driver_id == 'c'").reset_index(drop=True)
        self.assertGreater(red.iloc[10].team_mechanical_dnf_rate_last_10, 0)
        self.assertEqual(red.iloc[11].team_mechanical_dnf_rate_last_10, 0)

    def test_nonstarts_and_ambiguous_damage(self):
        frame = season_sample()
        frame.loc[:1, "status"] = "Did not start"
        frame.loc[4, "status"] = "Undertray"
        rows = builder.compute_features(frame)
        self.assertTrue(pd.isna(rows.iloc[4].driver_dnf_rate_last_5))
        self.assertTrue(pd.isna(rows.iloc[4].team_mechanical_dnf_rate_last_10))
        self.assertEqual(rows.iloc[8].driver_dnf_rate_last_5, 1)
        self.assertEqual(rows.iloc[8].driver_mechanical_dnf_rate, 0)
        self.assertEqual(rows.iloc[8].driver_incident_dnf_rate, 0)


if __name__ == "__main__":
    unittest.main()
