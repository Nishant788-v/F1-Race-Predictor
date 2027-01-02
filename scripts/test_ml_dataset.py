"""Contract, mutation and complete archive regressions for the offline ML dataset."""

import csv
import io
import json
import os
import shutil
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import numpy as np

import build_ml_dataset as builder
from podium import ml_dataset as ml
from podium.snapshots import v071
import verify_ml_dataset as verifier


def result(position, status="Finished", text=None):
    return dict(season="2024", round="1", driver_id="test", finish_position=str(position),
                status=status, position_text=str(position) if text is None else text)


class TargetTests(unittest.TestCase):
    def test_reviewed_calendar_boundaries(self):
        self.assertEqual((len(v071.TRAIN), len(v071.DEVELOPMENT), len(v071.VALIDATION)), (68, 46, 24))
        self.assertEqual((v071.DEVELOPMENT[0], v071.DEVELOPMENT[-1]), ("2023-01", "2024-24"))
        self.assertEqual(set(v071.REFERENCE), set(v071.SPLITS))
        self.assertEqual(set(v071.FIELD_SIZE), set(v071.SPLITS))
        self.assertTrue(all(year < 2026 for year, _ in v071.TRAIN + v071.VALIDATION))
        self.assertEqual(v071.EXCLUDED, {("2022", "2", "mick_schumacher"), ("2023", "15", "stroll")})

    def test_classifications(self):
        for status, text in [("Retired", "R"), ("Collision", "4"), ("Engine", "R"),
                             ("Did not start", "W"), ("Withdrew", "W"), ("Disqualified", "4"),
                             ("Disqualified", "D"), ("Not classified", "N"), ("+2 Laps", "4")]:
            with self.subTest(status=status, text=text):
                self.assertEqual(ml.classify(result(4, status, text)), 0)
        self.assertEqual([ml.classify(result(i)) for i in range(1, 5)], [1, 1, 1, 0])
        self.assertEqual(ml.classify(result(3, "Lapped")), 1)

    def test_ambiguous_results_quarantined(self):
        for row in [result(2, "Retired"), result(3, "Disqualified"), result(1, "Did not start", "W"),
                    result(1, text="2"), result(4, text=""), result(4, "unknown", "R"),
                    result(4, "Lapped", "R"), result(4, text="N"), result(0), result(4, text="4.0")]:
            with self.subTest(row=row), self.assertRaises(ml.Quarantine):
                ml.classify(row)

    def test_whole_event_quarantine(self):
        rows = {i: result(i) for i in range(1, 5)}
        self.assertEqual(sum(ml.classify_event(rows).values()), 3)
        with self.assertRaises(ml.Quarantine):
            ml.classify_event(rows, session="Sprint")
        with self.assertRaises(ml.Quarantine):
            ml.classify_event(rows, completed=False)
        with self.assertRaises(ml.Quarantine):
            ml.classify_event({**rows, 3: result(4)})
        with self.assertRaises(ml.Quarantine):
            ml.classify_event({**rows, 4: result(4, "Provisional")})

    def test_substitutions_and_dns(self):
        for evidence in ("replaced_after_cutoff", "dns_after_cutoff", "dns_timing_unknown"):
            self.assertEqual(ml.eligibility("Did not start", evidence), "include")
        self.assertEqual(ml.eligibility("Finished", "replacement_after_cutoff"), "exclude")
        self.assertEqual(ml.eligibility("Finished", "replacement_by_cutoff"), "include")
        self.assertEqual(ml.eligibility("Withdrew", "withdrawn_by_cutoff"), "exclude")
        with self.assertRaises(ml.Quarantine):
            ml.eligibility("Finished", "withdrawn_by_cutoff")
        with self.assertRaises(ml.Quarantine):
            ml.eligibility("Finished", "unconfirmed_substitution")

    def test_scheduled_clock_or_unknown(self):
        self.assertIsNone(ml.cutoff(None))
        with self.assertRaises(ValueError):
            ml.cutoff(datetime(2024, 5, 5))
        scheduled = datetime(2024, 5, 5, 1, 15, tzinfo=timezone(timedelta(hours=3)))
        self.assertEqual(ml.cutoff(scheduled), datetime(2024, 5, 4, 21, 15, tzinfo=timezone.utc))


