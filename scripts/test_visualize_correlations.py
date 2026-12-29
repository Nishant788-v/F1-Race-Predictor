"""Check report integrity, chart inputs and published figures without a CI plotting dependency."""

import hashlib
import importlib.util
import json
import shutil
import struct
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

import visualize_correlations as viz


class ChartTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = viz.load_reports()
        cls.meta = json.loads((viz.OUTPUT / viz.META).read_bytes())

    def test_matrix_shapes_symmetry_and_limits(self):
        self.assertEqual(viz.LIMITS, (-1, 1))
        for name, matrix in self.data.matrices.items():
            self.assertEqual(matrix.shape, (68, 68))
            np.testing.assert_equal(matrix, matrix.T)
            if name != "counts":
                self.assertLessEqual(np.nanmax(abs(matrix)), 1)
                self.assertEqual(np.isnan(matrix).sum(), 8)
                np.testing.assert_equal(matrix.diagonal(), np.ones(68))

    def test_all_pair_values_and_observations(self):
        self.assertEqual(len(self.data.pairs), 2278)
        for row in self.data.pairs:
            i, j = (viz.NAMES.index(row[key]) for key in ("feature_a", "feature_b"))
            self.assertLess(i, j)
            n = self.data.matrices["counts"][i, j]
            self.assertEqual(n, int(row["valid_count"]))
            self.assertEqual(n + int(row["missing_count"]), 2344)
            for m in viz.METHODS:
                value = self.data.matrices[m][i, j]
                if row[m]:
                    self.assertEqual(value, float(row[m]))
                else:
                    self.assertTrue(np.isnan(value))

    def test_group_order_boundaries_and_labels(self):
        self.assertEqual(viz.EDGES, [0, 5, 11, 22, 31, 40, 50, 58, 68])
        rows = viz.records(viz.label_key())
        self.assertEqual([r["feature"] for r in rows], viz.NAMES)
        self.assertEqual(len({r["label"] for r in rows}), 68)
        self.assertEqual([r["group"] for r in rows], [viz.GROUP_LABELS[i] for i in viz.OWNER])
        self.assertEqual(viz.label_key(), (viz.OUTPUT / "feature_labels.csv").read_bytes())

    def test_group_annotations_exclude_self_and_undefined(self):
        for m in viz.METHODS:
            values = self.data.groups[m]
            self.assertEqual(values.shape, (8, 8))
            for i, (a, b) in enumerate(zip(viz.EDGES, viz.EDGES[1:])):
                for j, (c, d) in enumerate(zip(viz.EDGES, viz.EDGES[1:])):
                    block = self.data.matrices[m][a:b, c:d]
                    if i == j:
                        block = block[np.triu_indices(b - a, 1)]
                    self.assertAlmostEqual(values[i, j], np.nanmean(abs(block)))
                    self.assertEqual(f"{values[i, j]:.3f}", f"{np.nanmean(abs(block)):.3f}")

    def test_rankings_preserve_sign_and_unique_pairs(self):
        for key, count in [("negative", 15), ("positive", 15), ("absolute", 20)]:
            selected = viz.rank_pairs(self.data.pairs, key)
            self.assertEqual(len({frozenset([r["feature_a"], r["feature_b"]]) for r in selected}), count)
            p = [float(r["pearson"]) for r in selected]
            self.assertEqual(p, sorted(p, key=abs, reverse=True))
            if key == "negative":
                self.assertTrue(all(x < 0 for x in p))
            elif key == "positive":
                self.assertTrue(all(x > 0 for x in p))
            else:
                self.assertLess(min(p), 0)
                self.assertGreater(max(p), 0)
            self.assertEqual(selected, viz.rank_pairs(self.data.pairs, key))

    def test_redundancy_and_undefined(self):
        self.assertEqual(len(self.data.high), 24)
        self.assertEqual(len(self.data.undefined), 4)
        self.assertTrue(all(max(abs(float(r[m])) for m in viz.METHODS) >= .90 for r in self.data.high))
        self.assertTrue(all(r["status"] == "constant" for r in self.data.undefined))

    def test_missing_file_and_bad_checksum(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "analysis"
            folder.mkdir()
            shutil.copyfile(viz.DATA / "analysis/correlation_metadata.json", folder / "correlation_metadata.json")
            with self.assertRaises(FileNotFoundError):
                viz.load_reports(folder.parent)
            for name in self.data.hashes:
                if name.endswith(".csv"):
                    (folder / name).write_bytes(b"corrupted")
            with self.assertRaisesRegex(ValueError, "Checksum mismatch"):
                viz.load_reports(folder.parent)

    def test_reordered_and_corrupted_matrix(self):
        raw = (viz.DATA / "analysis/pearson_correlation_matrix.csv").read_bytes()
        with self.assertRaisesRegex(ValueError, "order"):
            viz.read_matrix(raw.replace(b"avg_points_last_5", b"wrong", 1))
        with self.assertRaisesRegex(ValueError, "symmetry"):
            viz.read_matrix(raw.replace(b"-0.91049", b"-0.82049", 1))

    def test_publication_and_source_preservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "output"
            for _ in range(2):
                viz.publish(self.data, {"feature_labels.csv": viz.label_key()}, output)
                self.assertEqual(viz.label_key(), (output / "feature_labels.csv").read_bytes())
            self.assertEqual(self.data.hashes, self.meta["source_sha256"])
            for name, checksum in self.data.hashes.items():
                self.assertEqual(hashlib.sha256((viz.DATA / "analysis" / name).read_bytes()).hexdigest(),
                                 checksum)

    def test_published_png_dimensions_and_hashes(self):
        png = 0
        for name, checksum in self.meta["output_sha256"].items():
            raw = (viz.OUTPUT / name).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), checksum, name)
            if name.endswith(".png"):
                png += 1
                self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n")
                self.assertGreaterEqual(min(struct.unpack(">II", raw[16:24])), 1800)
        self.assertEqual(png, 9)

    def test_svg_cells_and_undefined_colour(self):
        for m in viz.METHODS:
            svg = ET.parse(viz.OUTPUT / f"{m}_heatmap.svg")
            mesh = svg.find(".//*[@id='QuadMesh_1']")
            self.assertEqual(len(mesh), 68 * 68)
            for cell, value in zip(mesh, self.data.matrices[m].flat):
                style = cell.attrib["style"]
                self.assertEqual(viz.MISSING in style, np.isnan(value))
                if value == 1:
                    self.assertIn(viz.SIGNED[-1], style)


