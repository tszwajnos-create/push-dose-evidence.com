"""Regression tests for the latest issue's static, no-JS fallback."""
import json
import pathlib
import unittest
from render_static import START, END, build

ROOT = pathlib.Path(__file__).resolve().parent


class StaticIssueTests(unittest.TestCase):
    def test_static_index_matches_latest_report(self):
        markup = (ROOT / "index.html").read_text(encoding="utf-8")
        data = json.loads((ROOT / "reports.json").read_text(encoding="utf-8"))
        updated = build(markup, data)
        date = max(r["date"] for r in data["reports"])
        self.assertIn(date, updated)
        self.assertIn('id="static-preview"', updated)
        self.assertIn('id="stat-selected"', updated)
        self.assertIn("pubmed.ncbi.nlm.nih.gov", updated)
        self.assertIn("Latest issue ready", updated)

    def test_cannot_generate_from_empty_database(self):
        template = (ROOT / "index.html").read_text(encoding="utf-8")
        with self.assertRaises(ValueError):
            build(template, {"reports": []})

    def test_malformed_html_markers_are_rejected(self):
        template = (ROOT / "index.html").read_text(encoding="utf-8")
        with self.assertRaises(ValueError):
            build(template.replace(START, ""), {"reports": [{"date": "2026-12-14", "articles": []}]})


if __name__ == "__main__":
    unittest.main()
