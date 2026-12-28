"""Offline V0.6.1 tests. No test writes to the project datasets."""

import csv
import hashlib
import io
import json
import os
import tempfile
import unittest
from collections import defaultdict, deque
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import pandas as pd

import build_driver_form_features as form


def sample():
    rows = []
    for i in range(1, 8):
        for driver in ["alpha", "beta"]:
            if driver == "beta" and i == 3:
                continue
            year = 2024 if i <= 4 else 2025
            rows.append(dict(season=year, round=i if year == 2024 else i - 4,
                             race_date=f"{year}-04-{i:02}", race_name=f"GP {i}",
                             circuit_id=f"track{i}", driver_id=driver, driver_name=driver.title(),
                             constructor_id="old" if i <= 4 else "new",
                             points=i if driver == "alpha" else 0,
                             finish_position=i if driver == "alpha" else 10))
    return pd.DataFrame(rows)


class DriverFormTests(unittest.TestCase):
    def setUp(self):
        self.data = sample()
        self.expected = form.compute_features(self.data)

    def test_first_appearance_and_partial_history(self):
        first = self.expected.iloc[:2]
        self.assertTrue(first[form.METRICS].isna().all().all())
        self.assertEqual(first[form.COUNT].tolist(), [0, 0])
        alpha = self.expected.query("driver_id == 'alpha'")
        self.assertEqual(alpha.iloc[2][form.METRICS + [form.COUNT]].tolist(), [1.5, 1.5, 1, 2, 2])
        self.assertEqual(self.expected.iloc[3][form.METRICS].tolist(), [0, 10, 0, 0])

    def test_sixth_uses_exactly_first_five_then_oldest_expires(self):
        alpha = self.expected.query("driver_id == 'alpha'")
        self.assertEqual(alpha.iloc[5][form.METRICS + [form.COUNT]].tolist(), [3, 3, 1, 3, 5])
        self.assertEqual(alpha.iloc[6][form.METRICS + [form.COUNT]].tolist(), [4, 4, 0, 2, 5])

    def test_cross_season_team_switch_and_missed_race(self):
        race = self.expected.query("season == 2025 and round == 1")
        self.assertEqual(race.constructor_id.tolist(), ["new", "new"])
        self.assertEqual(race[form.COUNT].tolist(), [4, 3])
        self.assertEqual(race.avg_points_last_5.tolist(), [2.5, 0])

    def test_shuffled_input(self):
        shuffled = self.data.sample(frac=1, random_state=7)
        pd.testing.assert_frame_equal(form.compute_features(shuffled), self.expected)

    def test_current_result_cannot_affect_current_features(self):
        self.data.loc[10, ["points", "finish_position"]] = [99, 1]
        changed = form.compute_features(self.data)
        pd.testing.assert_series_equal(changed.iloc[10], self.expected.iloc[10])
        self.assertNotEqual(changed.iloc[12].avg_points_last_5, self.expected.iloc[12].avg_points_last_5)

    def test_future_results_cannot_affect_past(self):
        future = self.data.season.eq(2025)
        self.data.loc[future, ["points", "finish_position"]] = [100, 1]
        pd.testing.assert_frame_equal(form.compute_features(self.data)[~future], self.expected[~future])

    def test_other_driver_cannot_affect_form(self):
        beta = self.data.driver_id.eq("beta")
        self.data.loc[beta, ["points", "finish_position"]] = [100, 1]
        pd.testing.assert_frame_equal(form.compute_features(self.data)[~beta], self.expected[~beta])

    def test_duplicates_and_missing_columns(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            form.compute_features(pd.concat([self.data, self.data.iloc[:1]]))
        with self.assertRaisesRegex(ValueError, "Missing columns"):
            form.compute_features(self.data.drop(columns="finish_position"))

    def test_invalid_values_and_conflicting_dates(self):
        for field, value in [("season", "bad"), ("round", 0), ("finish_position", 1.5),
                             ("points", -1), ("points", "inf"), ("points", "NaN"),
                             ("driver_id", "bad id"), ("driver_name", " "), ("race_name", None),
                             ("race_date", "2024-02-30"), ("race_date", "2024-05-01")]:
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                bad = self.data.astype(object)
                bad.loc[0, field] = value
                form.compute_features(bad)

    def test_all_real_rows_against_independent_queue(self):
        original = form.SOURCE.read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            meta = form.build(form.SOURCE, folder)
            csv_path = folder / form.CSV
            first = csv_path.read_bytes()
            form.build(form.SOURCE, folder)
            self.assertEqual(first, csv_path.read_bytes())
            self.assertEqual(original, form.SOURCE.read_bytes())
            self.assertEqual(meta["source_sha256"], hashlib.sha256(original).hexdigest())
            self.assertEqual(meta["csv_sha256"], hashlib.sha256(first).hexdigest())
            self.assertEqual(meta["history"]["none"], meta["unique_drivers"])
            self.assertEqual(sum(meta["history"].values()), meta["total_records"])
            rows = csv.DictReader(io.StringIO(first.decode("utf-8")))
            self.assertEqual(rows.fieldnames, form.CONTEXT + form.METRICS + [form.COUNT])
            source = sorted(csv.DictReader(io.StringIO(original.decode("utf-8"))),
                            key=lambda r: (r["race_date"], r["driver_id"]))
            history = defaultdict(lambda: deque(maxlen=5))
            for race, row in zip(source, rows, strict=True):
                self.assertEqual([race[k] for k in form.CONTEXT], [row[k] for k in form.CONTEXT])
                prior = history[race["driver_id"]]
                self.assertEqual(int(row[form.COUNT]), len(prior))
                if prior:
                    points, finishes = zip(*prior)
                    expected = [sum(points)/len(prior), sum(finishes)/len(prior),
                                finishes.count(1), sum(p <= 3 for p in finishes)]
                    for name, value in zip(form.METRICS, expected):
                        self.assertAlmostEqual(float(row[name]), value)
                else:
                    self.assertTrue(all(row[k] == "" for k in form.METRICS))
                prior.append((float(race["points"]), int(race["finish_position"])))

    def test_norris_japan_2025_cross_season_window(self):
        with form.SOURCE.open(encoding="utf-8", newline="") as source:
            races = sorted((r for r in csv.DictReader(source) if r["driver_id"] == "norris"),
                           key=lambda r: r["race_date"])
        japan = next(i for i, r in enumerate(races) if r["race_date"] == "2025-04-06")
        prior = races[japan - 5:japan]
        self.assertEqual([(r["season"], r["round"], int(r["points"])) for r in prior], [
            ("2024", "22", 9), ("2024", "23", 2), ("2024", "24", 25),
            ("2025", "1", 25), ("2025", "2", 18),
        ])
        features = form.compute_features(pd.DataFrame(races))
        self.assertEqual(features.iloc[japan][form.METRICS + [form.COUNT]].tolist(),
                         [79 / 5, 4.0, 2, 3, 5])

    def test_saved_norris_japan_2025_row(self):
        # Check the published file too. A fresh computation alone cannot catch stale output.
        with (form.OUTPUT / form.CSV).open(encoding="utf-8", newline="") as saved:
            japan = [row for row in csv.DictReader(saved)
                     if (row["driver_id"], row["season"], row["round"]) == ("norris", "2025", "3")]
        self.assertEqual(len(japan), 1)
        self.assertEqual(japan[0]["circuit_id"], "suzuka")
        self.assertAlmostEqual(float(japan[0]["avg_points_last_5"]), (9 + 2 + 25 + 25 + 18) / 5)

    def test_miami_and_read_only_preview(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(form, "OUTPUT", Path(tmp)):
            form.build(form.SOURCE, Path(tmp))
            before = {p: p.stat().st_mtime_ns for p in Path(tmp).iterdir()}
            output = io.StringIO()
            with redirect_stdout(output), patch.object(form, "build", side_effect=AssertionError):
                form.main(["--driver", "norris", "--season", "2025"])
            japan = next(line for line in output.getvalue().splitlines() if "Japanese" in line)
            self.assertEqual(japan.split()[-5:], ["15.80", "4.00", "2", "3", "5"])
            miami = next(line for line in output.getvalue().splitlines() if "Miami" in line)
            self.assertEqual(miami.split()[-5:], ["17.60", "2.40", "1", "4", "5"])
            self.assertEqual(before, {p: p.stat().st_mtime_ns for p in Path(tmp).iterdir()})

    def test_failed_publication_restores_previous_pair(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            form.publish(folder, b"original", {"version": 1})
            replace = os.replace

            def fail_manifest(src, dst):
                if dst.name == form.META:
                    raise OSError("simulated failure")
                replace(src, dst)

            with patch.object(os, "replace", side_effect=fail_manifest), self.assertRaises(OSError):
                form.publish(folder, b"changed", {"version": 2})
            self.assertEqual((folder / form.CSV).read_bytes(), b"original")
            self.assertEqual(json.loads((folder / form.META).read_text()), {"version": 1})


if __name__ == "__main__":
    unittest.main()
