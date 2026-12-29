"""Verify the offline explorer embeds the same cells and labels as the static figures."""

import json
import unittest
from html.parser import HTMLParser

import numpy as np

import visualize_correlations as viz


class Resources(HTMLParser):
    def __init__(self):
        super().__init__()
        self.resources = []
        self.ids = []
        self.policy = ""

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        for key in ("src", "href", "srcset"):
            if key in attrs:
                self.resources.append(attrs[key])
        if attrs.get("http-equiv") == "Content-Security-Policy":
            self.policy = attrs["content"]


class ExplorerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (viz.OUTPUT / "correlation_explorer.html").read_bytes()
        cls.html = cls.raw.decode("utf-8")
        cls.data = json.loads(cls.html.split('<script id="data" type="application/json">')[1]
                              .split("</script>")[0])

    def test_offline_and_controls(self):
        page = Resources()
        page.feed(self.html)
        self.assertEqual(len(set(page.ids)), len(page.ids))
        self.assertEqual(page.resources, [])
        self.assertIn("default-src 'none'", page.policy)
        for key in ("pearson", "spearman", "search", "rows", "cols", "threshold",
                    "zoom", "reset", "tip", "coefficient", "classification", "valid", "missing"):
            self.assertIn(key, page.ids)

    def test_all_cells_exact_including_undefined(self):
        for name, source in [("counts", "correlation_observation_counts"),
                             ("pearson", "pearson_correlation_matrix"),
                             ("spearman", "spearman_correlation_matrix")]:
            raw = (viz.DATA / "analysis" / (source + ".csv")).read_bytes()
            expected = viz.read_matrix(raw, name == "counts")
            actual = np.array(self.data[name], dtype=float)
            np.testing.assert_equal(expected, actual)
            if name != "counts":
                self.assertEqual(sum(row.count(None) for row in self.data[name]), 8)

    def test_labels_classification_and_scale(self):
        self.assertEqual(self.data["names"], viz.NAMES)
        self.assertEqual(self.data["labels"], viz.LABELS)
        self.assertEqual(self.data["owner"], viz.OWNER)
        self.assertEqual(self.data["palette"], viz.SIGNED)
        self.assertEqual(self.data["missing"], viz.MISSING)
        self.assertEqual(self.data["records"], 2344)
        self.assertEqual([cut for _, cut in self.data["bands"]], [.95, .9, .7, .5, .3, 0])

    def test_deterministic_standalone_generation(self):
        reports = viz.load_reports()
        self.assertEqual(viz.explorer(reports), self.raw)
        self.assertNotIn("<!--DATA-->", self.html)


if __name__ == "__main__":
    unittest.main()
