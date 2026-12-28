# Anteprima News 2.0 — proposta, non pubblicata

Branch separato da main. Nessun avvio di raccolta RSS, chiamata IA o pubblicazione
social è necessario per l'anteprima.

## Modifiche
- Identità editoriale avorio/nero/rosso, homepage e pagina articolo responsive.
- Apertura scelta per priorità editoriale da una finestra di notizie recenti;
  ultime notizie cronologiche distinte. Per i vecchi articoli senza priorità
  si usa un criterio conservativo basato sul titolo, non una verifica dei fatti.
- Cinema, TV, Industria, Visioni (solo produzione originale), Attualità e spettacolo.
  Le raccolte Industria e Attualità includono alcuni articoli preesistenti pertinenti
  senza modificare gli URL originali.
- Target 12 notizie/giorno in fascia 7–23; pubblicazione subordinata alla qualità.
  Controlli di revisione fail-closed, data della fonte obbligatoria e separata
  dalla data di pubblicazione del sito per le nuove notizie.
- Locandine TVmaze escluse dai film; metadati social/NewsArticle per immagini
  già accompagnate da un credito. Verifica licenze e identità dell'opera ancora
  necessaria prima di usare immagini come grandi copertine.
- Primo approfondimento originale di Visioni in scrivi.txt (bozza).
- Non cambia l'hosting, i credenziali, i feed o il budget. Il limite storico
  dell'archivio resta per ora a 500; migrazione dell'archivio in una fase successiva.

## Verifica offline
In una copia isolata del repository, con le dipendenze già installate:
```sh
python test_v2.py
python update.py --render-only
```
Il secondo comando legge articles.json, integra le bozze editoriali e rigenera
HTML senza API, senza feed e senza toccare articles.json. Non eseguire questo
comando in una copia di produzione prima dell'approvazione; i file HTML di
anteprima non vanno committati su main.

Test Python, generazione locale su snapshot di 500 voci (405 attive + 1 originale);
non è stato eseguito il flusso live a pagamento e la prova visuale browser va
completata in un ambiente con Chromium funzionante. Controllare prima del merge
layout 390px/1440px, immagini, link, feed, costi e regressioni.
