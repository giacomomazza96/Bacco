# Ledger spec (input of `bacco ledger`)

One `key: value` per line; `#` comments. Repeatable: `query`, `zone`, `limit`, `press`, `place`, `sample`.

```
area: Piazza Fonteiana, Roma (max 30 min in auto)
dish: kebab
mode: car                      # walk | car
max_min: 30
origin_query: Piazza+Fonteiana,+Roma
when: 2026-12-05T20:00:00+01:00   # optional; default = now (opening is then not judged)
query: Google Maps: kebab vicino Piazza Fonteiana Roma
zone: Monteverde
limit: ~5 reviews loaded per place; Tripadvisor names ambiguous for chains
press: https://www.gamberorosso.it/notizie/i-migliori-kebab-di-roma-dalle-nostre-guide/ (2021)
place: omda | OMDA KEBAB | OMDA KEBAB Roma | Via Oderisi da Gubbio 184 | 4.7 | 1028 | 2.2 | 7 | read most_relevant 5 0 | blocked 4,7 (22) | temi: kebab 120; kebab medio ~9€ da recensione
place: siria | Kebab SIRIA | Kebab SIRIA Viale Somalia Roma | Viale Somalia | 4.5 | 702 | ? | closed | read newest 5 0 | not_checked | press 2021
sample: omda | 5 | Definito il miglior kebab provato dal recensore.
```

`place` fields: id | name | Maps query | address | Google rating | review count | km | minutes or `closed` | Google coverage | Tripadvisor | notes.
- Google coverage: `read <newest|lowest|mixed|most_relevant> <n read> <n negative>` (signed-out Maps: `read most_relevant 5 <n>`), or `blocked` / `not_checked`. Put dish-topic counts in notes (e.g. "temi: tiramisù classico 186").
- Tripadvisor: `blocked` (rating seen in search only, reviews unread) / `not_listed` / `not_checked`, then free text (rating) that goes to notes.
- `sample`: id | stars | paraphrase ≤300 chars (never copy reviews).
- `?` = unknown. Minutes over `max_min` → excluded as outside the area. Full schema: docs/data-format.md in the BACCO repo.
