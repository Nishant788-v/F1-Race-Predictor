"""Regression tests for pairwise statistics and the saved analysis reports."""

import hashlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

import analyze_feature_correlations as corr
import verify_feature_correlations as reference


def pair(x, y, minimum=2):
    return corr.coefficients(np.array(x, float), np.array(y, float), minimum)


class StatisticsTests(unittest.TestCase):
    def test_perfect_positive_and_negative(self):
        for sign in (-1, 1):
            n, status, p, s = pair([1, 2, 3], [sign * x for x in (2, 4, 6)])
            self.assertEqual((n, status), (3, "defined"))
            self.assertAlmostEqual(p, sign)
            self.assertAlmostEqual(s, sign)

    def test_nonconstant_zero_correlation(self):
        _, status, p, s = pair([-2, -1, 0, 1, 2], [4, 1, 0, 1, 4])
        self.assertEqual(status, "defined")
        self.assertAlmostEqual(p, 0)
        self.assertAlmostEqual(s, 0)

    def test_monotonic_nonlinear(self):
        _, _, p, s = pair([0, 1, 2, 3, 4], [0, 1, 4, 9, 16])
        self.assertLess(p, 0.99)
        self.assertAlmostEqual(s, 1)

    def test_tied_ranks_after_exclusion(self):
        # The missing y excludes the x=2 row before ranking x.
        x = [1, 2, 3, 3, 4]
        y = [0, None, 1, 2, 3]
        self.assertEqual(reference.ranks([1, 3, 3, 4]), [1, 2.5, 2.5, 4])
        n, _, _, s = pair(x, y)
        self.assertEqual(n, 4)
        self.assertAlmostEqual(s, 4.5 / (4.5 * 5) ** 0.5)

    def test_constant_on_shared_rows_only(self):
        n, status, p, s = pair([5, 5, 5, 0], [1, 2, 3, None])
        self.assertEqual((n, status), (3, "constant"))
        self.assertTrue(np.isnan(p) and np.isnan(s))

    def test_insufficient_and_threshold_boundary(self):
        self.assertEqual(pair([1, 2, None], [4, 5, 6], 3)[1], "insufficient")
        self.assertEqual(pair([1, 2, 3], [4, 5, 6], 3)[1], "defined")
        with self.assertRaisesRegex(ValueError, "at least 2"):
            corr.calculate(pd.DataFrame(), {}, 1)

    def test_classification_boundaries_use_magnitude(self):
        for lower, label in [(0.95, "Very high"), (0.90, "High"), (0.70, "Strong"),
                             (0.50, "Moderate"), (0.30, "Weak"), (0, "Very weak")]:
            self.assertEqual(corr.strength(-lower), label)
            self.assertEqual(corr.strength(lower), label)
        self.assertEqual(corr.strength(np.nan), "Undefined")


class MatrixTests(unittest.TestCase):
    def setUp(self):
        self.frame = pd.DataFrame({"grid": [0, 1, 2, None], "finish": [2, 1, 0, 3],
                                   "points": [None, None, 2, 5], "wins": [1, 1, 1, 1]})
        self.groups = {"form": ["grid", "finish"], "results": ["points", "wins"]}
        self.matrices, self.pairs = corr.calculate(self.frame, self.groups, 2)

    def test_pairwise_deletion_preserves_zero(self):
        counts = self.matrices["counts"]
        self.assertEqual(counts.loc["grid", "finish"], 3)
        self.assertEqual(counts.loc["finish", "points"], 2)
        self.assertEqual(counts.loc["grid", "points"], 1)
        self.assertEqual(self.matrices["pearson"].loc["grid", "finish"], -1)
        self.assertTrue(np.isnan(self.matrices["pearson"].loc["grid", "points"]))

    def test_names_symmetry_and_diagonal(self):
        for table in self.matrices.values():
            self.assertEqual(list(table), list(self.frame))
            self.assertEqual(list(table.index), list(self.frame))
            np.testing.assert_equal(table.to_numpy(), table.to_numpy().T)
        for method in corr.METHODS:
            np.testing.assert_equal(self.matrices[method].values.diagonal(), [1, 1, 1, np.nan])

    def test_no_duplicate_pairs_or_self_comparisons(self):
        keys = {frozenset((p.feature_a, p.feature_b)) for p in self.pairs.itertuples()}
        self.assertEqual(len(keys), 6)
        self.assertEqual(len(self.pairs), 6)
        self.assertTrue(all(len(k) == 2 for k in keys))
        self.assertEqual(self.pairs.potential_redundancy.sum(), 2)
        with self.assertRaisesRegex(ValueError, "unique"):
            corr.calculate(self.frame, {"one": ["grid", "grid"]})

    def test_group_statistics_skip_undefined(self):
        summary = corr.group_summary(self.pairs)
        self.assertEqual(summary.pairs.tolist(), [1, 4, 1])
        self.assertEqual(summary.undefined.tolist(), [0, 3, 1])
        self.assertEqual(summary.pearson_mean_abs.iloc[1], 1)
        self.assertTrue(np.isnan(summary.spearman_median_abs.iloc[2]))

    def test_near_constant_excludes_blanks(self):
        frame = pd.DataFrame({"rare": [0] * 19 + [1, None], "same": [2] * 21,
                              "empty": [np.nan] * 21})
        _, pairs = corr.calculate(frame, {"g": list(frame)}, 2)
        result = corr.diagnostics(frame, pairs, 2)
        self.assertEqual(result["near_constant_features"]["rare"]["share"], 0.95)
        self.assertEqual(result["constant_features"], ["same"])
        self.assertEqual(result["insufficient_features"], ["empty"])
        self.assertEqual(len(pairs), 3)
        self.assertTrue(pairs.pearson.isna().all())

    def test_reference_rejects_bad_matrix(self):
        source = pd.concat([pd.DataFrame({f"id{i}": range(4) for i in range(8)}), self.frame], axis=1)
        raw = source.to_csv(index=False).encode()
        files = corr.serialize(self.matrices, self.pairs)
        self.assertEqual(reference.verify(raw, files, self.groups, 2)["undefined_pairs"], 4)
        files["pearson_correlation_matrix.csv"] = files["pearson_correlation_matrix.csv"].replace(
            b"-1.0", b"-0.5", 1)
        with self.assertRaisesRegex(ValueError, "Asymmetric"):
            reference.verify(raw, files, self.groups, 2)


