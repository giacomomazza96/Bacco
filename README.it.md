# BACCO — Ricerca ristoranti con fonti verificabili

[![test](https://github.com/giacomomazza96/Bacco/actions/workflows/test.yml/badge.svg)](https://github.com/giacomomazza96/Bacco/actions/workflows/test.yml) · [English](README.md)

**Prima esplora. Poi verifica. Solo alla fine consiglia.**

Un plugin per Claude che risponde a domande come *"la carbonara più buona a max 45 minuti a piedi da piazza X"* come farebbe un ricercatore gastronomico scrupoloso: guarda almeno 40 locali su Google Maps, li ordina offline, legge le recensioni sul piatto dei 10 migliori, controlla stampa specializzata e Tripadvisor/TheFork e consiglia un locale più 2–3 alternative, con fonti e lacune dichiarate. Strumenti 100% gratuiti, circa 30k token per ricerca.

## Installazione

**Claude Code (marketplace):**

```
/plugin marketplace add giacomomazza96/Bacco
/plugin install bacco@bacco
```

**App Claude (Personalizza → Plugin → carica):** scarica `bacco-plugin.zip` dall'[ultima release](https://github.com/giacomomazza96/Bacco/releases/latest) e caricalo. Non usare il "Download ZIP" di GitHub: mette tutto dentro una cartella `Bacco-main/` e il caricamento lo rifiuta.

**Da una copia locale:** `claude --plugin-dir /percorso/di/Bacco`.

Poi chiedi un piatto e un luogo, oppure usa `/bacco`. Per leggere Google Maps direttamente serve uno strumento browser (Claude in Chrome o il browser integrato dell'app desktop); senza, BACCO usa i tuoi screenshot e la ricerca standard. Le ricerche finiscono in `private/` nella cartella di lavoro.

## Come funziona

1. **Esplorazione ampia**: 3–4 ricerche su Maps con estrazione compatta ([scripts/bacco.js](skills/bacco/scripts/bacco.js)) fino ad almeno 40 locali nel raggio.
2. **Triage offline**: il programma incluso ordina i locali per tempo a piedi stimato e voto corretto per numero di recensioni, premiando quelli citati dalla stampa.
3. **Verifica mirata**: recensioni recenti e più negative sul piatto per i primi 10, tempo a piedi e Tripadvisor per gli ultimi 3, prezzo dal menu ufficiale per il vincitore.
4. **Controllo del registro**: ogni dato cita una fonte; il programma rifiuta voti senza fonte, disponibilità inventate e punteggi non motivati prima del report.

Sempre in sola lettura: non prenota, non fa login, non accetta cookie e non pubblica nulla.

## Prova rapida del programma — Python 3.10+, nessuna dipendenza

```sh
python3 skills/bacco/scripts/bacco check examples/research-demo.json
python3 skills/bacco/scripts/bacco plan examples/research-demo.json
python3 skills/bacco/scripts/bacco report examples/research-demo.json
python3 -m unittest discover -s tests -v
```

I locali nell’esempio non esistono: il report è marcato DEMO. Non usarlo per una cena reale.

## Stato del progetto

Prototipo iniziale (v0.2), non valutato in modo indipendente. Il programma non fa chiamate di rete: la navigazione la fanno gli strumenti dell'agente. Non sono integrati API di Google Maps, prenotazioni, modelli AI o apprendimento automatico. Nessun impatto o numero di utenti è dichiarato. Tieni preferenze, esperienze e ricerche in file privati esclusi dalla pubblicazione.

Per il formato dei dati: [docs/data-format.md](docs/data-format.md). Per il metodo: [docs/method.md](docs/method.md). Per altri agenti: [AGENTS.md](AGENTS.md).
