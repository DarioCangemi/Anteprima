"""Offline smoke tests for editorial publication and the generated site."""
import json
import sys
import types
from pathlib import Path
from unittest.mock import Mock
import unittest

# Test generation without making network/API calls.
sys.modules.setdefault("anthropic", types.ModuleType("anthropic"))
sys.modules.setdefault("feedparser", types.ModuleType("feedparser"))
import update

class EditorialTests(unittest.TestCase):
    def test_quality_gate_fails_closed(self):
        client = Mock()
        art = {"title":"Notizia di cinema", "summary":"Sommario abbastanza lungo per la verifica editoriale.", "body":"parola "*85, "source":"ANSA"}
        client.messages.create.return_value.content = [types.SimpleNamespace(type="tool_use", input={"approve":True,"title":"", "body":"", "summary":""})]
        self.assertIsNone(update.review(client, "materiale", art, 60, 230))
    def test_rhetoric_gate(self):
        self.assertTrue(update.editorial_style_problem("Cinema","Sommario informativo","Nel materiale non sono indicati altri dettagli."))
        self.assertTrue(update.editorial_style_problem("Film","Il film torna nelle sale italiane il prossimo venerdì con una copia restaurata","Il film torna nelle sale italiane il prossimo venerdì con una copia restaurata."))
        self.assertFalse(update.editorial_style_problem("Il film torna in sala","Proiezioni da gennaio.","La distribuzione ha fissato l'uscita al 15 gennaio."))
    def test_review_rejects_boilerplate(self):
        client=Mock()
        art={"title":"Il trailer del film","summary":"Il film di Mario Rossi esce in sala il 31 gennaio.","body":"ANSA riporta la notizia.","source":"ANSA"}
        client.messages.create.return_value.content=[types.SimpleNamespace(type="tool_use",input={"approve":True,"title":art["title"],"summary":art["summary"],"body":"ANSA riporta la notizia. "+"parola "*75+"Resta da vedere."})]
        self.assertIsNone(update.review(client,"materiale",art,60,230))
    def test_poster_film_not_selected(self):
        film = {"section":"cinema", "title":"Artificial", "poster":"https://static.tvmaze.com/example.jpg", "poster_credit":"TVmaze", "tags":["Artificial"]}
        self.assertIsNone(update.editorial_image(film))
        self.assertNotIn("static.tvmaze.com", update.cover(film))
        update.attach_poster({}, {"section":"cinema", "work":"Artificial"})
    def test_priority_and_new_sections(self):
        self.assertEqual(update.DAILY_CAP,12)
        self.assertIn("attualita",dict(update.SECTIONS))
        self.assertTrue(update.belongs_to_section({"section":"cinema", "title":"Box office Italia"},"industria"))
        self.assertGreater(update.editorial_rank({"title":"Box office Italia","published":"2026-12-27"}),update.editorial_rank({"title":"Teaser","published":"2026-12-28"}))
    def test_links_and_date(self):
        h=update.head("Titolo","Sommario","https://www.anteprimanews.com/notizie/test.html","article","https://example.com/image.jpg")
        self.assertIn('max-image-preview:large',h)
        self.assertIn('og:image',h)
        self.assertIn('summary_large_image',h)
    def test_original_article(self):
        items=update.read_own()
        self.assertTrue(any(x["section"]=="visioni" and len(x["body"].split())>250 for x in items))

if __name__=="__main__":
    unittest.main()
