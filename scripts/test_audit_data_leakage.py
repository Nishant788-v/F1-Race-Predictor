"""Quick production probes for CI. Run audit_data_leakage.py for every mutation."""

import io
import tempfile
import unittest
from statistics import pstdev
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import numpy as np

import audit_data_leakage as audit


class MutationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frame, cls.changed = audit.scenario()
        cls.baseline = audit.production(cls.frame)
        cls.modified = audit.production(cls.changed)
        cls.events = audit.races(cls.frame)

    def effects(self, driver, feature):
        column = audit.NAMES.index(feature)
        changed = audit.differences(self.baseline[:, column], self.modified[:, column])[2]
        return [n for n, indices in enumerate(self.events)
                if any(changed[i] and self.frame.at[i, "driver_id"] == driver for i in indices)]

    def test_missed_race_dns_and_start_expiration(self):
        # A misses event 3 entirely. Event 4 occupies an appearance but no start.
        self.assertEqual(self.effects("a", "avg_points_last_5"), [2, 4, 5, 6, 7])
        self.assertEqual(self.effects("a", "driver_dnf_rate_last_10"), [2, *range(4, 13)])
        # At 4 and 5 the samples are mirror images with equal population spread.
        col = audit.NAMES.index("points_std_last_10")
        for event in (4, 5):
            row = self.events[event][0]
            self.assertAlmostEqual(self.baseline[row, col], pstdev([0, 8, 8]))
            self.assertAlmostEqual(self.modified[row, col], pstdev([0, 0, 8]))
        self.assertEqual(self.effects("a", "points_std_last_10"), [2, *range(6, 14)])
        self.assertEqual(self.modified[self.events[14][0], col], 0)

    def test_constructor_and_previous_teammate_boundaries(self):
        # B stays with red. C joins red at the season boundary, after five team races.
        self.assertEqual(self.effects("b", "team_avg_points_last_5"), list(range(2, 7)))
        self.assertEqual(self.effects("b", "team_mechanical_dnf_rate_last_10"), list(range(2, 12)))
        self.assertEqual(self.effects("b", "teammate_comparison_count"), list(range(2, 12)))
        self.assertEqual(self.effects("c", "team_avg_points_last_5"), [6])
        self.assertEqual(self.effects("c", "teammate_comparison_count"), [])
        self.assertEqual(self.effects("b", "avg_points_last_5"), [])

    def test_expanding_history_and_streak_follow_driver(self):
        self.assertEqual(self.effects("a", "circuit_avg_points"), list(range(5, 18, 2)))
        for name in ("consecutive_finishes", "races_since_last_dnf"):
            self.assertEqual(self.effects("a", name), [2, *range(4, 18)])
        self.assertEqual(self.effects("a", "team_avg_points_last_5"), [2, 4, 5])

    def test_all_other_dependencies_match_reference(self):
        for frame, actual in [(self.frame, self.baseline), (self.changed, self.modified)]:
            self.assertEqual(audit.compare(audit.reconstruct(frame), actual)["mismatches"], 0)

    def test_structural_mutation_and_current_race_exclusion(self):
        target = self.events[7]
        altered = self.frame.copy()
        audit.change_results(altered, target)
        self.assertTrue(altered.loc[target, "finish_position"].is_unique)
        for field in audit.OUTCOMES:
            self.assertFalse(altered.loc[target, field].equals(self.frame.loc[target, field]), field)
        actual = audit.current_probe(self.frame, target)
        self.assertEqual(audit.compare(self.baseline[target], actual)["mismatches"], 0)

    def test_detect_current_and_future_dependencies_in_builder(self):
        builder = audit.combined.BUILDERS["driver_form"]
        original = builder.compute_features

        def leaky(frame):
            result = original(frame)
            # The column name still looks legitimate.
            result["avg_points_last_5"] = frame.points.astype(float)
            result["avg_finish_last_5"] = frame.groupby("driver_id").finish_position.shift(-1)
            return result

        target = self.events[6]
        end = int(target[-1]) + 1
        with patch.object(builder, "compute_features", leaky):
            contaminated = audit.production(self.frame)
            current = audit.current_probe(self.frame, target)
            changed, removed = audit.future_probe(self.frame, end)
        self.assertGreater(audit.compare(contaminated[target], current)["mismatches"], 0)
        for candidate in (changed, removed):
            self.assertGreater(audit.compare(contaminated[:end], candidate)["mismatches"], 0)

    def test_future_transfers_and_truncation(self):
        end = int(self.events[5][-1]) + 1
        for actual in audit.future_probe(self.frame, end):
            self.assertEqual(audit.compare(self.baseline[:end], actual)["mismatches"], 0)

    def test_positive_controls_must_trigger(self):
        controls = audit.positive_controls(self.frame, self.baseline)
        self.assertTrue(all(r["detected_cells"] > 0 for r in controls))
        self.assertIn("Detect six appearances", [r["method"] for r in controls])

    def test_missing_and_zero_are_distinct(self):
        results = audit.compare(np.array([np.nan, np.nan, 0., 1.]),
                                np.array([np.nan, 0., np.nan, 1. + 1e-14]))
        self.assertEqual(results["exact_matches"], 1)
        self.assertEqual(results["numeric_differences"], 1)
        self.assertEqual(results["missing_mismatches"], 2)
        self.assertEqual(results["mismatches"], 2)
        self.assertEqual(results["status"], "FAIL")


class ArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = audit.hashes(audit.DATA)
        cls.source, cls.saved = audit.load_archive(audit.DATA, cls.before)

    def test_independent_replay_and_report_integrity(self):
        expected = audit.reconstruct(self.source)
        result = audit.compare(expected, self.saved)
        self.assertEqual(result["mismatches"], 0)
        summary, reports = audit.read_reports()
        # Independent library versions can differ in the last floating point bit.
        for key in ("records_checked", "values_checked", "missing_checks", "missing_mismatches", "mismatches"):
            self.assertEqual(summary["replay"][key], result[key])
        self.assertLessEqual(summary["replay"]["max_difference"], audit.TOLERANCE)
        self.assertEqual(summary["current"]["mismatches"], 0)
        self.assertEqual(summary["executed_checks"], "PASS")
        self.assertEqual([r["feature"] for r in reports[audit.REPORTS[0]]], audit.NAMES)
        for name in audit.REPORTS[:3]:
            rows = reports[name]
            self.assertTrue(all(r["status"] == "PASS" for r in rows))
            for key in ("values_checked", "missing_checks", "exact_matches"):
                self.assertEqual(sum(int(r[key]) for r in rows), summary["replay"][key])
            self.assertEqual(sum(int(r["future_values_checked"]) for r in rows),
                             summary["future_values_checked"])
            self.assertEqual(audit.csv_bytes(rows), (audit.DATA / "analysis" / name).read_bytes())
        checks = reports[audit.REPORTS[-1]]
        self.assertEqual({r["status"] for r in checks}, {"PASS", "NOT TESTED", "INCONCLUSIVE"})
        self.assertEqual(sum("future after" in r["method"] for r in checks),
                         2 * len(audit.future_cutoffs(self.source)))
        self.assertEqual(self.before, audit.hashes(audit.DATA))

    def test_whole_race_partitions_and_boundaries(self):
        parts = list(audit.partitions(self.source).values())
        self.assertEqual(sum(p["records"] for p in parts), len(self.source))
        self.assertEqual(sum(p["races"] for p in parts), len(audit.races(self.source)))
        self.assertTrue(all(a["last"] < b["first"] for a, b in zip(parts, parts[1:])))
        ends = audit.future_cutoffs(self.source)
        for _, group in self.source.groupby("season"):
            self.assertGreaterEqual(sum(i + 1 in ends for i in group.index), 3)
            if group.index[-1] + 1 < len(self.source):
                self.assertIn(group.index[-1] + 1, ends)

    def test_partition_rejects_duplicate_and_temporal_overlap(self):
        bad = self.source.copy()
        bad.loc[1] = bad.loc[0]
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            audit.partitions(bad)
        bad = self.source.copy()
        bad.loc[bad.season == "2025", "race_date"] = "2024-01-01"
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            audit.partitions(bad)

    def test_reject_tampered_report(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(audit, "hashes", return_value=self.before):
            folder = Path(directory) / "analysis"
            folder.mkdir()
            raw = (audit.DATA / "analysis" / audit.SUMMARY).read_bytes()
            (folder / audit.SUMMARY).write_bytes(raw)
            (folder / audit.REPORTS[0]).write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "checksum"):
                audit.read_reports(folder.parent)

    def test_previews_are_read_only(self):
        paths = [audit.DATA / "analysis" / f for f in [audit.SUMMARY, *audit.REPORTS]]
        before = [path.stat().st_mtime_ns for path in paths]
        with patch.object(audit, "audit", side_effect=AssertionError("unexpected generation")):
            for option in ("--summary", "--by-feature", "--by-group", "--by-season",
                           "--driver norris", "--season 2025", "--failures"):
                with redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(audit.main(option.split()), 0)
                self.assertTrue(output.getvalue())
            with self.assertRaisesRegex(ValueError, "Unknown driver"):
                audit.main(["--driver", "absent"])
        self.assertEqual(before, [path.stat().st_mtime_ns for path in paths])
        self.assertEqual(self.before, audit.hashes(audit.DATA))


if __name__ == "__main__":
    unittest.main()
