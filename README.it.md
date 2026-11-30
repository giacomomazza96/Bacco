# BACCO — Ricerca ristoranti con fonti verificabili

BACCO traduce un metodo personale di ricerca gastronomica in un flusso riutilizzabile: esplorare la zona, verificare le informazioni e soltanto dopo confrontare le alternative.

## Cosa funziona adesso

- Istruzioni per Claude Code e altri agenti con strumenti web autorizzati.
- Un programma Python locale per preparare ricerche, controllare il registro delle fonti e generare un confronto.
- Gestione esplicita di dati mancanti, accesso Maps diretto o indiretto, vincoli e punteggi soggettivi.
- Ricerca 100% gratuita tramite browser in sola lettura: Google Maps come fonte principale, TheFork e Tripadvisor come controlli incrociati, con copertura delle recensioni registrata e verificata dal CLI ([protocollo](docs/browser-research.md)).
- Un esempio completamente fittizio e test automatici.

**Il programma non cerca online da solo.** La lettura di Maps, TheFork e Tripadvisor la fa l'agente con il browser dell'utente (ad esempio Claude in Chrome), senza API a pagamento. Non sono integrati API di Google Maps, scraping automatico, prenotazioni, modelli AI, calendari, automazioni sulla VPS o apprendimento automatico. Le funzioni di ricerca richiedono un agente con strumenti separati, oppure dati raccolti da una persona. Non occorre acquistare API per provare l’esempio.

## Prova rapida

Dalla cartella del progetto, con Python 3.10 o successivo:

```sh
python3 skills/bacco/scripts/bacco check examples/research-demo.json
python3 skills/bacco/scripts/bacco plan examples/research-demo.json
python3 skills/bacco/scripts/bacco report examples/research-demo.json
python3 -m unittest discover -s tests -v
```

I locali nell’esempio non esistono: il report è marcato DEMO. Non usarlo per una cena reale.

Il repository è un plugin per Claude: `.claude-plugin/plugin.json` più la skill `bacco` in [skills/bacco/](skills/bacco/SKILL.md), che contiene anche il proprio programma offline (`skills/bacco/scripts/bacco`, Python 3.10+, solo libreria standard).

- **App Claude (Personalizza → Plugin → carica):** scarica lo zip della release oppure crealo con `git archive --format=zip -o bacco-plugin.zip HEAD`. Il "Download ZIP" di GitHub mette tutto dentro una cartella `Bacco-main/`: se il caricamento lo rifiuta, usa lo zip di `git archive`, che ha `.claude-plugin/` al primo livello.
- **Claude Code:** `claude --plugin-dir /percorso/di/Bacco`, oppure apri questa cartella e chiedi di seguire `skills/bacco/SKILL.md`.

Poi chiedi, ad esempio: *"la carbonara più buona a max 45 minuti a piedi da piazza X"*, oppure usa `/bacco`. La skill vede almeno 40 locali su Maps con estrazione compatta, li ordina offline con il comando `triage` (tempo a piedi stimato, voti corretti per numero di recensioni, citazioni della stampa) e verifica i 10 migliori con le recensioni filtrate per piatto. Obiettivo: circa 30k token per ricerca. Le ricerche finiscono in `private/` nella cartella di lavoro. `AGENTS.md` resta per altri agenti e per lo sviluppo. Tieni preferenze personali, esperienze e ricerche in file privati esclusi dalla pubblicazione. Non caricare dati riservati per provare il progetto.

L’agente deve indicare le fonti effettivamente consultate, leggere i menu quando accessibili, distinguere orari pubblicati e apertura confermata, non inventare recensioni o disponibilità e motivare i confronti. Un controllo automatico riuscito verifica la coerenza del registro, non l’attendibilità reale dei siti.

## Stato del progetto

Prototipo iniziale (v0.1), appena pubblicato. Nessun impatto, numero di utenti o utilizzo da terzi è dichiarato. La candidatura a programmi per progetti open source è distinta dallo sviluppo e va valutata con informazioni reali.

Per il formato dei dati: [docs/data-format.md](docs/data-format.md). Per il metodo: [docs/method.md](docs/method.md).
