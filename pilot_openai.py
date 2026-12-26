"""Test isolato: importa solo le funzioni redazionali, NON chiama update.main().
Esecuzione esplicita con --live, massimo due richieste per un singolo campione.
Non legge RSS, non modifica articoli, non rigenera il sito, non fa push.
"""
import argparse
import json
import re
import sys
from pathlib import Path

from openai_editor import OpenAIEditorialClient

# Fixture completamente inventata, destinata solo a test tecnici.
SAMPLE = {
    "id": "test-editoriale-0001", "source": "Fonte Dimostrativa",
    "url": "https://example.com/campione",
    "title": "Il film di prova arriva a febbraio",
    "snippet": (
        "ESEMPIO INVENTATO per il collaudo: il distributore fittizio Orizzonte "
        "ha annunciato che il film immaginario La città di carta uscirà "
        "nelle sale italiane il 12 febbraio 2027. La regia è attribuita "
        "all'immaginaria Elena Rossi. La storia segue una restauratrice "
        "che torna nella sua città dopo la chiusura del cinema di quartiere. "
        "Il progetto non ha ancora un trailer, né un cast annunciato."
    ),
    "published": "2026-12-26T12:00:00+00:00",
}


def run_pilot(client, item, fulltext="", recent=()):
    import update
    # In produzione una revisione invalida può lasciare la prima bozza.
    # Qui applichiamo una regola più prudente: nessuna bozza senza revisione valida.
    original_review = update.review

    def fail_closed_review(*args, **kwargs):
        result = original_review(*args, **kwargs)
        if result == {}:
            raise update.Technical("revisione non valida: prova bloccata")
        return result

    update.review = fail_closed_review
    try:
        if update.title_blocked(item["title"]):
            return None, "titolo escluso dal filtro"
        art, reason = update.rewrite(client, item, fulltext, list(recent))
        if art:
            source_count = len(re.findall(re.escape(art["source"]), art["body"], re.I))
            if source_count != 1:
                return None, "attribuzione della fonte non univoca"
            if len(art["title"]) > 100 or len(art["summary"]) > 280:
                return None, "titolo o sommario oltre il limite editoriale"
            if not 1 <= len(art["tags"]) <= 3:
                return None, "tag non validi"
            if art["title"].casefold() == item["title"].casefold():
                return None, "titolo identico al materiale di partenza"
            if any(update.similar(art["title"], title) for title in recent):
                return None, "titolo simile a una notizia recente"
        return art, reason
    finally:
        update.review = original_review


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="consente l'uso a pagamento delle API")
    parser.add_argument("--fixture", type=Path, help="JSON con un singolo item e campi opzionali fulltext/recent")
    args = parser.parse_args()
    if not args.live:
        parser.error("nessuna chiamata effettuata; eseguire prima i test offline o scegliere --live")
    try:
        payload = json.loads(args.fixture.read_text(encoding="utf-8")) if args.fixture else {"item": SAMPLE}
        client = OpenAIEditorialClient()
        article, reason = run_pilot(client, payload["item"], payload.get("fulltext", ""), payload.get("recent", []))
        report = {"stato": "solo bozza, NON pubblicata", "fixture_inventata": not bool(args.fixture),
                  "model": client.model, "articolo": article, "motivo_scarto": reason,
                  "usage": client.usage}
        print(json.dumps(report, ensure_ascii=False, indent=2))
    except Exception as exc:
        # Non stampare rappresentazioni dell'errore HTTP o segreti.
        print("Test non concluso: " + type(exc).__name__, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