# Local artist checks complement the portable artifact tests run on CI.
if importlib.util.find_spec("matplotlib"):
    import correlation_charts as charts

    class RendererTests(unittest.TestCase):
        @classmethod
        def setUpClass(cls):
            cls.data = viz.load_reports()

        def check_layout(self, sheet):
            sheet.fig.canvas.draw()
            boxes = [t.get_window_extent() for t in sheet.ax.texts]
            for i, box in enumerate(boxes):
                self.assertTrue(0 <= box.x0 < box.x1 <= sheet.w and 0 <= box.y0 < box.y1 <= sheet.h,
                                sheet.ax.texts[i].get_text())
                for j, other in enumerate(boxes[:i]):
                    if box.overlaps(other):
                        self.fail(f"Overlapping labels {sheet.ax.texts[i]} and {sheet.ax.texts[j]}")

        def test_heatmap_mesh_and_layout(self):
            for m, values in self.data.matrices.items():
                sheet = charts.full_matrix(self.data, m)
                mesh = sheet.ax.collections[0]
                np.testing.assert_equal(mesh.get_array().astype(float).filled(np.nan), values)
                self.assertTrue(sheet.ax.yaxis_inverted())
                if m != "counts":
                    self.assertEqual(mesh.get_clim(), (-1, 1))
                self.check_layout(sheet)

        def test_rendered_annotations(self):
            for m in viz.METHODS:
                sheet = charts.group_heatmap(self.data, m)
                labels = [t.get_text() for t in sheet.ax.texts if t.get_text().startswith("0.")]
                self.assertEqual([s for s in labels if len(s) == 5],
                                 [f"{x:.3f}" for x in self.data.groups[m].flat])
                self.check_layout(sheet)

        def test_bar_and_comparison_labels(self):
            for direction in ("positive", "negative", "absolute", "review"):
                if direction == "review":
                    sheet = charts.redundancy(self.data)
                    rows = self.data.high
                else:
                    sheet = charts.rankings(self.data, direction)
                    rows = viz.rank_pairs(self.data.pairs, direction)
                labels = [t.get_text() for t in sheet.ax.texts]
                for row in rows:
                    for m in viz.METHODS:
                        labels.remove(f"{float(row[m]):+.4f}")
                self.check_layout(sheet)


if __name__ == "__main__":
    unittest.main()
