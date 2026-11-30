# Evidence ledger (schema version 1)

Use `examples/research-demo.json` as the executable example. During a research the agent normally writes a short spec and runs `python3 skills/bacco/scripts/bacco ledger <spec> --out <file>` ([spec format](../skills/bacco/references/ledger-spec.md)), which builds this JSON with sources and timestamps. Generate a private blank ledger with `python3 skills/bacco/scripts/bacco init private-research.json`. Fill in `request.when` as a timezone-aware ISO 8601 timestamp before running the other commands.

## Top level

- `schema_version`: 1.
- `demo`: true only for fictitious examples, prominently displayed in reports.
- `request`: `area`, `cuisines` (list), `when` (ISO datetime with timezone), `budget_eur` and `radius_km` (number or null). Optional `microzones`, `search_terms`, `required_feature`.
- `discovery`: `queries_run`, `microzones_checked`, `limitations`. These are researcher records, not automatic proof of coverage. `plan` proposes queries but never records them as executed.
- `sources`: list of objects with unique `id`, public http(s) `url`, `checked_at` (timezone-aware consultation datetime), `access` (`direct` or `indirect`) and `kind` (`google_maps`, `official`, `menu`, `review_platform`, `press` or `community`). Optional `method`: `browser`, `user_screenshot`, `fetch`, `web_search` or `manual`. `web_search` sources must be `indirect`, because a snippet is not a reading. A direct `google_maps` source without a `method` produces a warning. URLs must not contain user/password credentials or API keys.
- `restaurants`: list of candidates with unique `id`, `name`, optional `maps_url` and factual fields below. A numeric field may be omitted or null if unknown. Do not attach unverified precise claims as free-text notes.

## Facts and evidence

`google_rating` (0–5), `review_count` (nonnegative integer), `price_eur` (realistic per-person meal estimate), `menu_url`, `address`, `distance_km`, `table_availability`, `promotion` and `opening_status` require `evidence.FIELD = ["source-id", ...]` whenever non-null.

`opening_status`: `unknown`, `published_open`, `confirmed_open` or `closed`. Prefer null if no evidence exists. A known status also needs `opening_for` exactly equal to `request.when`. A lookup timestamp and the time you want to dine are different facts. `table_availability` is independent from opening.

`maps_access`: `direct`, `indirect` or `unavailable`. Never mark direct based on search snippets. `direct` requires `evidence.maps_access` citing a `google_maps` source with `access: direct`. Optional `maps_place_id` (a stable identifier visible in the Maps URL, never invented) takes precedence over `maps_url` and name/address for deduplication.

## Review coverage (Google Maps first, TheFork and Tripadvisor as cross-checks)

`review_coverage` is an object keyed by `google_maps`, `thefork` or `tripadvisor`. Each entry has a `status`:

- `read`: requires a direct source of kind `google_maps` (for Google) or `review_platform` (for the others), a positive integer `read_count` and `sort` (`newest`, `most_relevant`, `lowest`, `highest`, `mixed` or `unknown`). Optional: `negative_read` (≤ `read_count`), `oldest_date` and `newest_date` (YYYY-MM-DD) of the reviews read.
- `not_listed` or `blocked`: require `sources` documenting the attempt (e.g. the search, or the page that asked for login/CAPTCHA).
- `not_checked`: no sources needed.

TheFork (scale 0–10) and Tripadvisor (0–5) entries may carry `rating` and `review_count`, only with status `read`. The Google rating and count stay in `google_rating` and `review_count`.

`review_samples` is a list of `{platform, date, rating, summary, source}`. `summary` is a paraphrase of at most 300 characters, not copied text. A platform's samples require status `read` for that platform and may not exceed its `read_count`.

For candidates not excluded by hard constraints, `check` warns when Google Maps reviews were not read directly, when recent or negative Google reviews were not inspected, when a `reviews` score lacks direct Google reading, and when the TheFork or Tripadvisor check is not recorded.

`area_match`, `cuisine_match`, `required_feature_verified`: true/false/null, with supporting evidence if known. Unknown area and cuisine are disclosed rather than asserted. If the request includes a required feature (e.g. verified grill), an unverified feature prevents inclusion in the shortlist.

## Subjective criteria

`scores` may be empty. Numerical comparison requires all six keys: `quality`, `reviews`, `value`, `fit`, `character`, `logistics`. Each is an object with `value` (1–10), `reason` and nonempty `sources`. Scores are judgments, not verified measurements. Passing validation does not justify assigning a score without actual research.

## Output and exclusions

Candidates with known mismatched area/cuisine, known closure, prices over the budget or distances over the radius are excluded. Required features must be verified. Unknown price, hours and availability are explicitly disclosed; do not present the generated candidate table as a confirmed recommendation. The final researcher must still make and justify a decision.

`report --out` and `init` refuse to overwrite an existing output. Use a new file or deliberately manage older versions yourself. The CLI never modifies its input ledger.
