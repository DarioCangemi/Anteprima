"""Offline tests: Facebook pacing and comment recovery must be independent."""
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import facebook_publish as fb


class CadenceTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc)

    def post(self, age, owner=fb.PAGE_ID):
        return {"id": str(age), "created_time": (self.now-timedelta(minutes=age)).isoformat(), "from": {"id":owner}}

    def test_spacing_and_single_post(self):
        self.assertEqual(fb.LIMIT, 1)
        self.assertFalse(fb.publication_window(self.now, [self.post(59)])[0])
        self.assertTrue(fb.publication_window(self.now, [self.post(60)])[0])
        self.assertTrue(fb.publication_window(self.now, [self.post(10,"visitor")])[0])

    def test_daily_cap_and_night(self):
        now=datetime(2027,1,1,21,tzinfo=timezone.utc)
        rows=[{"created_time":(now-timedelta(hours=i+1)).isoformat()} for i in range(14)]
        self.assertFalse(fb.publication_window(now,rows)[0])
        self.assertFalse(fb.publication_window(datetime(2027,1,1,2,tzinfo=timezone.utc),[])[0])
        self.assertTrue(fb.publication_window(datetime(2027,1,1,7,tzinfo=timezone.utc),[])[0])

    def test_unknown_timestamp_blocks_new_post(self):
        self.assertFalse(fb.publication_window(self.now,[{"id":"unknown"}])[0])

    def test_backlog_produces_only_one_new_post(self):
        items=[{"title":"Titolo "+str(i),"url":fb.SITE+"/notizie/"+str(i)+".html","image":fb.SITE+"/foto/test.jpg"} for i in range(4)]
        with patch.object(fb,"MODE","publish"), patch.object(fb,"article_queue",return_value=items), patch.object(fb,"authenticate_page"), patch.object(fb,"recent_posts",return_value=[]), patch.object(fb,"publication_window",return_value=(True,"ready")), patch.object(fb,"asset",return_value=b"image"), patch.object(fb,"ensure_comment"), patch.object(fb,"graph",side_effect=[{"post_id":"p"},{"message":fb.caption(items[0])}]) as graph:
            fb.main()
            self.assertEqual(sum(call.args[0]=="POST" for call in graph.call_args_list),1)

    def test_caption_includes_editorial_summary(self):
        item={"title":"Notizia","summary":"Le sale riaprono il 2 gennaio."}
        self.assertIn(item["summary"],fb.caption(item))
        self.assertNotIn(item["summary"],fb.caption(item,include_summary=False))
        self.assertTrue(fb.caption(item).endswith("L'articolo completo nel primo commento."))

    def test_deferred_publication_still_recovers_existing_comment(self):
        item={"title":"Notizia","url":fb.SITE+"/notizie/notizia.html","image":fb.SITE+"/foto/test.jpg"}
        item["summary"]="Il festival torna dal 2 gennaio."
        post={"id":"old","message":fb.caption(item, include_summary=False)}
        with patch.object(fb,"MODE","publish"), patch.object(fb,"article_queue",return_value=[item]), patch.object(fb,"authenticate_page"), patch.object(fb,"recent_posts",return_value=[post]), patch.object(fb,"publication_window",return_value=(False,"waiting")), patch.object(fb,"existing_comment",return_value=None), patch.object(fb,"ensure_comment") as ensure, patch.object(fb,"graph") as graph:
            fb.main()
            ensure.assert_called_once_with("old",item)
            graph.assert_not_called()


if __name__=="__main__":
    unittest.main()