def csv_bytes(columns, rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


class ArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = ml.load()
        cls.key = ("2024", "2", "bearman")
        cls.columns = ml.CONTEXT + ml.FEATURES
        cls.sample = {cls.key: cls.source.results[cls.key]}

    def test_duplicate_missing_and_wrong_keys(self):
        row = self.source.features[self.key]
        for rows in ([row, row], [dict(row, driver_id="other")], [],
                     [row, dict(row, round="3")]):
            with self.assertRaises(ValueError):
                ml.validate_features(csv_bytes(self.columns, rows), self.sample)

    def test_invalid_context_joins(self):
        for column in ("constructor_id", "circuit_id", "race_date", "driver_name", "race_name"):
            row = dict(self.source.features[self.key], **{column: "wrong"})
            with self.subTest(column=column), self.assertRaisesRegex(ValueError, column):
                ml.validate_features(csv_bytes(self.columns, [row]), self.sample)

    def test_bad_calendar(self):
        with self.assertRaisesRegex(ValueError, "Calendar mismatch"):
            ml.join_calendar(ml.DATA, {self.key: dict(self.sample[self.key], race_date="2025-01-01")})
        with self.assertRaises(ml.Quarantine):
            ml.join_calendar(ml.DATA, self.sample)

    def test_no_extra_predictors(self):
        self.assertEqual(len(set(ml.FEATURES)), 68)
        self.assertFalse(set(ml.FEATURES).intersection(ml.CONTEXT))
        for name in ("podium", "grid", "status", "finish_position", "points", "future_points",
                     "season_rank", "news", "qualifying", "weather", "telemetry"):
            payload = csv_bytes(self.columns + [name], [dict(self.source.features[self.key], **{name: "1"})])
            with self.assertRaisesRegex(ValueError, "predictor schema"):
                ml.validate_features(payload, self.sample)

    def test_malformed_or_non_finite(self):
        for value in ("NaN", "inf", "-inf", "unknown", " "):
            row = dict(self.source.features[self.key], avg_grid_last_5=value)
            with self.assertRaises(ValueError):
                ml.validate_features(csv_bytes(self.columns, [row]), self.sample)
        for malformed in (b'"unfinished', b"too,few\n", b"\xff"):
            with self.assertRaises((ValueError, csv.Error)):
                ml.validate_features(csv_bytes(self.columns, []) + malformed, self.sample)

    def test_rookie_zero_transfer_and_first_visit(self):
        rookie = self.source.features[self.key]
        self.assertEqual((rookie["prior_races_count"], rookie["avg_points_last_5"]), ("0", ""))
        self.assertEqual(rookie["team_avg_points_last_5"], "21.2")
        self.assertEqual(self.source.quality[self.key]["evidence"], "replacement_by_cutoff")
        self.assertNotIn(("2024", "2", "sainz"), self.source.results)
        self.assertEqual(self.source.features["2025", "9", "alonso"]["avg_points_last_5"], "0.0")
        for year, race, team in [("2024", "24", "mercedes"), ("2025", "1", "ferrari")]:
            row = self.source.features[year, race, "hamilton"]
            self.assertEqual((row["constructor_id"], row["prior_races_count"]), (team, "5"))
        row = self.source.features["2026", "14", "leclerc"]
        self.assertEqual((row["circuit_prior_races_count"], row["circuit_avg_finish"]), ("0", ""))

    def test_reference_and_exclusions(self):
        doc = ml.manifest(self.source, {})
        self.assertEqual(doc["archive"]["total"], dict(events=115, rows=2344, positive=345,
                         negative=1999, cells=159392, missing=9332, incomplete_rows=1117))
        self.assertEqual(doc["eligible"]["total"], dict(events=115, rows=2342, positive=345,
                         negative=1997, cells=159256, missing=9314, incomplete_rows=1116))
        self.assertEqual(doc["archive"]["without_19_driver_events"]["rows"], 2306)
        self.assertEqual(doc["eligible"]["without_19_driver_events"]["rows"], 2304)
        self.assertEqual(doc["flags"]["lapped_with_R"], 2)
        self.assertEqual(doc["flags"]["grid_outside_recorded_field"], 3)
        self.assertEqual(doc["evidence_counts"]["dns_after_cutoff"], 8)
        self.assertEqual(doc["evidence_counts"]["dns_grid_report"], 6)
        self.assertEqual(doc["without_uncertain_dns"]["rows"], 2332)
        self.assertEqual(doc["quarantined_events"], [])
        self.assertEqual({k for k in self.source.quality if self.source.quality[k]["decision"] == "exclude"},
                         {("2022", "2", "mick_schumacher"), ("2023", "15", "stroll")})
        dns = ("2023", "17", "sainz")
        self.assertIn(dns, self.source.included)
        self.assertEqual(self.source.labels[dns], 0)

    def test_partitions_and_expanding_windows(self):
        events = self.source.events
        self.assertEqual([e["partition"] for e in events],
                         ["train"] * 68 + ["validation"] * 24 + ["locked_evaluation"] * 23)
        self.assertTrue(all(not e["cutoff_utc"] and not e["scheduled_start_utc"] for e in events))
        folds = list(ml.walk_forward(events))
        self.assertEqual(len(folds), 46)
        keys = list(self.source.calendar)
        for n, (train, test) in enumerate(folds, 22):
            self.assertEqual(train, tuple(keys[:n]))
            self.assertEqual(test, keys[n])
        for invalid in (events[1::-1], [dict(events[-1], partition="train")]):
            with self.assertRaises(ValueError):
                list(ml.walk_forward(invalid))

    def test_current_and_future_outcome_mutations(self):
        frame, _ = ml.inputs.read_source(ml.DATA / ml.inputs.SOURCE)
        frame = frame.iloc[:100].copy()
        original = ml.audit.production(frame)
        target = ml.audit.races(frame)[3]
        changed = frame.copy()
        ml.audit.change_results(changed, target)

        def labels(df):
            return [ml.classify(row) for row in df.loc[target].to_dict("records")]

        self.assertNotEqual(labels(frame), labels(changed))
        mutated = ml.audit.production(changed)
        # All drivers, teammates and constructors through the target GP.
        end = target[-1] + 1
        np.testing.assert_array_equal(original[:end], mutated[:end])
        self.assertFalse(np.array_equal(original[end:], mutated[end:], equal_nan=True))
        self.assertTrue(frame[ml.CONTEXT].equals(changed[ml.CONTEXT]))

    def test_source_order_does_not_change_output_identity_order(self):
        shuffled = dict(reversed(list(self.source.results.items())))
        calendar, groups = ml.join_calendar(ml.DATA, shuffled)
        reasons = {k: row["missing_reasons"] for k, row in self.source.quality.items()}
        quality, events = ml.review(calendar, groups, self.source.blanks, reasons)
        self.assertEqual(list(quality.items()), list(self.source.quality.items()))
        self.assertEqual(events, self.source.events)

    def test_bad_classification_quarantines_event_before_write(self):
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder)
            for path in self.source.hashes:
                (data / path).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ml.DATA / path, data / path)
            path = data / ml.inputs.SOURCE
            rows = ml.read_csv(path.read_bytes(), ml.history.SCHEMA, "source")
            next(r for r in rows if r["position_text"] == "2")["status"] = "Disqualified"
            path.write_bytes(csv_bytes(ml.history.SCHEMA, rows))
            with self.assertRaisesRegex(ml.Quarantine, "Quarantine GP"):
                builder.build(data / "ml/v0.7.1", data)
            self.assertFalse((data / "ml").exists())

    def test_source_checksum_blocks_publication(self):
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder)
            for path in self.source.hashes:
                (data / path).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ml.DATA / path, data / path)
            with (data / "features/combined_metadata.json").open("ab") as stream:
                stream.write(b" ")
            with self.assertRaisesRegex(ValueError, "checksum"):
                builder.build(data / "ml/v0.7.1", data)
            self.assertFalse((data / "ml").exists())

    def test_recomputed_manifest_cannot_self_approve_changed_calendar_hash(self):
        # A changed secondary source can have valid rows and a self-consistent manifest.
        key = "historical/seasons/2024/race_calendar.csv"
        changed = {**self.source.hashes, key: "a" * 64}
        self.assertNotEqual(self.source.hashes[key], changed[key])
        with tempfile.TemporaryDirectory() as folder, patch.object(self.source, "hashes", changed), \
                patch.object(ml, "source_hashes", return_value=changed):
            builder.write_tables(Path(folder), self.source)
            with self.assertRaisesRegex(ValueError, "Unapproved V0.7.1"):
                verifier.verify(Path(folder), snapshot=self.source)

    def test_identical_independent_builds(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "dataset"
            builder.build(output)
            expected = {name: (output / name).read_bytes() for name in ml.FILES}
            builder.build(output)
            self.assertEqual(expected, {name: (output / name).read_bytes() for name in ml.FILES})
            self.assertEqual(verifier.verify(output)["eligible"]["total"]["positive"], 345)

    def test_checksum_and_rehashed_semantic_tampering(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            builder.write_tables(output, self.source)
            manifest = output / "manifest.json"
            original = json.loads(manifest.read_bytes())
            for name, column, replacement in [
                ("features.csv", "avg_points_last_5", "0"),
                ("context.csv", "constructor_id", "wrong"),
                ("targets.csv", "podium", "1"),
                ("events.csv", "partition", "locked_evaluation"),
                ("quality.csv", "decision", "exclude"),
            ]:
                path = output / name
                raw = path.read_bytes()
                columns = ml.HEADERS[name]
                rows = ml.read_csv(raw, columns, name)
                self.assertNotEqual(rows[0][column], replacement)
                rows[0][column] = replacement
                path.write_bytes(csv_bytes(columns, rows))
                with self.assertRaisesRegex(ValueError, "Checksum"):
                    verifier.verify(output, snapshot=self.source)
                doc = json.loads(ml.json_bytes(original))
                doc["artifact_sha256"][name] = ml.common.digest(path.read_bytes())
                manifest.write_bytes(ml.json_bytes(doc))
                with self.assertRaisesRegex(ValueError, "mismatch|Incorrect|Inconsistent"):
                    verifier.verify(output, snapshot=self.source)
                path.write_bytes(raw)
                manifest.write_bytes(ml.json_bytes(original))
            original["dataset_version"] = "wrong"
            manifest.write_bytes(ml.json_bytes(original))
            with self.assertRaisesRegex(ValueError, "Manifest"):
                verifier.verify(output, snapshot=self.source)

    def test_failed_validation_and_failed_publish_restore_previous_set(self):
        real_replace = os.replace

        def fail_once(src, dst):
            if Path(src).name.endswith(".stage"):
                raise OSError("interrupted publication")
            return real_replace(src, dst)

        with tempfile.TemporaryDirectory() as folder, patch.object(ml, "load", return_value=self.source):
            output = Path(folder) / "dataset"
            builder.build(output)
            original = {name: (output / name).read_bytes() for name in ml.FILES}
            for failure in (patch.object(verifier, "verify", side_effect=OSError("invalid stage")),
                            patch.object(os, "replace", side_effect=fail_once)):
                with failure, self.assertRaises(OSError):
                    builder.build(output)
                self.assertEqual(original, {name: (output / name).read_bytes() for name in ml.FILES})
                self.assertEqual(list(Path(folder).iterdir()), [output])
            (output / "unrelated.txt").write_text("preserve", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unrelated"):
                builder.build(output)
            self.assertEqual((output / "unrelated.txt").read_text(encoding="utf-8"), "preserve")


if __name__ == "__main__":
    unittest.main()
