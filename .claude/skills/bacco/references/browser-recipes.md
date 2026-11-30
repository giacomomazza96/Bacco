# Browser recipes (Claude in Chrome) — tested on Google Maps IT, Nov 2026

## Setup (once per research)
`tabs_context_mcp(createIfEmpty)` → `navigate https://www.google.com/maps` → javascript_tool with the full content of `scripts/bacco.js` (returns "B ready"). Keep using the SAME tab and `B.go()` for every Maps search: `navigate` reloads the page and deletes `B` (then re-inject).

## Commands (each one javascript_tool call, tiny output)
| Call | Returns |
|---|---|
| `await B.where('Piazza X, Roma')` | `lat,lng` of the origin |
| `await B.go('carbonara Testaccio Roma'); await B.list('carbonara')` | count + rows 0–12 |
| `B.more(13)` / `B.more(26)` … | next 13 rows (javascript output is cut at ~1000 chars) |
| `await B.go('Name Address Roma'); await B.rev('carbonara','recenti')` | facts line + review summary |
| `await B.rev('carbonara','bassa')` | lowest-rated dish reviews |

Row: `name|rating|reviews|price|lat|lng|category|dishInCard|idTail` (feed it to `bacco triage`).
Facts line: `title | rating (count) | 5→1 histogram | price band | today's hours | lat,lng | place id`.
Review summary: `n`, `dish` hits, avg, ★1→5, date span, keyword counts, ≤3 low and ≤2 top excerpts. If it says "filter NOT applied" or "box not found", retry once.

## Walking time (finalists only)
`navigate https://www.google.com/maps/dir/<origin>/<name+address>/data=!4m2!4m1!3e2`, wait 2 s, screenshot `scale 0.4` → first route "NN min · X km". (This reloads: re-inject `B` afterwards if needed, or do walks last.)

## Press article → headings only
`[...document.querySelectorAll('h1,h2,h3')].map(h=>h.innerText.trim()).filter(Boolean).join('\n').slice(0,900)`
Then, if needed, one more call for a specific entry: `(document.body.innerText.match(/<Name>[\s\S]{0,600}/)||[''])[0]`.

## Tripadvisor rating (no cookie click)
`navigate https://www.tripadvisor.it/Search?q=<name>+<city>`, wait 4 s, then
`(document.body.innerText.match(/RISTORANTE\n[^\n]+\n[\d,]+\nPunteggio[^\n]+\n\([^)]+\)/g)||[]).slice(0,3).join('\n')`
Reviews stay behind the banner → coverage `blocked`, rating goes in `notes`.

## TheFork (only if promotions matter)
`navigate https://www.thefork.it`, click the "nome del ristorante" box, type the name, wait 2 s, `find "search suggestion items"` → `read_page` the listbox. Absent → `not_listed` (default city may hide it). Never start a booking.

## Official menu PDF
Chrome's PDF viewer has no text layer: type a page number in the top bar or click a thumbnail, screenshot `scale 0.5`, find the dish; record price + menu date.

## Known pitfalls
- Maps renders late: the helpers wait internally; after `navigate` wait 2 s yourself.
- Output that contains query strings can be blocked by the tool: helpers return no URLs.
- Relative review dates ("3 settimane fa") stay relative in notes; ledger dates null.
