"""Tests offline: simulano le risposte; non leggono fonti e non usano API."""
import importlib.util
import json
import sys
import types
import unittest
from types import SimpleNamespace as NS

from openai_editor import OpenAIEditorialClient, EditorialResponseError, strict_schema
from pilot_openai import SAMPLE, run_pilot

# update.py importa queste librerie all'avvio, ma rewrite/review non le usano
# direttamente. Se assenti, i doppi offline permettono di testare il contratto.
for name in ("anthropic", "feedparser"):
    if importlib.util.find_spec(name) is None:
        sys.modules[name] = types.ModuleType(name)

import update

TITLE = "La città di carta, una data per l'uscita italiana"
SUMMARY = ("Il distributore immaginario ha fissato l'arrivo in sala a febbraio. "
           "La regia dell'esempio è attribuita a Elena Rossi.")
BODY = (
    "Il film di prova La città di carta arriverà nelle sale italiane il 12 febbraio "
    "2027, secondo Fonte Dimostrativa. Il titolo fa parte di un esercizio inventato "
    "e il distributore immaginario Orizzonte ha annunciato la data.\n\n"
    "La regia nell'esempio è di Elena Rossi. La protagonista è una restauratrice "
    "che torna nella propria città dopo la chiusura del cinema di quartiere.\n\n"
    "Per il film immaginario non sono ancora stati annunciati né il cast né un trailer."
)

def decision(**overrides):
    result = {"publish": True, "section": "cinema", "title": TITLE,
              "summary": SUMMARY, "body": BODY, "scene": "sala",
              "tags": ["La città di carta", "Elena Rossi"], "work": "La città di carta",
              "reason": None}
    result.update(overrides)
    return result

def revision(**overrides):
    result = {"approve": True, "title": TITLE, "summary": SUMMARY, "body": BODY, "note": None}
    result.update(overrides)
    return result

class FakeResponses:
    def __init__(self, planned):
        self.planned = list(planned)
        self.requests = []

    def create(self, **kw):
        self.requests.append(kw)
        name, result, status = self.planned.pop(0)
        return NS(status=status, output=[NS(type="function_call", name=name,
                                            arguments=json.dumps(result))],
                  usage=NS(input_tokens=42, output_tokens=23))

def fake(*rows):
    responses = FakeResponses(rows)
    return OpenAIEditorialClient(client=NS(responses=responses)), responses

class EditorialTests(unittest.TestCase):
    def test_strict_schema(self):
        original = update.DECIDE_TOOL["input_schema"]
        strict = strict_schema(original)
        self.assertEqual(original["required"], ["publish"])
        self.assertEqual(set(strict["required"]), set(strict["properties"]))
        self.assertIn(None, strict["properties"]["section"]["enum"])
        self.assertFalse(strict["additionalProperties"])
        digest = strict_schema(update.DIGEST_TOOL["input_schema"])
        self.assertFalse(digest["properties"]["highlights"]["items"]["additionalProperties"])

    def test_write_and_review_existing_pipeline(self):
        client, api = fake(("decidi", decision(), "completed"),
                           ("rivedi", revision(), "completed"))
        art, reason = run_pilot(client, SAMPLE)
        self.assertIsNotNone(art, reason)
        self.assertEqual(art["title"], TITLE)
        self.assertEqual(len(api.requests), 2)
        for kw in api.requests:
            self.assertFalse(kw["store"])
            self.assertFalse(kw["parallel_tool_calls"])
            self.assertTrue(kw["tools"][0]["strict"])
            self.assertEqual(kw["model"], "gpt-6.2-sol")
        self.assertEqual([u["operation"] for u in client.usage], ["decidi", "rivedi"])

    def test_declined_article_not_reviewed(self):
        rejected = {key: None for key in decision()}
        rejected.update(publish=False, reason="notizia già trattata")
        client, api = fake(("decidi", rejected, "completed"))
        art, reason = run_pilot(client, SAMPLE)
        self.assertIsNone(art)
        self.assertIn("già trattata", reason)
        self.assertEqual(len(api.requests), 1)

    def test_incomplete_response(self):
        client, _ = fake(("decidi", decision(), "incomplete"))
        with self.assertRaises(EditorialResponseError):
            run_pilot(client, SAMPLE)

    def test_wrong_function(self):
        client, _ = fake(("settimana", decision(), "completed"))
        with self.assertRaises(EditorialResponseError):
            run_pilot(client, SAMPLE)

    def test_bad_field_type(self):
        client, _ = fake(("decidi", decision(publish="true"), "completed"))
        with self.assertRaises(EditorialResponseError):
            run_pilot(client, SAMPLE)

    def test_invalid_review_does_not_restore_draft(self):
        client, _ = fake(("decidi", decision(), "completed"),
                          ("rivedi", revision(body="Versione troppo corta."), "completed"))
        with self.assertRaises(update.Technical):
            run_pilot(client, SAMPLE)

    def test_weekly_contract(self):
        result = {"title": "Una settimana di cinema", "intro": "Test",
                  "highlights": [{"id": "test", "note": "Fatto di esempio"}]}
        client, api = fake(("settimana", result, "completed"))
        out = client.messages.create(model=update.MODEL_CHEAP, max_tokens=1500,
                                     system=update.DIGEST_SYSTEM, tools=[update.DIGEST_TOOL],
                                     tool_choice={"type": "tool", "name": "settimana"},
                                     messages=[{"role": "user", "content": "Fixture"}])
        self.assertEqual(out.content[0].input, result)
        self.assertEqual(api.requests[0]["tool_choice"]["name"], "settimana")

if __name__ == "__main__":
    unittest.main()
