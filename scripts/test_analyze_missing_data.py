"""Checks for Step 3 counts, evidence, read-only views and report publication."""

import hashlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd

import analyze_missing_data as analysis
import build_combined_features as combined
import feature_common as common
import validate_feature_inputs as inputs


class MissingCountsTests(unittest.TestCase):
    def setUp(self):
        self.raw = (b"season,round,driver_id,empty,complete,mixed\n"
                    b"2025,1,norris,,0,0.0\n2025,2,norris,,0.0,\n")
        self.mask = inputs.read_csv(self.raw).set_index(common.KEY).eq("")

    def test_all_empty_complete_and_zero(self):
        self.assertEqual(self.mask.sum().tolist(), [2, 0, 1])
        counts = analysis.stats(self.mask)
        self.assertEqual(counts["missing_count"], 3)
        self.assertEqual(counts["missing_pct"], 50)
        self.assertEqual(counts["incomplete_rows"], 2)
        self.assertEqual(analysis.stats(self.mask[["complete"]])["complete_rows"], 2)
        self.assertEqual(analysis.stats(self.mask[["empty"]])["missing_pct"], 100)

    def test_empty_denominator_is_undefined(self):
        empty = analysis.stats(self.mask.head(0))
        self.assertIsNone(empty["missing_pct"])
        self.assertIsNone(empty["dropna_loss_pct"])

    def test_independent_reader_detects_disagreement(self):
        names = analysis.verify_counts(self.raw, self.mask)
        self.assertEqual(names["2025", "1", "norris"], ["empty"])
        self.mask.iloc[0, 2] = True
        with self.assertRaisesRegex(ValueError, "disagree"):
            analysis.verify_counts(self.raw, self.mask)

    def test_independent_reader_rejects_duplicate_key(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            analysis.verify_counts(self.raw.replace(b"2025,2", b"2025,1"), self.mask)

    def test_swapped_blanks_with_equal_totals(self):
        raw = self.raw.replace(b"0,0.0", b",0.0")
        mask = inputs.read_csv(raw).set_index(common.KEY).eq("")
        mask.iloc[:, 1:] = mask.iloc[::-1, 1:].to_numpy().copy()
        with self.assertRaisesRegex(ValueError, "disagree"):
            analysis.verify_counts(raw, mask)


class ReasonTests(unittest.TestCase):
    def test_distinct_first_appearance_rules(self):
        for name, expected in [
            ("wins_last_5", "no_driver_history"),
            ("team_wins_last_5", "first_constructor_appearance"),
            ("circuit_wins", "first_driver_at_circuit"),
            ("team_circuit_wins", "first_constructor_at_circuit"),
            ("races_since_last_dnf", "no_recorded_dnf"),
            ("prior_races_count", "unexpected"),
            ("new_metric", "unresolved"),
        ]:
            with self.subTest(name=name):
                self.assertEqual(analysis.reason(name, [], [], [], True), expected)

    def test_no_teammate_vs_zero_pair_points(self):
        r = SimpleNamespace(finish_pair=False, grid_pair=False, pair_points=0)
        name = "teammate_points_share_last_10"
        self.assertEqual(analysis.reason(name, [r], [], [1], True), "no_finish_pair")
        self.assertEqual(analysis.reason("teammate_avg_grid_gap_last_10", [r], [], [1], True),
                         "no_grid_pair")
        r.finish_pair = True
        self.assertEqual(analysis.reason(name, [r], [], [1], True), "zero_pair_points")
        r.pair_points = 1
        self.assertEqual(analysis.reason(name, [r], [], [1], True), "unexpected")

    def test_finish_before_grid_and_positive_gain(self):
        r = SimpleNamespace(valid_finish=False, valid_gain=False, positive_gain=False)
        name = "best_recovery_last_10"
        self.assertEqual(analysis.reason(name, [r], [], [1], False), "no_eligible_finish")
        r.valid_finish = True
        self.assertEqual(analysis.reason(name, [r], [], [1], False), "invalid_grid")
        r.valid_gain = True
        self.assertEqual(analysis.reason(name, [r], [], [1], False), "no_positive_recovery")
        self.assertEqual(analysis.reason("positions_gained_std_last_10", [r], [], [1], False),
                         "insufficient_observations")

    def test_five_and_ten_appearance_windows_and_prior_starts(self):
        start = SimpleNamespace(started=True, valid_finish=True)
        dns = SimpleNamespace(started=False, valid_finish=False)
        prior = [start, start] + [dns] * 5
        self.assertEqual(analysis.reason("driver_dnf_rate_last_5", prior, [], [], False), "zero_starts")
        self.assertEqual(analysis.reason("driver_dnf_rate_last_10", prior, [], [], False), "unexpected")
        self.assertEqual(analysis.reason("points_std_last_5", prior, [], [], False), "unexpected")
        self.assertEqual(analysis.reason("finish_std_last_5", prior, [], [], False), "no_eligible_finish")
        self.assertEqual(analysis.reason("team_dnf_rate_last_5", prior, [], [0], False), "zero_starts")


class SnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables, cls.meta = analysis.analyze()

    def test_snapshot_and_all_breakdowns_reconcile(self):
        self.assertEqual(self.meta["cells"], 159392)
        self.assertEqual(self.meta["missing_count"], 9332)
        self.assertEqual(self.meta["complete_rows"], 1227)
        self.assertEqual(self.meta["incomplete_rows"], 1117)
        self.assertEqual(len(self.meta["complete_features"]), 11)
        self.assertEqual(self.meta["most_missing_features"], ["circuit_avg_positions_gained"])
        for name, table in self.tables.items():
            self.assertEqual(table.missing_count.sum(), 9332, name)
        causes = self.meta["missing_by_reason"]
        self.assertEqual(sum(causes.values()), 9332)
        self.assertEqual(causes["unexpected"] + causes["unresolved"], 0)
        for row in self.tables["summary"].itertuples():
            counts = self.meta["reasons_by_feature"].get(row.feature, {})
            self.assertEqual(sum(counts.values()), row.missing_count, row.feature)
        for row in self.tables["by_record"].itertuples():
            total = sum(int(item.split("=")[1]) for item in row.reasons.split("|") if item)
            self.assertEqual(total, row.missing_count)

    def test_real_records_and_team_race_boundary(self):
        records = self.tables["by_record"].set_index(common.KEY)
        for driver in ("norris", "ricciardo"):
            self.assertEqual(records.loc[("2022", "1", driver), "missing_count"], 57)
            self.assertIn("zero_pair_points=1", records.loc[("2022", "2", driver), "reasons"])
        self.assertEqual(records.loc[("2023", "5", "stroll"), "reasons"], "invalid_grid=1")
        self.assertEqual(records.loc[("2025", "6", "norris"), "missing_count"], 0)
        self.assertEqual(self.tables["by_season"].iloc[0].complete_rows, 0)

    def test_deterministic_reports_preserve_sources(self):
        def snapshot():
            return {**combined.checksums(analysis.DATA), **{
                name: common.digest((analysis.DATA / "features" / name).read_bytes())
                for name in (combined.CSV, combined.META)}}

        before = snapshot()
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / "analysis"
            analysis.publish(folder, self.tables, self.meta)
            first = {p.name: p.read_bytes() for p in folder.iterdir()}
            analysis.publish(folder, *analysis.analyze())
            self.assertEqual(first, {p.name: p.read_bytes() for p in folder.iterdir()})
            manifest = json.loads(first[analysis.META])
            for name, checksum in manifest["report_sha256"].items():
                self.assertEqual(hashlib.sha256(first[name]).hexdigest(), checksum)
            for name, raw in first.items():
                self.assertEqual(raw, (analysis.DATA / "analysis" / name).read_bytes())
        self.assertEqual(snapshot(), before)

    def test_rollback_after_partial_publication(self):
        replace = os.replace

        def fail_last(src, dst):
            if dst.name == analysis.META:
                raise OSError("interrupted")
            replace(src, dst)

        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            old = folder / "missing_data_summary.csv"
            old.write_bytes(b"previous")
            with patch("os.replace", side_effect=fail_last), self.assertRaisesRegex(OSError, "interrupted"):
                analysis.publish(folder, self.tables, self.meta)
            self.assertEqual(list(folder.iterdir()), [old])
            self.assertEqual(old.read_bytes(), b"previous")

    def test_read_only_views(self):
        with patch.object(analysis, "publish", side_effect=AssertionError), \
                patch.object(analysis, "analyze", return_value=(self.tables, self.meta)):
            for option, content in [
                ("--summary", "1,117"), ("--by-feature", "circuit_avg_positions_gained"),
                ("--by-group", "consistency"), ("--by-season", "2022"),
                ("--by-driver", "norris"), ("--by-constructor", "mclaren"),
                ("--by-circuit", "miami"), ("--driver norris", "309 missing cells"),
            ]:
                with redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(analysis.main(option.split()), 0)
                self.assertIn(content, output.getvalue())


if __name__ == "__main__":
    unittest.main()
