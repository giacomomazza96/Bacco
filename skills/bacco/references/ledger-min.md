# Minimal ledger (full spec: docs/data-format.md in the BACCO repo)

```json
{
  "schema_version": 1, "demo": false,
  "request": {"area": "...", "cuisines": ["<dish>"], "when": "<ISO+tz>", "budget_eur": null, "radius_km": null},
  "discovery": {"queries_run": ["Google Maps: ..."], "microzones_checked": ["..."], "limitations": ["..."]},
  "sources": [{"id": "maps-x", "url": "https://...", "kind": "google_maps", "access": "direct", "method": "browser", "checked_at": "<ISO+tz>"}],
  "restaurants": [{
    "id": "x", "name": "...", "maps_url": "...", "maps_place_id": "0x..:0x..", "maps_access": "direct",
    "address": "...", "google_rating": 4.3, "review_count": 1234, "distance_km": 2.6,
    "price_eur": null, "opening_status": null, "area_match": true, "cuisine_match": true,
    "notes": "walk minutes, dish price + menu date, expert mentions, other-platform ratings",
    "evidence": {"maps_access": ["maps-x"], "google_rating": ["maps-x"], "review_count": ["maps-x"], "address": ["maps-x"], "distance_km": ["dir-x"], "area_match": ["dir-x"], "cuisine_match": ["menu-x"]},
    "review_coverage": {
      "google_maps": {"status": "read", "sort": "mixed", "read_count": 20, "negative_read": 10, "sources": ["maps-x"]},
      "thefork": {"status": "not_listed", "sources": ["thefork-search"]},
      "tripadvisor": {"status": "blocked", "sources": ["ta-x"]}
    },
    "review_samples": [{"platform": "google_maps", "date": null, "rating": null, "summary": "paraphrase ≤300 chars", "source": "maps-x"}],
    "scores": {}
  }]
}
```

Gotchas the CLI enforces:
- `kind` ∈ google_maps, official, menu, review_platform, press, community. `web_search` sources must be `indirect`.
- `maps_access: direct` needs `evidence.maps_access` → a direct google_maps source.
- `review_coverage.*.status: read` needs a direct source of the right kind (`review_platform` for TheFork/Tripadvisor) and `read_count ≥ 1`. Ratings for TheFork/Tripadvisor only with `read`; otherwise put them in `notes`.
- `opening_status` non-null requires `opening_for == request.when`. If the user gave no time, keep it null.
- `checked_at` must not be in the future: take it from `date`.
