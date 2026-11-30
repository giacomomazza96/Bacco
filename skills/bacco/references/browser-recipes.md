# Browser recipes — tested on Google Maps IT, Nov 2026 (built-in browser and Claude in Chrome)

## Setup (once per research)
Open `https://www.google.com/maps`. Cookie page → click "Rifiuta tutto" (if one ref is off-screen, use the other). Inject the full content of `scripts/bacco.js` with javascript_tool ("B ready"), then the `B.use({...})` line from `bacco profile <dish>`. Keep the SAME tab and use `B.go()`/`B.search()`: `navigate` reloads the page and deletes `B` (re-inject + re-run `B.use`).

## Commands (javascript_tool; ≤2 searches or ≤2 places per call, 45 s limit)
| Call | Returns |
|---|---|
| `await B.where('Piazza X, Roma')` | `lat,lng` of the origin |
| `await B.search('kebab Trastevere Roma')` | counts: seen, new kept, total, closed, off-topic |
| `B.dump(0)`, `B.dump(40)` | 40 kept rows per call |
| `B.closed()` | names of closed places dropped at discovery |
| `await B.go('Name Address Roma'); await B.rev()` | facts line, dish topics with counts, ~5 visible reviews summary |
| `await B.rev('filter')` | same, typing the dish in review search: only if the user is signed in to Google (else unfiltered, noted) |

Row: `name|rating|reviews|price|lat|lng|category|dishInCard|idTail` (input of `bacco triage`; a 10th field `closed` is dropped by triage).
Facts line: `title | rating (count) from the star histogram | 5→1 histogram | price band | hours or "Chiuso…" | lat,lng | place id`.
Review summary: `n` visible reviews, dish hits, avg, ★1→5, date span; `dish topics` = Maps review topics matching the dish with mention counts (strongest cheap signal), `top topics`; non-zero keyword counts; low-star and dish 5★ excerpts.

## Signed-out limits (tested Nov 2026)
Without a Google account Maps shows ~5 reviews per place. Review search, sort ("Più recenti", "Voto più basso") and topic chips open "Accedi per usare al meglio Google Maps" and stay capped at 5. Never sign in; never click those controls. If the sign-in dialog appears, close it ("Chiudi") and continue.

## Travel time (finalists only)
`navigate https://www.google.com/maps/dir/<origin>/<name+address>/data=!4m2!4m1!3e0` (car; `3e2` walk), wait 2 s, `find "min"` and `find "km"` → first route. Batch the 3 finalists in one browser_batch. Do this last: it reloads the page.

## Press article → headings only
`[...document.querySelectorAll('h1,h2,h3')].map(h=>h.innerText.trim()).filter(Boolean).join('\n').slice(0,900)`
For one entry: `(document.body.innerText.match(/<Name>[\s\S]{0,600}/)||[''])[0]`.

## Tripadvisor rating (winner or disagreement only; no cookie click)
`navigate https://www.tripadvisor.it/Search?q=<name>+<city>`, wait 4 s, then
`(document.body.innerText.match(/RISTORANTE\n[^\n]+\n[\d,]+\nPunteggio[^\n]+\n\([^)]+\)/g)||['none']).slice(0,3).join('\n')`
Two results with the same name → "ambiguo". Reviews stay behind the banner → coverage `blocked`, rating goes in notes.

## Official menu PDF
Chrome's PDF viewer has no text layer: screenshot `scale 0.5` of the right page; record price + menu date.

## Known pitfalls
- Maps renders late: helpers wait internally; after `navigate` wait 2 s yourself.
- Only ~5 reviews per place when signed out; say so in limitations and lean on dish topics + histogram.
- Relative review dates ("3 settimane fa") stay relative; ledger dates null.
