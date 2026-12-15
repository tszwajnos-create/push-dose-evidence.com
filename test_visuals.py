"""Provenance and shape checks for manually source-checked article infographics."""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent
DATA = json.loads((ROOT / "visuals.json").read_text(encoding="utf-8"))


class VisualAbstractTests(unittest.TestCase):
    def test_source_and_unique_identifiers(self):
        articles = DATA["articles"]
        self.assertGreaterEqual(len(articles), 2)
        for pmid, article in articles.items():
            self.assertRegex(pmid, r"^\d+$")
            self.assertTrue(article["source_url"].startswith("https://"))
            self.assertTrue(article.get("evidence_basis"))
            self.assertTrue(article["figures"])

    def test_each_endpoint_has_method_label_and_statistics(self):
        for article in DATA["articles"].values():
            for figure in article["figures"]:
                self.assertIs(type(figure.get("primary")), bool)
                self.assertIn(figure.get("type"), ("bars", "finding"))
                self.assertTrue(figure.get("title"))
                self.assertRegex(str(figure.get("p_value", "")), r"^\d+(?:\.\d+)?$")
                if figure["type"] == "bars":
                    self.assertTrue(figure["unit"])
                    self.assertGreaterEqual(len(figure["groups"]), 2)
                    for group in figure["groups"]:
                        self.assertGreaterEqual(float(group["value"]), 0)
                        self.assertTrue(group.get("label"))
                        self.assertTrue(group.get("display"))
                        self.assertTrue(group.get("detail"))
                else:
                    self.assertTrue(figure.get("finding"))

    def test_thiamine_primary_endpoint_is_not_los(self):
        result = DATA["articles"]["43167898"]
        primary = [figure for figure in result["figures"] if figure["primary"]]
        self.assertEqual(len(primary), 1)
        self.assertIn("Bicarbonate", primary[0]["label"])
        self.assertEqual(primary[0]["p_value"], "0.343")
        secondary = [figure for figure in result["figures"] if not figure["primary"]]
        self.assertEqual(secondary[0]["p_value"], "0.008")

    def test_fentanyl_outcome_matches_published_abstract(self):
        figure = DATA["articles"]["43170458"]["figures"][0]
        self.assertTrue(figure["primary"])
        self.assertEqual(figure["p_value"], "0.080")
        self.assertEqual([g["value"] for g in figure["groups"]], [3.11, 3.26, 4.15])


if __name__ == "__main__":
    unittest.main()
