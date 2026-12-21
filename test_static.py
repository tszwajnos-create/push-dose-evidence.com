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
        latest = max(data["reports"], key=lambda r: r["date"])
        preview = updated.split(START, 1)[1].split(END, 1)[0]
        if latest.get("articles"):
            self.assertEqual(preview.count("lead-study first-story"), 1)
            self.assertNotIn("Illustrative image (AI-generated)", preview)
            for article in latest["articles"][:8]:
                if str(article.get("pmid", "")).isdigit():
                    self.assertIn("https://pubmed.ncbi.nlm.nih.gov/" + str(article["pmid"]) + "/", preview)
        else:
            self.assertIn("0 selected", preview)
            self.assertNotIn('class="static-study"', preview)
            self.assertIn("No treatment-focused studies", preview)
        self.assertIn(latest.get("search_status") or ("Search incomplete" if latest.get("failed_topics") else "Latest issue ready"), updated)

    def test_empty_issue_is_valid(self):
        template = (ROOT / "index.html").read_text(encoding="utf-8")
        updated = build(template, {"reports": [{"date": "2026-12-18", "articles": []}]})
        self.assertIn("0 selected", updated)
        self.assertIn('id="stat-selected">0</strong>', updated)
        self.assertNotIn('class="static-study"', updated.split(START)[1].split(END)[0])

    def test_nonempty_issue_links_to_selected_study(self):
        template = (ROOT / "index.html").read_text(encoding="utf-8")
        updated = build(template, {"reports": [{"date": "2026-12-18", "articles": [
            {"title": "Example clinical study", "pmid": "12345", "topic": "Endocrine"}
        ]}]})
        self.assertIn("https://pubmed.ncbi.nlm.nih.gov/12345/", updated)
        self.assertIn("Example clinical study", updated)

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