class ArchiveTests(unittest.TestCase):
    def test_saved_reports_independently_verified(self):
        result = reference.verify_saved()
        self.assertEqual((result["features"], result["pairs_checked"]), (68, 2278))
        self.assertEqual(result["coefficients_checked"], 4556)
        self.assertEqual(result["mismatches"], 0)
        self.assertEqual(result["undefined_pairs"], 4)
        self.assertLessEqual(max(result["max_absolute_error"].values()), reference.TOLERANCE)

    def test_saved_pair_subsets_and_group_totals(self):
        folder = corr.DATA / "analysis"
        pairs = pd.read_csv(folder / "feature_correlation_pairs.csv")
        high = pd.read_csv(folder / "highly_correlated_features.csv")
        undefined = pd.read_csv(folder / "undefined_correlation_pairs.csv")
        groups = pd.read_csv(folder / "feature_group_correlations.csv")
        flagged = pairs.pearson.abs().ge(0.90) | pairs.spearman.abs().ge(0.90)
        pd.testing.assert_frame_equal(high, pairs[flagged].reset_index(drop=True))
        self.assertEqual(undefined.feature_a.tolist(), ["team_prior_races_count"] * 4)
        self.assertTrue(undefined.status.eq("constant").all())
        self.assertEqual(len(groups), 36)
        self.assertEqual(groups.high_either.sum(), len(high))
        self.assertEqual(groups.undefined.sum(), len(undefined))
        self.assertEqual(groups.pairs.sum(), len(pairs))
        self.assertEqual(pairs.large_method_gap.sum(), 29)

    def test_determinism_source_preservation_and_metadata(self):
        def snapshot():
            paths = list((corr.DATA / "features").glob("combined_*"))
            paths.extend((corr.DATA / "analysis").glob("missing_data_*"))
            return {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}

        before = snapshot()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "reports"
            pairs, meta = corr.build(output=folder)
            self.assertEqual(meta, json.loads((folder / corr.META).read_bytes()))
            self.assertIsNotNone(datetime.fromisoformat(meta["generated_at_utc"]).tzinfo)
            self.assertEqual(meta["combined_sha256"], before[corr.DATA / "features/combined_features.csv"])
            self.assertEqual(meta["min_observations"], 30)
            self.assertEqual(meta["flagged_pairs"], 24)
            self.assertEqual(int(corr.group_summary(pairs).pairs.sum()), 2278)
            raw = {name: (folder / name).read_bytes() for name in meta["report_sha256"]}
            for name, payload in raw.items():
                self.assertNotIn(b"\r", payload)
                self.assertEqual(hashlib.sha256(payload).hexdigest(), meta["report_sha256"][name])
            _, _, frame = corr.load_features(corr.DATA)
            self.assertEqual(raw, corr.serialize(*corr.calculate(frame, corr.combined.GROUPS)))
        self.assertEqual(before, snapshot())

    def test_failed_publication_restores_old_reports(self):
        real = os.replace

        def interrupt(src, dst):
            if dst.name == corr.META:
                raise OSError("interrupted")
            real(src, dst)

        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            path = folder / "feature_correlation_pairs.csv"
            path.write_bytes(b"previous")
            files = {path.name: b"replacement", "highly_correlated_features.csv": b"new", corr.META: b"{}"}
            with patch("os.replace", side_effect=interrupt), self.assertRaisesRegex(OSError, "interrupted"):
                corr.publish_reports(folder, files)
            self.assertEqual(list(folder.iterdir()), [path])
            self.assertEqual(path.read_bytes(), b"previous")

    def test_every_preview_is_read_only(self):
        _, _, frame = corr.load_features(corr.DATA)
        result = corr.calculate(frame, corr.combined.GROUPS)
        with patch.object(corr, "calculate", return_value=result), \
                patch.object(corr, "load_features", return_value=(None, None, frame)), \
                patch.object(corr, "build", side_effect=AssertionError):
            for command, expected in [
                ("--summary", "2,278 pairs"), ("--top 20", "Top 20"),
                ("--positive", "+0.99415"), ("--negative", "-0.98749"),
                ("--threshold 0.90", "19 of 19"), ("--group reliability", "driver_dnf_rate_last_10"),
                ("--feature avg_points_last_5", "67 of 67"), ("--method spearman", "+0.98737"),
            ]:
                with self.subTest(command=command), redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(corr.main(command.split()), 0)
                    self.assertIn(expected, output.getvalue())


if __name__ == "__main__":
    unittest.main()
