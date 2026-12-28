import os
import sys
import types
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch
from tempfile import TemporaryDirectory
import json
from datetime import datetime, timezone
sys.modules.setdefault("anthropic",types.ModuleType("anthropic"))
sys.modules.setdefault("feedparser",types.ModuleType("feedparser"))
import update
import image_registry as ir

class ImagesTests(TestCase):
    def test_strict_licence(self):
        for bad in ["CC BY-NC 4.0","CC BY-ND 2.0","CC BY-SA-NC 3.0","CC BY 4.0 extra"]:
            self.assertIsNone(ir.LICENSE.fullmatch(bad))
        for good in ["CC BY 4.0","CC BY-SA 3.0","CC0 1.0"]:
            self.assertIsNotNone(ir.LICENSE.fullmatch(good))
    def test_wrong_domain(self):
        self.assertFalse(ir.safe_host("https://upload.wikimedia.org.example.com/a",{"upload.wikimedia.org"}))
        self.assertFalse(ir.safe_host("http://upload.wikimedia.org/a",{"upload.wikimedia.org"}))
    def test_no_fake_poster_or_placeholder(self):
        a={"title":"Film","section":"cinema","summary":"Sommario","published":"2026-12-28T15:00:00+00:00","slug":"film","id":"id","url":"https://example.com/film","body":"Testo", "poster":"https://static.tvmaze.com/test.jpg"}
        self.assertNotIn("<img", update.card_html(a))
        self.assertNotIn("tc-main", update.card_html(a))
        self.assertIsNone(update.editorial_image(a))
    def test_metadata(self):
        meta={"LicenseShortName":{"value":"CC BY-SA 4.0"},"Artist":{"value":"Autore di prova"},"LicenseUrl":{"value":"https://creativecommons.org/licenses/by-sa/4.0/"}}
        resource={"query":{"pages":[{"title":"File:portrait.jpg","imageinfo":[{"descriptionurl":"https://commons.wikimedia.org/wiki/File:portrait.jpg","thumburl":"https://upload.wikimedia.org/a.jpg","mime":"image/jpeg","width":1500,"height":1200,"extmetadata":meta}]}]}}
        with patch.object(ir,"query",return_value=resource):
            self.assertEqual(ir.photo_info("portrait.jpg","Nome")["author"],"Autore di prova")
            meta["LicenseShortName"]={"value":"CC BY-NC 4.0"}
            self.assertIsNone(ir.photo_info("portrait.jpg","Nome"))
    def test_curated_lookup_and_retry(self):
        a={"title":"Luca Guadagnino al cinema", "tags":["Nome estraneo","Luca Guadagnino"],"published":"2026-12-28","section":"cinema"}
        data={"articles":[a]}
        with patch.object(ir,"photo_info",return_value=None) as fetch, patch.object(ir,"exact_portrait") as exact:
            ir.enrich(data,now=datetime(2026,12,28,tzinfo=timezone.utc),log=lambda *x:None)
            self.assertEqual(fetch.call_count,1)
            exact.assert_not_called()
            ir.enrich(data,now=datetime(2026,12,29,tzinfo=timezone.utc),log=lambda *x:None)
            self.assertEqual(fetch.call_count,1)
    def test_credit_and_own_photo(self):
        own={"photo":"visioni-una-porta.webp","title":"Una porta","section":"visioni"}
        self.assertIn("Illustrazione originale",update.image_credit(own,True))
        self.assertIn("/foto/visioni-una-porta.webp",update.cover(own))
    def test_no_last_update_banner(self):
        self.assertFalse(hasattr(update,"last_update_label"))
        self.assertNotIn("Aggiornato oggi",update.header_html())
        self.assertIn("Cerca",update.header_html())

if __name__=="__main__": main()
