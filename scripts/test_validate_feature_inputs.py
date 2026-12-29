"""Offline input validation tests. Corrupt only private copies in temporary directories."""

import csv
import hashlib
import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import validate_feature_inputs as validator
from validate_feature_inputs import common, constructor, form


class ValidationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.source = self.data / validator.SOURCE
        self.source.parent.mkdir()
        shutil.copyfile(common.SOURCE, self.source)
        self.folder = self.data / "features"
        self.folder.mkdir()
        for builder in (form, constructor):
            for name in (builder.CSV, builder.META):
                shutil.copyfile(common.OUTPUT / name, self.folder / name)
        self.csv = self.folder / form.CSV
        self.manifest = self.folder / form.META
        with self.csv.open(encoding="utf-8", newline="") as file:
            self.rows = list(csv.reader(file))

    def update_meta(self, **fields):
        meta = json.loads(self.manifest.read_text(encoding="utf-8"))
        meta.update(fields)
        self.manifest.write_text(json.dumps(meta), encoding="utf-8")

    def save_rows(self):
        # Simulate an internally checksummed export containing a semantic error.
        with self.csv.open("w", encoding="utf-8", newline="") as file:
            csv.writer(file, lineterminator="\n").writerows(self.rows)
        self.update_meta(csv_sha256=hashlib.sha256(self.csv.read_bytes()).hexdigest())

    def errors(self):
        result, = validator.validate_inputs(self.data, (form,))
        return "\n".join(result.errors)

    def test_all_real_inputs_and_read_only_report(self):
        files = [common.SOURCE] + [common.OUTPUT / name for b in validator.BUILDERS
                                   for name in (b.CSV, b.META)]
        before = {p: p.stat().st_mtime_ns for p in files}
        output = io.StringIO()
        with patch.object(common, "publish", side_effect=AssertionError), \
                patch.object(form, "publish", side_effect=AssertionError), redirect_stdout(output):
            self.assertEqual(validator.main([]), 0, output.getvalue())
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in files})
        report = output.getvalue()
        self.assertIn("8 datasets, 68 distinct features", report)
        for builder in validator.BUILDERS:
            line = next(s for s in report.splitlines() if s.startswith(builder.CSV))
            self.assertEqual(line.split()[2], "2,344")
            self.assertTrue(line.endswith("PASS"))

    def test_missing_inputs_reported_without_stopping_other_checks(self):
        self.csv.unlink()
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(validator.main(["--data-dir", str(self.data)]), 1)
        self.assertIn("7 of 8 datasets failed", output.getvalue())
        self.assertRegex(output.getvalue(), r"constructor_features.csv.*PASS")

    def test_unreadable_or_missing_metadata(self):
        self.manifest.write_text("{", encoding="utf-8")
        self.assertIn(form.META, self.errors())
        self.manifest.unlink()
        self.assertIn(form.META, self.errors())

    def test_missing_history_stops_cli(self):
        self.source.unlink()
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(validator.main(["--data-dir", str(self.data)]), 1)
        self.assertIn("FAIL: historical/driver_race_results.csv", output.getvalue())

    def test_duplicate_historical_identity(self):
        lines = self.source.read_bytes().splitlines(keepends=True)
        # Retain unique finish positions while giving two drivers the same ID.
        fields = lines[2].split(b",")
        fields[5] = lines[1].split(b",")[5]
        lines[2] = b",".join(fields)
        self.source.write_bytes(b"".join(lines))
        with self.assertRaisesRegex(ValueError, "Duplicate season"):
            validator.read_source(self.source)

    def test_csv_checksum_independent_of_content(self):
        self.csv.write_bytes(self.csv.read_bytes().replace(b"\n", b"\r\n"))
        self.assertIn("csv_sha256", self.errors())

    def test_source_checksum_recomputed(self):
        self.source.write_bytes(self.source.read_bytes().replace(b"\n", b"\r\n"))
        self.assertIn("source_sha256", self.errors())

    def test_legacy_metadata_contract(self):
        self.update_meta(feature_schema_version="0.6.9", source="other.csv",
                         total_records=0, window_size=10, history={}, validation={})
        errors = self.errors()
        for name in ("feature_schema_version", "source", "total_records", "window_size",
                     "history", "validation"):
            self.assertIn(name, errors)

    def test_shared_metadata_contract(self):
        self.manifest = self.folder / constructor.META
        self.update_meta(feature_definitions={}, unique_circuits=-1, constructor_races=1)
        result, = validator.validate_inputs(self.data, (constructor,))
        for name in ("feature_definitions", "unique_circuits", "constructor_races"):
            self.assertIn(name, str(result.errors))

    def test_bad_timestamp(self):
        self.update_meta(generated_at_utc="2026-02-30")
        self.assertIn("generated_at_utc", self.errors())

    def test_missing_extra_and_duplicate_columns(self):
        self.rows[0][-1] = "points"
        self.save_rows()
        self.assertIn("missing ['prior_races_count'], unexpected ['points']", self.errors())
        self.rows[0][-1] = self.rows[0][-2]
        self.save_rows()
        self.assertIn("Duplicate columns", self.errors())

    def test_feature_collision_across_datasets(self):
        self.rows[0][-1] = "team_prior_races_count"
        self.save_rows()
        first, second = validator.validate_inputs(self.data, (form, constructor))
        self.assertIn("Feature collision", str(first.errors))
        self.assertFalse(second.errors)

    def test_truncated_record(self):
        self.rows[-1].pop()
        self.save_rows()
        self.assertIn("Wrong field count", self.errors())

    def test_duplicate_driver_race(self):
        self.rows[2] = self.rows[1].copy()
        self.save_rows()
        self.assertIn("Duplicate driver-race", self.errors())

    def test_replacement_key_same_row_count(self):
        self.rows[1][5] = "unknown_driver"
        self.save_rows()
        errors = self.errors()
        self.assertIn("Missing records: 1", errors)
        self.assertIn("unexpected records: 1", errors)

    def test_identity_alignment_within_race(self):
        self.rows[-1], self.rows[-2] = self.rows[-2], self.rows[-1]
        self.save_rows()
        self.assertEqual(self.errors(), "")

    def test_chronological_metadata_requires_ordered_races(self):
        self.rows[1], self.rows[-1] = self.rows[-1], self.rows[1]
        self.save_rows()
        self.assertIn("not chronological", self.errors())

    def test_blank_moved_without_changing_count(self):
        self.rows[1][8], self.rows[-1][8] = self.rows[-1][8], self.rows[1][8]
        self.save_rows()
        self.assertIn("Expected blank", self.errors())

    def test_context_mismatch(self):
        for name in ("race_date", "race_name", "circuit_id", "driver_name", "constructor_id"):
            col = self.rows[0].index(name)
            old = self.rows[1][col]
            self.rows[1][col] = "wrong"
            self.save_rows()
            with self.subTest(name=name):
                self.assertIn(f"Context mismatch in {name}", self.errors())
            self.rows[1][col] = old

    def test_missing_and_unexpectedly_filled_values(self):
        self.rows[1][8] = "0"
        self.save_rows()
        self.assertIn("Expected blank", self.errors())
        self.rows[1][8] = ""
        self.rows[-1][8] = ""
        self.save_rows()
        self.assertIn("Unexpected blank", self.errors())

    def test_numeric_corruption_with_valid_checksum(self):
        for value, message in [("bad", "Invalid number"), ("NaN", "Non-finite"),
                               ("inf", "Non-finite"), ("4.5", "Value mismatch"),
                               ("-1", "Value mismatch")]:
            self.rows[1][-1] = value
            self.save_rows()
            with self.subTest(value=value):
                self.assertIn(message, self.errors())


if __name__ == "__main__":
    unittest.main()
