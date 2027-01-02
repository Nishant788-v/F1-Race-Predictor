"""Integration tests. Never regenerate the repository's saved datasets."""

import csv
import hashlib
import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import pandas as pd

import build_combined_features as combined
from podium.features import common
import validate_feature_inputs as inputs
from verify_combined_features import verify

DATA = combined.DATA
FOLDER = DATA / "features"


class JoinTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Two complete races include drivers who appear in both rounds.
        cls.source = inputs.read_csv((DATA / inputs.SOURCE).read_bytes()).head(40)
        cls.originals = {
            family: inputs.read_csv((FOLDER / b.CSV).read_bytes()).head(40)
            for family, b in combined.BUILDERS.items()
        }

    def setUp(self):
        self.tables = {family: frame.copy() for family, frame in self.originals.items()}

    def test_shuffled_inputs_use_keys_and_restore_chronology(self):
        expected = combined.combine(self.source, self.tables)
        shuffled = {name: df.sample(frac=1, random_state=i)
                    for i, (name, df) in enumerate(self.tables.items())}
        actual = combined.combine(self.source.iloc[::-1], shuffled)
        pd.testing.assert_frame_equal(expected, actual)
        self.assertTrue(actual.race_date.is_monotonic_increasing)

    def test_duplicate_source_key(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            combined.combine(pd.concat([self.source, self.source.head(1)]), self.tables)

    def test_duplicate_feature_key(self):
        table = self.tables["grid"]
        self.tables["grid"] = pd.concat([table, table.head(1)])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            combined.combine(self.source, self.tables)

    def test_missing_row(self):
        self.tables["constructor"] = self.tables["constructor"].iloc[1:]
        with self.assertRaisesRegex(ValueError, "missing"):
            combined.combine(self.source, self.tables)

    def test_unexpected_key_despite_same_size(self):
        self.tables["circuit"].loc[0, "driver_id"] = "unknown"
        with self.assertRaisesRegex(ValueError, "unexpected"):
            combined.combine(self.source, self.tables)

    def test_conflicting_context(self):
        self.tables["reliability"].loc[0, "constructor_id"] = "different"
        with self.assertRaisesRegex(ValueError, "conflicting race context"):
            combined.combine(self.source, self.tables)

    def test_overlapping_family_definitions_cannot_add_suffixes(self):
        names = combined.GROUPS["constructor"].copy()
        names[0] = combined.GROUPS["driver_form"][0]
        self.tables["constructor"].columns = common.CONTEXT + names
        with patch.dict(combined.GROUPS, constructor=names):
            with self.assertRaisesRegex(ValueError, "duplicate feature"):
                combined.combine(self.source, self.tables)

    def test_rejects_extra_outcome_column(self):
        self.tables["driver_form"]["points"] = "10"
        with self.assertRaisesRegex(ValueError, "unexpected"):
            combined.combine(self.source, self.tables)

    def test_exact_decimals_zero_and_blank_remain_distinct(self):
        values = ["0.123456789012345678901", "0", ""]
        self.tables["grid"].loc[:2, "avg_grid_last_5"] = values
        result = combined.combine(self.source, self.tables).set_index(common.KEY)
        keys = pd.MultiIndex.from_frame(self.tables["grid"].head(3)[common.KEY])
        self.assertEqual(result.loc[keys, "avg_grid_last_5"].tolist(), values)


class BuildTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.output = self.root / "output"

    def copy_inputs(self):
        (self.root / "features").mkdir()
        (self.root / inputs.SOURCE).parent.mkdir()
        shutil.copyfile(DATA / inputs.SOURCE, self.root / inputs.SOURCE)
        for builder in inputs.BUILDERS:
            for name in (builder.CSV, builder.META):
                shutil.copyfile(FOLDER / name, self.root / "features" / name)

    def test_repeat_build_and_metadata_preserve_inputs(self):
        before = combined.checksums(DATA)
        first = combined.build(output=self.output)
        raw = (self.output / combined.CSV).read_bytes()
        self.assertNotIn(b"\r", raw)
        self.assertEqual(first["csv_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(first["source_sha256"], before[inputs.SOURCE.name])
        self.assertEqual(first["primary_key"], ["season", "round", "driver_id"])
        self.assertEqual(first["validation"]["inputs_passed"], 8)
        self.assertEqual(sum(first["missing_by_feature"].values()), first["missing_cells"])
        for builder in inputs.BUILDERS:
            self.assertEqual(first["input_sha256"][builder.CSV], before[builder.CSV])
            self.assertEqual(first["input_metadata_sha256"][builder.META], before[builder.META])
            for name in inputs.feature_names(builder):
                self.assertEqual(first["feature_sources"][name], builder.CSV)
        second = combined.build(output=self.output)
        self.assertEqual(raw, (self.output / combined.CSV).read_bytes())
        self.assertEqual(raw, (FOLDER / combined.CSV).read_bytes())
        self.assertEqual(second, json.loads((self.output / combined.META).read_bytes()))
        for meta in (first, second):
            meta.pop("generated_at_utc")
        self.assertEqual(first, second)
        self.assertEqual(before, combined.checksums(DATA))

    def test_missing_file(self):
        self.copy_inputs()
        (self.root / "features/grid_features.csv").unlink()
        with self.assertRaisesRegex(FileNotFoundError, "grid_features"):
            combined.build(self.root, self.output)
        self.assertFalse(self.output.exists())

    def test_invalid_metadata_and_bad_checksum_block_all_joins(self):
        self.copy_inputs()
        folder = self.root / "features"
        (folder / "grid_metadata.json").write_text("[]", encoding="utf-8")
        file = folder / "circuit_features.csv"
        file.write_bytes(file.read_bytes().replace(b"\n", b"\r\n"))
        with patch.object(combined, "combine", side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, "grid_metadata.json") as err:
                combined.build(self.root, self.output)
        self.assertIn("csv_sha256", str(err.exception))
        self.assertFalse(self.output.exists())

    def test_changed_inputs_cancel_publication(self):
        with patch.object(combined, "checksums", side_effect=[combined.checksums(DATA), {}]):
            with self.assertRaisesRegex(ValueError, "changed during generation"):
                combined.build(output=self.output)
        self.assertFalse(self.output.exists())

    def test_metadata_replace_failure_restores_previous_pair(self):
        self.output.mkdir()
        pair = {name: (FOLDER / name).read_bytes() for name in [combined.CSV, combined.META]}
        for name, raw in pair.items():
            (self.output / name).write_bytes(raw)
        candidate = pair[combined.CSV].replace(b"albon", b"example", 1)
        meta = json.loads(pair[combined.META])
        meta["csv_sha256"] = common.digest(candidate)
        replace = os.replace

        def fail_manifest(src, dst):
            if dst.name == combined.META:
                raise OSError("manifest failure")
            replace(src, dst)

        with patch("os.replace", side_effect=fail_manifest):
            with self.assertRaisesRegex(OSError, "manifest failure"):
                common.publish(self.output, combined, candidate, meta)
        self.assertEqual({p.name: p.read_bytes() for p in self.output.iterdir()}, pair)


class SavedDatasetTests(unittest.TestCase):
    def test_complete_independent_audit(self):
        with patch.object(combined, "combine", side_effect=AssertionError):
            report = verify()
        self.assertEqual((report["total_records"], report["total_columns"]), (2344, 76))
        self.assertEqual(report["cells_checked"], 2344 * 68)
        self.assertEqual(report["mismatches"], 0)
        self.assertEqual(report["missing_cells"], 9332)
        rows, meta = common.read_pair(FOLDER, combined)
        self.assertEqual(list(rows), common.CONTEXT + meta["feature_names"])
        self.assertFalse(set(rows) & {"finish_position", "points", "status", "laps", "finish_time", "grid"})
        for field, value in report.items():
            self.assertEqual(meta["validation"].get(field, meta.get(field)), value, field)

    def test_verifier_detects_changed_blank_and_decimal(self):
        rows = list(csv.reader(io.StringIO((FOLDER / combined.CSV).read_text(encoding="utf-8"))))
        column = rows[0].index("avg_points_last_5")
        self.assertEqual(rows[1][column], "")
        rows[1][column] = "0"
        record = next(row for row in rows[2:] if "." in row[column])
        record[column] += "0000000000000000001"
        out = io.StringIO()
        csv.writer(out).writerows(rows)
        with self.assertRaisesRegex(ValueError, "2 mismatches in 159,392 cells"):
            verify(payload=out.getvalue().encode())

    def test_verifier_rejects_duplicate_identity_and_bad_order(self):
        raw = (FOLDER / combined.CSV).read_bytes()
        header, first, second, rest = raw.split(b"\n", 3)
        with self.assertRaisesRegex(ValueError, "duplicate identity"):
            verify(payload=raw + first + b"\n")
        with self.assertRaisesRegex(ValueError, "sorted"):
            verify(payload=b"\n".join([header, second, first, rest]))
        with self.assertRaisesRegex(ValueError, "feature order"):
            verify(payload=raw.replace(b"wins_last_5,podiums_last_5", b"podiums_last_5,wins_last_5", 1))

    def test_previews_read_only(self):
        paths = [FOLDER / name for name in (combined.CSV, combined.META)]
        before = [p.stat().st_mtime_ns for p in paths]

        def preview(command):
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(combined.main(command.split()), 0)
            return output.getvalue()

        with patch.object(combined, "build", side_effect=AssertionError):
            self.assertIn("68 features", preview("--summary"))
            self.assertIn("First 20", preview("--preview"))
            self.assertIn("norris", preview("--driver norris --season 2025"))
            self.assertIn("max_verstappen", preview("--driver max_verstappen --circuit suzuka"))
            self.assertIn("piastri", preview("--team mclaren --season 2025"))
            group = preview("--group reliability --all")
            self.assertNotIn("[grid]", group)
            self.assertEqual(len(group.strip().splitlines()), 2344 + 2)
            record = preview("--driver norris --season 2025 --round 6")
            self.assertIn("Miami Grand Prix", record)
            for name in combined.DEFINITIONS:
                self.assertIn(name, record)
        self.assertEqual([p.stat().st_mtime_ns for p in paths], before)


if __name__ == "__main__":
    unittest.main()
