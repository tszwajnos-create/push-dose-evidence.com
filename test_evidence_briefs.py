"""Source-provenance and conservative evidence brief tests."""
import unittest
import evidence_briefs as evidence
import enrich_abstracts as enrich


class EvidenceBriefTests(unittest.TestCase):
    def test_valid_ratio_and_ci_are_quoted_verbatim(self):
        source = (
            "Among 450 patients randomized to two drugs, the study assessed a clinical outcome. "
            "Adjusted odds ratio 0.72 (95% CI 0.52 to 0.93) was reported for the comparison. "
            "Safety outcomes included serious bleeding in both arms."
        )
        doc = {"title":"Drug A versus Drug B in emergency patients",
               "abstract":source,"pmid":"12345678","design":"Randomized trial",
               "topic":"Resuscitation"}
        b = evidence.brief(doc)
        self.assertEqual(len(b["ratio_intervals"]), 1)
        ratio = b["ratio_intervals"][0]
        self.assertEqual((ratio["estimate"], ratio["lower"], ratio["upper"]),(0.72,0.52,0.93))
        self.assertIn(ratio["quoted"],source)
        self.assertFalse(ratio["human_verified"])
        html = evidence.render(doc)
        self.assertIn("95% CI 0.52–0.93", html)
        self.assertIn("Null ratio = 1",html)
        self.assertIn("Not pharmacist verified",html)
        self.assertIn("human",html.lower())

    def test_rejects_mismatched_or_unsubstantiated_values(self):
        for source in [
            "The hazard ratio was 0.8 and p = 0.04.",
            "The odds ratio was 0.4 (95% CI 0.6 to 0.9).",
            "The hazard ratio was 3.2 (95% CI 1.0 to 2.1).",
        ]:
            self.assertEqual(evidence.ratio_intervals(source),[])
        out = evidence.render({"title":"An RCT","pmid":"10","abstract":"No numerical results supplied."})
        self.assertNotIn('class="jc-ci"',out)
        self.assertIn("No source-reported p value",out)

    def test_p_value_is_quoted_not_invented(self):
        src="A randomized controlled trial enrolled 80 patients in the emergency department. The primary endpoint differed between treatment groups (p = 0.02)."
        b = evidence.brief({"title":"Drug comparison","abstract":src})
        self.assertEqual(len(b["statistical_quotes"]),1)
        self.assertIn("p = 0.02",b["statistical_quotes"][0])
        self.assertFalse(b["human_verified"])

    def test_unsafe_html_is_escaped(self):
        bad={"title":"<img src=x onerror=alert(1)>","abstract":"Among 150 patients, <script>bad()</script> the groups were compared."}
        markup=evidence.render(bad)
        self.assertNotIn("<script>",markup)
        self.assertNotIn("<img",markup)
        self.assertNotIn("onerror",markup)

    def test_abstract_enrichment_preserves_original_on_failure(self):
        article={"pmid":"12345678","abstract":"Short abstract","abstract_truncated":True}
        reports={"reports":[{"articles":[article]}]}
        orig=article["abstract"]
        expanded,errors=enrich.enrich(reports, {},get_batch=lambda ids:{})
        self.assertEqual(expanded,0)
        self.assertEqual(errors,0)
        self.assertEqual(article["abstract"],orig)

    def test_abstract_enrichment_updates_only_matching_pubmed_article(self):
        a={"pmid":"12345678","abstract":"Short abstract","abstract_truncated":True}
        b={"pmid":"12345679","abstract":"Other short abstract","abstract_truncated":True}
        payload={"reports":[{"articles":[a,b]}]}
        source="Short abstract. " + "This is indexed source text containing methods and numerical outcomes. "*8
        updated,failed=enrich.enrich(payload,{},get_batch=lambda ids:{"12345678":source})
        self.assertEqual(updated,1)
        self.assertEqual(failed,0)
        self.assertFalse(a["abstract_truncated"])
        self.assertEqual(b["abstract"],"Other short abstract")


if __name__=="__main__":
    unittest.main()
