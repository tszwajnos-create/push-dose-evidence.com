from unittest import TestCase, mock
import update
import surveillance as s


class FieldbookTests(TestCase):
    def test_dates(self):
        d=update.dt.date(2026,12,23)
        _, jobs=update.search_plan(d-update.dt.timedelta(days=6),d,True)
        for field in ['epdat','crdt']:
            q=next(q for _,q in jobs if '['+field+']' in q)
            self.assertEqual(len(update.split_pubmed_query(q)),2)

    def test_training_and_device(self):
        for title in ["Effect of reinforcement on nursing students' medication knowledge: randomized trial",
                      "Performance of a balloon guide catheter for endovascular treatment of acute stroke"]:
            self.assertEqual(update.editorial_lane(dict(title=title))[0],"secondary")

    def test_meta(self):
        self.assertIn('meta-analysis',update.determine_design('Systematic review of randomized controlled trials','')[0])

    def test_bad_feed(self):
        with self.assertRaises(ValueError):
            s.parse_feed(b'<rss/>','NEJM contents')

    @mock.patch.object(s,'request_bytes',return_value=b'<PubmedArticleSet/>')
    def test_partial_notices(self,_):
        with self.assertRaises(ValueError):
            s.notices(['100'])

    @mock.patch.object(s,'request_bytes',return_value=b'<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>23</PMID><CommentsCorrectionsList><CommentsCorrections RefType="RetractionIn"><PMID>42</PMID></CommentsCorrections></CommentsCorrectionsList></MedlineCitation></PubmedArticle></PubmedArticleSet>')
    def test_retraction(self,_):
        self.assertEqual(s.notices(['23'])['flags']['23'],[['Retracted','42']])
