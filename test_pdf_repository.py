import hashlib
import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch
import pdf_repository as p

PDF=b"%PDF-1.7\n"+b"x"*200+b"\n%%EOF\n"
MD5=hashlib.md5(PDF).hexdigest()
PMCID="PMC12345"
VERSION=PMCID+".1"
LINK=p.BASE+VERSION+"/"+VERSION+".pdf?md5="+MD5
ARTICLE={"pmid":"123456","pmcid":PMCID,"doi":"10.1234/x","title":"Example title","journal":"Example journal","date":"2026-12-21"}
META={"pmcid":PMCID,"pmid":"123456","doi":"10.1234/x","is_pmc_openaccess":"yes","is_retracted":"no","license_code":"CC BY","pdf_url":LINK,"is_manuscript":"no"}
LIST=('<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/"><IsTruncated>false</IsTruncated><CommonPrefixes><Prefix>'+VERSION+'/</Prefix></CommonPrefixes></ListBucketResult>').encode()

class PDFRepositoryTests(unittest.TestCase):
    def test_license_is_fail_closed(self):
        for license in ("CC BY","CC-BY","CC BY-SA","CC-BY-ND","CC0","CC-BY-4.0"):
            self.assertTrue(p.permitted({**META,"license_code":license}))
        for license in ("","TDM","CC-BY-NC","publisher license","CC-BY-NC-SA"):
            self.assertFalse(p.permitted({**META,"license_code":license}))
        self.assertFalse(p.permitted({**META,"is_pmc_openaccess":"no"}))
        self.assertFalse(p.permitted({**META,"is_retracted":"yes"}))

    def test_bucket_and_checksum_required(self):
        self.assertEqual(p.validated_pdf_url(LINK,VERSION),(LINK,MD5))
        self.assertIsNone(p.validated_pdf_url(LINK.replace(p.HOST,"other.example"),VERSION))
        self.assertIsNone(p.validated_pdf_url(LINK.split("?")[0],VERSION))
        self.assertIsNone(p.validated_pdf_url(LINK,VERSION+".1"))
        self.assertTrue(p.valid_pdf(PDF,MD5))
        self.assertFalse(p.valid_pdf(b"<html>login</html>",MD5))
        self.assertFalse(p.valid_pdf(PDF+b"wrong",MD5))

    def test_lookup_matches_identity_license_and_retraction(self):
        for data,status in [(META,"eligible"),({**META,"pmid":"999"},"identity_unverified"),
                            ({**META,"license_code":"CC-BY-NC"},"not_redistributable"),
                            ({**META,"is_retracted":"yes"},"retracted")]:
            with patch.object(p,"fetch",side_effect=[LIST,json.dumps(data).encode()]):
                self.assertEqual(p.lookup(ARTICLE)["status"],status)

    def test_verified_copy_written_and_linked_only_after_download(self):
        with tempfile.TemporaryDirectory() as td:
            with patch.object(p,"FILES",pathlib.Path(td)/"files"),patch.object(p,"MANIFEST",pathlib.Path(td)/"manifest.json"),patch.object(p,"fetch",side_effect=[LIST,json.dumps(META).encode(),PDF]):
                p.refresh({"2026-12-21":{"articles":[ARTICLE],"secondary_articles":[]}},max_lookups=1)
                r=p.manifest()["articles"]["123456"]
                self.assertTrue(p.stored(r,"123456"))
                self.assertEqual(p.file_for("123456").read_bytes(),PDF)
                self.assertIn('download>Download PDF',p.card(ARTICLE,{"123456":r},{"123456"}))
                p.file_for("123456").unlink()
                self.assertNotIn('download>Download PDF',p.card(ARTICLE,{"123456":r},{"123456"}))

    def test_indexed_pdf_link_not_mislabeled_as_uploaded(self):
        a={**ARTICLE,"pdf_url":"https://example.com/source.pdf"}
        s=p.card(a,{},set())
        self.assertIn("Source PDF link",s)
        self.assertIn("Open source PDF",s)
        self.assertNotIn("Download PDF",s)

    def test_date_deduplication(self):
        a={**ARTICLE}
        self.assertEqual(len(p.articles_for({"articles":[a],"secondary_articles":[a]})),1)
        self.assertEqual(len(p.all_articles({"2026-12-21":{"articles":[a]},"2026-12-20":{"articles":[a]}})),1)

if __name__=="__main__":
    unittest.main()
