"""Smoke tests for clinically focused rule-based literature triage."""
import unittest
import json
import urllib.parse
from unittest.mock import patch
import update


def record(title, abstract="", pubtypes=None, pmid="12345678"):
    return {
        "title": title,
        "abstractText": abstract,
        "pmid": pmid,
        "doi": "10.1000/example." + pmid,
        "firstPublicationDate": "2026-12-15",
        "pubTypeList": {"pubType": pubtypes or ["Journal Article"]},
    }


class ScreeningTests(unittest.TestCase):
    def test_thiamine_dka_rct_selected_and_classified(self):
        a = update.score_article(record(
            "Thiamine as adjunct therapy in diabetic ketoacidosis: a randomized controlled trial",
            "Emergency department patients with diabetic ketoacidosis were randomized.",
            ["Randomized Controlled Trial", "Journal Article"],
        ))
        self.assertIsNotNone(a)
        self.assertEqual(a["topic"], "Endocrine")
        self.assertGreaterEqual(a["score"], 80)

    def test_opioid_analgesia_ed_selected(self):
        a = update.score_article(record(
            "Nebulized fentanyl for acute pain in older emergency department patients: a randomized trial",
            "Patients received fentanyl compared with placebo.",
            ["Randomized Controlled Trial"],
        ))
        self.assertIsNotNone(a)
        self.assertEqual(a["topic"], "Sedation & RSI")

    def test_tbi_diagnostic_biomarkers_excluded(self):
        a = update.score_article(record(
            "Blood biomarkers for CT decision-making in adults with mild traumatic brain injury",
            "Meta-analysis of diagnostic accuracy and imaging.",
            ["Meta-Analysis"],
        ))
        self.assertIsNone(a)

    def test_case_report_excluded(self):
        a = update.score_article(record(
            "Ketamine treatment of emergency agitation: a case report",
            "A patient arrived in the emergency department.",
            ["Case Reports"],
        ))
        self.assertIsNone(a)

    def test_adult_study_not_assigned_pediatrics(self):
        self.assertEqual(
            update.classify_topic(
                "Anticoagulation reversal in adult trauma patients",
                "Background: pediatric patients might require different care.",
            ),
            "Trauma",
        )

    def test_older_article_data_is_preserved(self):
        original = {
            "reports": [{
                "date": "2026-12-14",
                "screening_version": 2,
                "articles": [{
                    "pmid": "999",
                    "doi": "",
                    "title": "Older published article",
                    "topic": "Resuscitation",
                    "score": 80,
                }],
                "note": "Old report",
            }]
        }
        previous = update.search_europe_pmc
        try:
            update.search_europe_pmc = lambda _: [
                record(
                    "Thiamine treatment during diabetic ketoacidosis in emergency care: randomized trial",
                    "Emergency department randomized pharmacotherapy study",
                    ["Randomized Controlled Trial"],
                    pmid="456",
                )
            ]
            current = update.build_report(original, update.dt.date(2026, 12, 15))
            self.assertEqual(current["reports"][1], original["reports"][0])
            self.assertEqual(len(current["reports"][0]["articles"]), 1)
        finally:
            update.search_europe_pmc = previous


    def test_outpatient_adherence_study_excluded(self):
        a = update.score_article(record(
            "Medication adherence after stroke in emergency care: post-stroke follow-up",
            "Patients received medication adherence counseling during community follow-up."
        ))
        self.assertIsNone(a)

    def test_direct_pdf_url_from_metadata(self):
        a = record(
            "Thiamine treatment in emergency diabetic ketoacidosis: randomized trial",
            "Patients with DKA in emergency care received thiamine.",
            ["Randomized Controlled Trial"],
        )
        a["pmcid"] = "PMC12345678"
        a["isOpenAccess"] = "Y"
        a["fullTextUrlList"] = {"fullTextUrl": [
            {"documentStyle": "pdf", "url": "https://publisher.example.org/paper.pdf"}
        ]}
        x = update.score_article(a)
        self.assertIsNotNone(x)
        self.assertEqual(x["pdf_url"], "https://publisher.example.org/paper.pdf")
        self.assertEqual(x["full_text_url"], "https://europepmc.org/articles/PMC12345678")


    def test_telemedicine_research_is_secondary(self):
        lane, reason = update.editorial_lane({
            "title": "Telemedicine follow-up and medication adherence after acute stroke",
            "design": "Observational study",
        })
        self.assertEqual(lane, "secondary")

    def test_nonmedication_intervention_not_featured(self):
        lane, _ = update.editorial_lane({"title": "Foot reflexology as adjunctive therapy in migraine management: randomized controlled trial", "abstract": "Standard medications continued.", "design": "Randomized trial"})
        self.assertEqual(lane, "secondary")

    def test_guideline_evaluation_is_not_guideline(self):
        self.assertEqual(update.determine_design("Impact of a clinical guideline: retrospective observational study", "Journal Article")[0], "Observational study")

    def test_older_indexed_paper_moves_to_second_look(self):
        rec = record("Prehospital administration of antibiotics for sepsis: a systematic review", "Antibiotics compared in emergency care.", ["Systematic Review"])
        rec["firstPublicationDate"] = "2023-10-11"
        with patch.object(update, "search_europe_pmc", return_value=[rec]):
            result = update.build_report({"reports":[]}, update.dt.date(2026,12,21))["reports"][0]
        self.assertEqual(result["articles"], [])
        self.assertTrue(result["secondary_articles"][0]["late_indexed"])

    def test_named_drug_randomized_trial_is_primary(self):
        lane, _ = update.editorial_lane({
            "title": "Ketamine versus etomidate during intubation in critically ill adults: randomized trial",
            "design": "Randomized trial",
        })
        self.assertEqual(lane, "primary")

    def test_medication_discrepancies_are_secondary(self):
        lane, _ = update.editorial_lane({
            "title": "Pharmacist-led identification of medication discrepancies in emergency care",
            "design": "Observational study",
        })
        self.assertEqual(lane, "secondary")

    def test_elective_procedure_anesthesia_secondary(self):
        lane, _ = update.editorial_lane({
            "title": "Remimazolam versus propofol during elective surgery for atrial fibrillation",
            "design": "Randomized trial",
        })
        self.assertEqual(lane, "secondary")

    def test_archives_preserve_old_issue_and_new_lanes(self):
        old = {"reports": [{
            "date": "2026-12-13", "screening_version": 3,
            "articles": [{"pmid": "9", "doi": "", "title": "Previously curated"}],
            "secondary_articles": [{"pmid": "8", "doi": "", "title": "Previously secondary"}],
        }]}
        previous = update.search_europe_pmc
        try:
            update.search_europe_pmc = lambda _: [
                record(
                    "Ketamine versus etomidate for intubation in critically ill adults: a randomized trial",
                    "Drug treatment was compared in emergency intubation.",
                    ["Randomized Controlled Trial"],
                    pmid="55555",
                ),
                record(
                    "Pharmacist-led medication discrepancies in emergency department admissions",
                    "Medication safety research in emergency care.",
                    ["Observational Study"],
                    pmid="66666",
                )
            ]
            newer = update.build_report(old, update.dt.date(2026, 12, 14))
            self.assertEqual(newer["reports"][1], old["reports"][0])
            self.assertEqual(len(newer["reports"][0]["articles"]), 1)
            self.assertEqual(newer["reports"][0]["articles"][0]["lane"], "primary")
            self.assertEqual(len(newer["reports"][0]["secondary_articles"]), 1)
        finally:
            update.search_europe_pmc = previous

    def test_acute_treatment_title_with_drug_in_abstract_is_primary(self):
        a = update.score_article(record("Acute Treatment of Hyperkalemia in the Emergency Department: A Randomized Clinical Trial",
            "Patients received insulin, dextrose, or nebulized salbutamol.", ["Randomized Controlled Trial"]))
        self.assertIsNotNone(a)
        self.assertEqual(a["lane"], "primary")
        self.assertEqual(a["topic"], "Endocrine")

    def test_pubmed_search_plan_has_separate_date_fields_and_journal_targets(self):
        europe, pubmed = update.search_plan(update.dt.date(2026, 12, 12), update.dt.date(2026, 12, 18), True)
        self.assertGreaterEqual(len(update.JOURNALS), 40)
        self.assertTrue(any("FIRST_IDATE" in q for _, q in europe))
        self.assertTrue(any("FIRST_PDATE" in q for _, q in europe))
        self.assertTrue(any("[edat]" in q for _, q in pubmed))
        self.assertTrue(any("[dp]" in q for _, q in pubmed))
        self.assertTrue(all(any('"' + journal + '"[jour]' in q for _, q in pubmed) for journal in update.JOURNALS))

    def test_pubmed_xml_conversion(self):
        xml = b"""<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>123</PMID><Article>
        <ArticleTitle>Oseltamivir for critically ill patients with influenza: randomized trial</ArticleTitle>
        <Abstract><AbstractText Label="RESULTS">Patients randomized.</AbstractText></Abstract>
        <Journal><Title>Example Journal</Title><JournalIssue><PubDate><Year>2026</Year><Month>Dec</Month></PubDate></JournalIssue></Journal>
        <ArticleDate DateType="Electronic"><Year>2026</Year><Month>12</Month><Day>17</Day></ArticleDate>
        <PublicationTypeList><PublicationType>Randomized Controlled Trial</PublicationType></PublicationTypeList>
        </Article></MedlineCitation><PubmedData><ArticleIdList><ArticleId IdType="doi">10.1000/example</ArticleId></ArticleIdList></PubmedData>
        </PubmedArticle></PubmedArticleSet>"""
        rec = update.parse_pubmed(xml)[0]
        self.assertEqual(rec["firstPublicationDate"], "2026-12-17")
        self.assertEqual(rec["doi"], "10.1000/example")
        self.assertEqual(rec["abstractText"], "RESULTS: Patients randomized.")
        self.assertEqual(update.score_article(rec)["lane"], "primary")

    def test_secondary_can_be_promoted_once_and_primary_is_not_duplicated(self):
        new = record("Acute Treatment of Hyperkalemia in the Emergency Department: A Randomized Clinical Trial",
                     "Insulin and salbutamol compared in acute care.", ["Randomized Controlled Trial"], pmid="100")
        old = {"reports": [{"date": "2026-12-16", "screening_version": 3, "articles": [],
                            "secondary_articles": [{"pmid": "100", "doi": "10.1000/example.100"}]}]}
        with patch.object(update, "search_europe_pmc", return_value=[new]):
            report = update.build_report(old, update.dt.date(2026, 12, 17))
            self.assertTrue(report["reports"][0]["articles"][0]["previously_secondary"])
            second = update.build_report(report, update.dt.date(2026, 12, 18))
            self.assertEqual(second["reports"][0]["articles"], [])

    def test_partial_search_is_not_negative_search(self):
        def search(query):
            if "FIRST_IDATE" in query:
                raise ConnectionError("unavailable")
            return []
        with patch.object(update, "search_europe_pmc", side_effect=search):
            report = update.build_report({"reports": []}, update.dt.date(2026, 12, 18))["reports"][0]
        self.assertEqual(report["search_status"], "Search incomplete")
        self.assertIn("not evidence of no publications", report["note"])
        self.assertGreater(report["searches_attempted"], len(update.TOPIC_SEARCHES) * 2)

    def test_successful_empty_search_performs_verification(self):
        with patch.object(update, "search_europe_pmc", return_value=[]) as search:
            report = update.build_report({"reports": []}, update.dt.date(2026, 12, 18))["reports"][0]
        self.assertEqual(report["search_status"], "No eligible treatment articles")
        self.assertEqual(search.call_count, len(update.TOPIC_SEARCHES) * 2 + 2)

    def test_request_retries_twice_after_failure(self):
        with patch.object(update.urllib.request, "urlopen", side_effect=ConnectionError("test")) as request, patch.object(update.time, "sleep"):
            with self.assertRaises(ConnectionError):
                update.request_bytes("https://example.invalid/")
            self.assertEqual(request.call_count, 3)

    def test_europe_pmc_paginates_to_reported_count(self):
        def page(start, end, cursor):
            return json.dumps({"hitCount": 425, "nextCursorMark": cursor,
                               "resultList": {"result": [{"pmid": str(x)} for x in range(start, end)]}}).encode()
        pages = [page(1, 101, "c1"), page(101, 201, "c2"), page(201, 301, "c3"),
                 page(301, 401, "c4"), page(401, 426, "c5")]
        with patch.object(update, "request_bytes", side_effect=pages) as request:
            result = update.search_europe_pmc("test")
        self.assertEqual(len(result), 425)
        self.assertEqual(result.matched, 425)
        self.assertEqual(result.pages, 5)
        self.assertEqual(result.issues, [])
        cursors = [urllib.parse.parse_qs(urllib.parse.urlparse(call.args[0]).query)["cursorMark"][0]
                   for call in request.call_args_list]
        self.assertEqual(cursors, ["*", "c1", "c2", "c3", "c4"])

    def test_exactly_one_full_page_is_complete(self):
        page = {"hitCount": 100, "resultList": {"result": [{"pmid": str(i)} for i in range(1, 101)]}}
        with patch.object(update, "request_bytes", return_value=json.dumps(page).encode()):
            result = update.search_europe_pmc("test")
        self.assertEqual(len(result), 100)
        self.assertEqual(result.issues, [])

    def test_europe_pmc_stalled_cursor_retains_records_and_flags_gap(self):
        page = {"hitCount": 2, "nextCursorMark": "*", "resultList": {"result": [{"pmid": "1"}]}}
        with patch.object(update, "request_bytes", return_value=json.dumps(page).encode()):
            result = update.search_europe_pmc("test")
        self.assertEqual(len(result), 1)
        self.assertTrue(result.issues)
        self.assertIn("stalled cursor", result.issues[0])

    def test_europe_pmc_later_page_failure_preserves_first_page(self):
        page = {"hitCount": 2, "nextCursorMark": "next", "resultList": {"result": [{"pmid": "1"}]}}
        with patch.object(update, "request_bytes", side_effect=[json.dumps(page).encode(), ConnectionError("timeout")]):
            result = update.search_europe_pmc("test")
        self.assertEqual(len(result), 1)
        self.assertIn("Page 2", result.issues[0])
        self.assertEqual(result.matched, 2)

    @staticmethod
    def pubmed_xml(ids):
        return ("<PubmedArticleSet>" + "".join(
            f"<PubmedArticle><MedlineCitation><PMID>{uid}</PMID><Article><ArticleTitle>Example</ArticleTitle></Article></MedlineCitation></PubmedArticle>"
            for uid in ids) + "</PubmedArticleSet>").encode()

    def test_pubmed_fetches_all_425_ids_in_batches(self):
        def request(url):
            params = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
            if "esearch.fcgi" in url:
                self.assertEqual(params["retmax"], ["10000"])
                return json.dumps({"esearchresult": {"count": "425", "idlist": [str(i) for i in range(1, 426)]}}).encode()
            return self.pubmed_xml(params["id"][0].split(","))
        with patch.object(update, "request_bytes", side_effect=request) as call:
            result = update.search_pubmed("test")
        self.assertEqual(len(result), 425)
        self.assertEqual(result.matched, 425)
        self.assertEqual(result.pages, 4)
        self.assertEqual(result.issues, [])
        self.assertEqual(call.call_count, 4)
        self.assertEqual(result[-1]["pmid"], "425")

    def test_pubmed_split_date_ranges_do_not_overlap(self):
        query = 'alpha AND ("2026/12/13"[edat] : "2026/12/19"[edat])'
        subs = update.split_pubmed_query(query)
        self.assertEqual(subs, ['alpha AND ("2026/12/13"[edat] : "2026/12/16"[edat])',
                                'alpha AND ("2026/12/17"[edat] : "2026/12/19"[edat])'])
        def request(url):
            params = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
            if "esearch.fcgi" in url:
                q = params["term"][0]
                if q == query:
                    ids, count = ["1", "2", "3"], 4
                elif q == subs[0]:
                    ids, count = ["1", "2"], 2
                else:
                    self.assertEqual(q, subs[1])
                    ids, count = ["3", "4"], 2
                return json.dumps({"esearchresult": {"count": str(count), "idlist": ids}}).encode()
            return self.pubmed_xml(params["id"][0].split(","))
        with patch.object(update, "PUBMED_UID_LIMIT", 3), patch.object(update, "request_bytes", side_effect=request):
            result = update.search_pubmed(query)
        self.assertEqual([a["pmid"] for a in result], ["1", "2", "3", "4"])
        self.assertEqual(result.issues, [])

    def test_pubmed_handles_missing_and_failed_batch_without_losing_others(self):
        def request(url):
            params = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
            if "esearch.fcgi" in url:
                return json.dumps({"esearchresult": {"count": "5", "idlist": ["1", "2", "3", "4", "5"]}}).encode()
            ids = params["id"][0].split(",")
            if ids == ["3", "4"]:
                raise ConnectionError("unavailable")
            if ids == ["1", "2"]:
                return self.pubmed_xml(["1"])
            return self.pubmed_xml(ids)
        with patch.object(update, "PUBMED_BATCH_SIZE", 2), patch.object(update, "request_bytes", side_effect=request):
            result = update.search_pubmed("test")
        self.assertEqual([r["pmid"] for r in result], ["1", "5"])
        self.assertEqual(result.matched, 5)
        self.assertIn("EFetch batch 2", " ".join(result.issues))

    def test_report_retains_records_from_partial_queries_and_does_not_claim_complete(self):
        rec = record("Acute Treatment of Hyperkalemia in the Emergency Department: A Randomized Clinical Trial",
                 "Insulin and salbutamol compared in acute care.", ["Randomized Controlled Trial"], pmid="123")
        partial = update.SearchResults([rec], matched=2, pages=1, issues=["Page two failed"])
        with patch.object(update, "search_europe_pmc", return_value=partial):
            report = update.build_report({"reports": []}, update.dt.date(2026,12,19))["reports"][0]
        self.assertEqual(report["search_status"], "Search incomplete")
        self.assertEqual(len(report["articles"]), 1)
        self.assertTrue(all(d["status"] == "partial" for d in report["search_details"].values()))
        self.assertEqual(report["searches_succeeded"], 0)

    def test_report_uses_multipage_completion_not_old_cap(self):
        records = [record("Irrelevant title", pmid=str(i)) for i in range(1, 425)]
        records.append(record("Thiamine treatment during diabetic ketoacidosis in emergency care: randomized trial",
                              "Drug therapy.", ["Randomized Controlled Trial"], pmid="425"))
        complete = update.SearchResults(records, matched=425, pages=5)
        with patch.object(update, "search_europe_pmc", return_value=complete):
            report = update.build_report({"reports": []}, update.dt.date(2026,12,19))["reports"][0]
        self.assertEqual(report["search_status"], "Search completed")
        self.assertEqual(report["records_unique"], 425)
        self.assertEqual(report["articles"][0]["pmid"], "425")
        self.assertEqual(report["capped_searches"], [])
        self.assertTrue(all(d["retrieved"] == d["matched"] for d in report["search_details"].values()))

    def test_all_search_failures_do_not_overwrite(self):
        original = {"reports": []}
        previous = update.search_europe_pmc
        try:
            def fail(_):
                raise ConnectionError("network unavailable")
            update.search_europe_pmc = fail
            with self.assertRaises(RuntimeError):
                update.build_report(original, update.dt.date(2026, 12, 15))
        finally:
            update.search_europe_pmc = previous


    def test_europe_pmc_failed_complex_query_uses_broader_fallback(self):
        calls = []
        def search(query):
            calls.append(query)
            if " AND (" + update.ED_TERMS + ")" in query:
                return update.SearchResults(issues=["Page 1: HTTP 503"])
            return update.SearchResults([], matched=0, pages=1)
        with patch.object(update, "search_europe_pmc", side_effect=search):
            report = update.build_report({"reports": []}, update.dt.date(2026, 12, 18))["reports"][0]
        self.assertEqual(report["search_status"], "No eligible treatment articles")
        self.assertGreater(len(calls), len(update.TOPIC_SEARCHES) * 2)
        self.assertTrue(any("FIRST_IDATE" in query and update.ED_TERMS not in query for query in calls))


    def test_pubmed_book_records_are_accounted_for_but_not_ranked(self):
        xml = b"""<PubmedArticleSet><PubmedBookArticle><BookDocument>
        <PMID>123</PMID><ArticleTitle>Emergency treatment</ArticleTitle>
        <Book><BookTitle>Clinical book</BookTitle><PubDate><Year>2026</Year></PubDate></Book>
        </BookDocument></PubmedBookArticle></PubmedArticleSet>"""
        records = update.parse_pubmed(xml)
        self.assertEqual(records[0]["pmid"], "123")
        self.assertIsNone(update.score_article(records[0]))


if __name__ == "__main__":
    unittest.main()
