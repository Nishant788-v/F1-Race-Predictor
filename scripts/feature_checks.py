"""Shared offline tests and standard-library readers for saved feature pairs."""

import csv
import hashlib
import io
import json
import os
import tempfile
from collections import defaultdict
from contextlib import redirect_stdout, redirect_stderr
from itertools import groupby
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from podium.features import common


def records(path):
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def sample():
    rows = []
    for i in range(7):
        year, rd = (2024, i+1) if i < 4 else (2025, i-3)
        for driver, team, pos, pts in [("a", "red", i+1, 25 if not i else 0),
                                       ("b", "red", i+3, 15 if not i else 0),
                                       ("c", "blue", 12, 0)]:
            if driver == "b" and i == 1:
                continue
            rows.append(dict(season=year, round=rd, race_name=f"GP {i}",
                             race_date=f"{year}-03-0{rd}", circuit_id="test",
                             driver_id=driver, driver_name=driver.upper(), constructor_id=team,
                             finish_position=pos, status="Finished", points=pts,
                             grid=1 if driver == "a" else 2, position_text=str(pos)))
    return pd.DataFrame(rows)


class PairChecks:
    def setUp(self):
        self.data = sample()
        self.expected = self.spec.compute_features(self.data)

    def test_shuffle(self):
        actual = self.spec.compute_features(self.data.sample(frac=1, random_state=11))
        pd.testing.assert_frame_equal(actual, self.expected)

    def test_invalid_or_duplicate(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.spec.compute_features(pd.concat([self.data, self.data.head(1)]))
        for field, value in [("points", -1), ("finish_position", 0), ("driver_id", ""),
                             ("constructor_id", "bad id"), ("circuit_id", None),
                             ("status", "Unknown"), ("race_date", "2024-12-01")]:
            bad = self.data.copy()
            bad.loc[0, field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.spec.compute_features(bad)

    def test_current_race_and_teammate_leakage(self):
        # Change the third race so both teammates already have history to protect.
        self.data.loc[5, ["points", "finish_position", "status"]] = [12, 17, "Retired"]
        self.data.loc[5, "grid"] = 2
        actual = self.spec.compute_features(self.data)
        pd.testing.assert_frame_equal(actual.head(8), self.expected.head(8))
        self.assertFalse(actual.equals(self.expected))

    def test_future_leakage(self):
        later = self.data.season.eq(2025)
        self.data.loc[later, ["points", "finish_position"]] = [99, 7]
        self.data.loc[later, ["status", "grid"]] = ["Retired", 0]
        actual = self.spec.compute_features(self.data)
        pd.testing.assert_frame_equal(actual[~later], self.expected[~later])

    def test_constructor_isolation(self):
        other = self.data.constructor_id.eq("blue")
        self.data.loc[other, "points"] = 12
        self.data.loc[other, ["status", "grid"]] = ["Engine", 0]
        pd.testing.assert_frame_equal(self.spec.compute_features(self.data)[~other],
                                      self.expected[~other])

    def test_repeat_build_saved_bytes_and_hashes(self):
        source = common.SOURCE.read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            meta = common.build(self.spec, folder=folder)
            first = (folder / self.spec.CSV).read_bytes()
            common.build(self.spec, folder=folder)
            self.assertEqual(first, (folder / self.spec.CSV).read_bytes())
            self.assertNotIn(b"\r", first)
            self.assertEqual(first, (common.OUTPUT / self.spec.CSV).read_bytes())
            saved = json.loads((common.OUTPUT / self.spec.META).read_text(encoding="utf-8"))
            for field in meta.keys() - {"generated_at_utc"}:
                self.assertEqual(meta[field], saved[field])
            self.assertEqual(meta["source_sha256"], hashlib.sha256(source).hexdigest())
            self.assertEqual(meta["csv_sha256"], hashlib.sha256(first).hexdigest())
            self.assertEqual(source, common.SOURCE.read_bytes())

    def test_recovery_after_failed_manifest_replace(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            common.build(self.spec, folder=folder)
            before = {p: p.read_bytes() for p in folder.iterdir()}
            replace = os.replace

            def fail(src, dst):
                if dst.name == self.spec.META:
                    raise OSError("simulated failure")
                replace(src, dst)

            small = folder / "small.csv"
            self.data.to_csv(small, index=False)
            with patch.object(os, "replace", side_effect=fail), self.assertRaises(OSError):
                common.build(self.spec, small, folder)
            self.assertEqual(before, {p: p.read_bytes() for p in folder.iterdir() if p != small})

    def test_protect_unrelated_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            target = folder / self.spec.CSV
            target.write_bytes(b"personal file")
            with self.assertRaises(FileNotFoundError):
                common.build(self.spec, folder=folder)
            self.assertEqual(target.read_bytes(), b"personal file")

    def test_read_only_preview_and_bad_ids(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(common, "OUTPUT", Path(tmp)):
            folder = Path(tmp)
            common.build(self.spec, folder=folder)
            before = {p: p.stat().st_mtime_ns for p in folder.iterdir()}
            with patch.object(common, "build", side_effect=AssertionError):
                for args, n in [(["--preview"], 22), (["--all"], len(records(common.SOURCE))+1),
                                (["--driver", "norris", "--season", "2025"], 25)]:
                    out = io.StringIO()
                    with redirect_stdout(out):
                        common.main(self.spec, args)
                    self.assertEqual(len(out.getvalue().splitlines()), n)
                for flag in ["--team", "--driver", "--circuit"]:
                    with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                        common.main(self.spec, [flag, "invalid"])
            self.assertEqual(before, {p: p.stat().st_mtime_ns for p in folder.iterdir()})
            (folder / self.spec.CSV).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "checksum"):
                common.read_pair(folder, self.spec)

    def check_row(self, source, saved, values):
        for field in common.CONTEXT:
            self.assertEqual(source[field], saved[field])
        for field, value in zip(self.spec.DEFINITIONS, values, strict=True):
            if value is None:
                self.assertEqual(saved[field], "")
            else:
                self.assertAlmostEqual(float(saved[field]), value, places=12,
                                       msg=f"{field} for {source['race_date']} {source['driver_id']}")


def reference_finish(row):
    status = row["status"]
    if row["position_text"].isdigit() and (status in ("Finished", "Lapped") or status.startswith("+")):
        return int(row["finish_position"])
    return None


def reference_grid(row):
    slot = int(row["grid"])
    if row["status"] not in ("Withdrew", "Did not start") and 1 <= slot <= row["field_size"]:
        return slot
    return None


def season_sample():
    """Four drivers, one missed race, a transfer and a season boundary."""
    rows = []
    for i in range(14):
        year, rd = 2024 + i // 7, i % 7 + 1
        for j, driver in enumerate("abcd"):
            if i == 3 and driver == "b":
                continue
            team = ("rrss" if i < 7 else "srrs")[j]
            pos = 1 + (i + j) % 4
            rows.append(dict(season=year, round=rd, race_date=f"{year}-05-0{rd}",
                             race_name=f"GP {rd}", circuit_id="track", driver_id=driver,
                             driver_name=driver.upper(), constructor_id=team, grid=j+1,
                             position_text=str(pos), finish_position=pos,
                             points=4-pos, status="Finished"))
    return pd.DataFrame(rows)


class PerformanceChecks(PairChecks):
    """Replay races in plain Python. Only publish results to history after the GP."""

    def compare_history(self, source, saved):
        self.assertEqual(len(saved), len(source))
        drivers, teams = defaultdict(list), defaultdict(list)
        ordered = sorted(source, key=lambda r: (r["race_date"], r["driver_id"]))
        for _, group in groupby(zip(ordered, saved), lambda pair: pair[0]["race_date"]):
            race = list(group)
            entries = defaultdict(list)
            for row, actual in race:
                driver, team = row["driver_id"], row["constructor_id"]
                expected = self.reference(drivers[driver], teams[team])
                self.check_row(row, actual, expected)
                entries[team].append(dict(row, field_size=len(race)))
            for team, members in entries.items():
                teams[team].append(members)
                for row in members:
                    others = [r for r in members if r is not row]
                    drivers[row["driver_id"]].append(dict(row, others=others))

    def test_all_saved_values_independently(self):
        self.compare_history(records(common.SOURCE), records(common.OUTPUT / self.spec.CSV))

    def test_changed_source_blocks_publication(self):
        raw = common.SOURCE.read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(Path, "read_bytes", side_effect=[raw, raw + b"\n"]):
                with self.assertRaisesRegex(ValueError, "Source checksum"):
                    common.build(self.spec, folder=Path(tmp))
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_historical_event_dependencies(self):
        frame = season_sample()
        baseline = self.spec.compute_features(frame)
        frame.loc[0, ["status", "grid", "points", "finish_position"]] = ["Engine", 0, 0, 4]
        after = self.spec.compute_features(frame)
        pd.testing.assert_frame_equal(after.iloc[:4], baseline.iloc[:4])
        self.assertFalse(after.iloc[4].equals(baseline.iloc[4]))
        # Unrelated drivers on the other team before the mid-season transfer.
        unrelated = frame.season.eq(2024) & frame.constructor_id.eq("s")
        pd.testing.assert_frame_equal(after[unrelated], baseline[unrelated])
        if self.spec.VERSION not in ("0.6.4", "0.6.7"):
            others = frame.driver_id.ne("a")
            pd.testing.assert_frame_equal(after[others], baseline[others])
        if self.spec.VERSION != "0.6.4":
            pd.testing.assert_frame_equal(after.tail(8), baseline.tail(8))

    def test_windows_transfer_missed_race_and_season_boundary(self):
        frame = season_sample()
        actual = self.spec.compute_features(frame)
        saved = list(csv.DictReader(io.StringIO(actual.to_csv(index=False))))
        source = list(csv.DictReader(io.StringIO(frame.to_csv(index=False))))
        self.compare_history(source, saved)

    def test_missing_columns(self):
        for field in ("status", "constructor_id", "points", "finish_position"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.spec.compute_features(self.data.drop(columns=field))
