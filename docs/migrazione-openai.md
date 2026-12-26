# Anteprima News — banco di prova OpenAI

Questo branch è isolato: il sito, i feed, gli articoli esistenti, update.py e il
workflow di produzione restano invariati. Claude continua la sua programmazione.
Nessun workflow di prova è programmato e nessuna chiamata API a pagamento parte
da questo branch.

## Obiettivi e misure
- Riutilizzare i tre contratti redazionali esistenti: decidi, rivedi e settimana.
- Confrontare lo stesso materiale con Claude e GPT-6.2 Sol, senza pubblicare.
- Verificare correttezza, attribuzione, originalità, titolo, sommario, rilevanza
  per l'Italia, assenza di doppioni e costo per bozza accettata.
- Una revisione non valida blocca il campione, non viene accettata la bozza precedente.
- Non introdurre nuove notizie da una singola fonte se i fatti sono insufficienti.
- Prima della produzione, aggiungere controlli indipendenti delle fonti, provare
  rubriche e digest reali, confrontare più campioni e misurare il costo.

## Avvio locale (solo dopo autorizzazione)
1. Configurare una chiave API OpenAI dedicata al progetto, con fatturazione e
   soglia di spesa adeguata. In GitHub inserirla come Secret OPENAI_API_KEY:
   mai nel repository, nei log o in chat. Per collaudo locale usare una variabile
   d'ambiente protetta.
2. Installare `python -m pip install feedparser anthropic openai`.
3. Eseguire `python -m unittest -v test_openai_editor` (offline).
4. Eseguire solo dopo approvazione `python pilot_openai.py --live`
   (campione fittizio, non pubblicabile; massimo due chiamate per test).
   Il modello può essere configurato in ANTEPRIMA_OPENAI_MODEL;
   default gpt-6.2-sol con output limitato e senza retry automatici.
5. Fornire un file di prova locale via `--fixture` con campi item, fulltext e
   recent per confrontare lo stesso materiale. L'output è una bozza su stdout,
   senza modifica dei file del sito. Non pubblicare né salvare come notizia
   il campione fittizio.

## Fasi successive
- Collaudo dal branch con una Action a invio manuale e accesso limitato alla sola
  chiave API, senza permessi di scrittura né pubblicazione.
- Comparazione su un piccolo lotto di notizie vere con giudizio umano prima
  della messa in produzione.
- Solo dopo risultati e costi accettabili: scelta provider via configurazione
  esplicita, mantenendo Claude come opzione di ritorno, quindi revisione e digest.
- Nessun failover silenzioso o doppio invio; niente aggiramenti dei filtri.
