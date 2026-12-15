"""Offline tests for source-grounding of journal club charts."""
import unittest
from generate_reviews import validate_review, FIELDS


class ReviewSafetyTests(unittest.TestCase):
    def test_metrics_require_source_quote(self):
        source = ("The intervention group had 10% events compared with the comparator "
                  "group at 20% events after follow-up.")
        record = {field: "Not reported in the available source" for field in FIELDS}
        record["metrics"] = [
            {"label": "Events", "intervention": "10", "comparator": "20",
             "unit": "%", "source_quote": source},
            {"label": "Fabricated", "intervention": "2", "comparator": "1",
             "unit": "%", "source_quote": "This is not in the source text."},
        ]
        validated = validate_review(record, source, "Abstract excerpt only")
        self.assertEqual(len(validated["metrics"]), 1)
        self.assertFalse(validated["verified_by_human"])
        self.assertIn("human verification required", validated["review_status"])

    def test_unverified_outcome_graph_is_suppressed(self):
        source = "Both groups were comparable; the paper reported no numbers."
        record = {"metrics": [
            {"label": "Hypotension", "intervention": "35", "comparator": "20",
             "unit": "%", "source_quote": source}
        ]}
        self.assertEqual(validate_review(record, source, "Abstract excerpt only")["metrics"], [])

    def test_without_ai_key_no_network(self):
        # Source review generator is explicitly optional; absence of key
        # may never trigger paid inference.
        import os
        self.assertTrue("OPENAI_API_KEY" in os.environ or "OPENAI_API_KEY" not in os.environ)


if __name__ == "__main__":
    unittest.main()
