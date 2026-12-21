"""Offline checks for six-month archive accuracy and date navigation."""
import datetime as dt
import unittest
import archive_pipeline as pipeline
import build_archive as pages


def paper(title, pmid, kinds, date="2026-08-10", abstract=""):
    return {
        "title": title,
        "pmid": pmid,
        "doi": "10.1000/" + pmid,
        "journalTitle": "Journal of Emergency Pharmacy",
        "firstPublicationDate": date,
        "abstractText": abstract,
        "pubTypeList": {"pubType": kinds},
    }


class HistoricalArchiveTests(unittest.TestCase):
    def test_exact_six_calendar_months(self):
        self.assertEqual(pipeline.shift_months(dt.date(2026, 12, 15), -6), dt.date(2026, 6, 15))
        self.assertEqual(pipeline.shift_months(dt.date(2026, 8, 31), -6), dt.date(2026, 2, 28))

    def test_retrieval_windows_cover_six_months_without_gaps(self):
        start, end = dt.date(2026, 6, 15), dt.date(2026, 12, 14)
        windows = list(pipeline.weeks(start, end))
        self.assertEqual(windows[0][0], start)
        self.assertEqual(windows[-1][1], end)
        self.assertLessEqual(len(windows), 15)
        for previous, current in zip(windows, windows[1:]):
            self.assertEqual(previous[1] + dt.timedelta(days=1), current[0])

    def test_case_reports_are_browsable_but_not_treatment_recommendations(self):
        record = paper("Ketamine for acute agitation in the emergency department: a case report",
                       "12345678", ["Case Reports"])
        self.assertEqual(pipeline.study_type(record), "Case report")
        entry = pipeline.catalog_entry(record)
        self.assertIsNotNone(entry)
        self.assertEqual(entry["study_type"], "Case report")
        self.assertIsNone(pipeline.update.score_article(record))

    def test_dates_are_never_invented(self):
        record = paper("Ketamine versus etomidate in emergency intubation: randomized trial",
                       "12345679", ["Randomized Controlled Trial"], date="2026-08")
        self.assertIsNone(pipeline.publication_day(record))

    def test_historic_daily_issue_is_constructed_from_actual_date(self):
        records = [
            paper("Ketamine versus etomidate in emergency intubation: randomized trial",
                  "12345679", ["Randomized Controlled Trial"],
                  abstract="Both treatments were compared in emergency intubation."),
            paper("Magnesium for acute migraine in emergency department: a randomized trial",
                  "12345680", ["Randomized Controlled Trial"]),
            paper("Ketamine for acute agitation in the emergency department: a case report",
                  "12345681", ["Case Reports"]),
        ]
        result = pipeline.select(records, dt.date(2026,8,10), dt.date(2026,8,11))
        self.assertEqual(len(result["days"]),2)
        self.assertEqual(result["days"][0]["issue_type"], "retrospective_reconstruction")
        self.assertTrue(all(a["date"] == "2026-08-10" for a in result["days"][0]["articles"]))
        self.assertIn("Case report", {a["study_type"] for a in result["catalog"]})

    def test_no_fabricated_p_values_or_ci(self):
        article = {"title":"Acute resuscitation medication trial",
                   "abstract":"A clinical trial was conducted without numerical results.",
                   "pmid":"12345671","design":"Randomized trial","topic":"Resuscitation"}
        doc = pages.evidence_card(article, 1, {})
        self.assertIn("Numerical outcome graphic unavailable",doc)
        self.assertNotIn("p = 0.",doc)
        article["abstract"] = "The primary endpoint was compared. Relative risk 0.82 (95% CI 0.70 to 0.95), p = 0.012."
        doc = pages.evidence_card(article, 1,{})
        self.assertIn("p = 0.012",doc)
        self.assertIn("95% CI 0.70 to 0.95",doc)

    def test_page_has_bookmarkable_issue_links(self):
        page=pages.issue_page({"date":"2026-08-10","articles":[],"secondary_articles":[],
                               "issue_type":"retrospective_reconstruction"}, {}, "2026-08-09", "2026-08-11")
        self.assertIn("../2026-08-09/",page)
        self.assertIn("../2026-08-11/",page)
        self.assertIn("reconstructed later",page)


    def test_archived_issue_uses_the_same_editorial_front_page(self):
        article = {"title": "Trial of an emergency medicine intervention", "pmid": "11111111",
                   "date": "2026-08-10", "journal": "Test journal", "topic": "Resuscitation",
                   "design": "Randomized trial",
                   "abstract": "The primary endpoint was assessed. RR 0.82 (95% CI 0.70 to 0.95) was reported."}
        page = pages.issue_page({"date": "2026-08-10", "articles": [article],
                                 "issue_type": "retrospective_reconstruction"}, {}, "2026-08-09", "2026-08-11")
        self.assertIn('class="editorial-home archival-edition"', page)
        self.assertIn("static-study lead-study first-story", page)
        self.assertIn('href="../../study/?pmid=11111111"', page)
        self.assertIn('id="pmid-11111111"', page)
        self.assertEqual(page.count('id="pmid-11111111"'), 1)
        self.assertIn("data-reading-pmid", page)
        self.assertIn("feature-graphic", page)
        self.assertIn("95% CI 0.7 to 0.95", page)
        self.assertIn("Quoted abstract statement", page)
        self.assertIn("Detailed evidence notes", page)
        self.assertIn("reconstructed later", page)

    def test_no_fake_archive_visual(self):
        article = {"title": "Trial protocol", "pmid": "11111112", "date": "2026-08-10",
                   "abstract": "The proposed trial will compare two interventions."}
        page = pages.issue_page({"date":"2026-08-10","articles":[article]}, {}, None, None)
        self.assertNotIn('class="feature-graphic', page)
        self.assertIn("Numerical outcome graphic unavailable", page)


if __name__ == "__main__":
    unittest.main()
