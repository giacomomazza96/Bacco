# BACCO — Restaurant Scout

[![test](https://github.com/giacomomazza96/Bacco/actions/workflows/test.yml/badge.svg)](https://github.com/giacomomazza96/Bacco/actions/workflows/test.yml) · [Italiano](README.it.md)

**Discover first. Verify next. Recommend last.**

A Claude plugin that answers questions like *"the best carbonara within a 45-minute walk of X"* the way a careful food researcher would: it looks at 40+ places on Google Maps, ranks them offline, reads the dish-specific reviews of the top 10, cross-checks expert press and Tripadvisor/TheFork, and recommends one place plus 2–3 alternatives — with sources and honest gaps. 100% free tools, ~30k tokens per research.

## Install

**Claude Code (marketplace):**

```
/plugin marketplace add giacomomazza96/Bacco
/plugin install bacco@bacco
```

**Claude app (Customize → Plugins → upload):** download `bacco-plugin.zip` from the [latest release](https://github.com/giacomomazza96/Bacco/releases/latest) and upload it. Do not use GitHub's "Download ZIP": it nests everything in a `Bacco-main/` folder and the upload rejects it.

**From a clone:** `claude --plugin-dir /path/to/Bacco`.

Then ask for a dish and a place, or run `/bacco`. Direct Google Maps reading needs a browser tool (Claude in Chrome or the desktop app's built-in browser); without one, BACCO falls back to your screenshots and standard search. Research files go in `private/` under your working directory.

## How it works

1. **Wide discovery** — 3–4 Maps searches with compact in-page extraction ([scripts/bacco.js](skills/bacco/scripts/bacco.js)) until ≥40 places in range.
2. **Offline triage** — the bundled CLI ranks rows by estimated walk time and review-count-adjusted rating, boosting press-cited places.
3. **Narrow verification** — dish-filtered recent and lowest-rated reviews for the top 10, walking time and Tripadvisor for the final 3, official menu price for the winner.
4. **Ledger check** — every fact cites a source; the CLI rejects unsourced ratings, invented availability and unsupported scores before the report.

Read-only throughout: it never books, logs in, accepts cookies or posts.

## CLI quick start — Python 3.10+, no dependencies

```sh
python3 skills/bacco/scripts/bacco check examples/research-demo.json
python3 skills/bacco/scripts/bacco plan examples/research-demo.json
python3 skills/bacco/scripts/bacco report examples/research-demo.json
python3 -m unittest discover -s tests -v
```

All example restaurants, evidence and URLs are fictional and labeled DEMO. Optionally `pip install -e .` for a `bacco` command.

**Status: early prototype (v0.2), not independently evaluated.** The CLI itself makes no network calls; browsing is done by the agent's own tools. No Google Maps API, booking service, LLM connection or automatic learning is bundled. See [scope and limitations](docs/method.md) · [Agent instructions](AGENTS.md) · [Data format](docs/data-format.md).

## Use with any AI agent

1. Open this folder in Claude Code or another agent that reads `AGENTS.md`.
2. Provide the dining request and privately supply only the preferences you want to use.
3. Provide authorized web tools separately. The agent should follow `AGENTS.md`, record sources and disclose unavailable access.
4. Keep real research under a private ignored directory, e.g. `private/`. Use `python3 skills/bacco/scripts/bacco init private-research.json` to create a blank ledger, then complete it following the data-format guide.
5. Validate the ledger, produce a report, inspect source links and make a final recommendation. No action is taken on restaurants or booking sites.

The model, browsing tools and their costs are separate from this project. Without tools or supplied evidence, BACCO must not claim current ratings, menus, prices, opening or availability.

## What is implemented

- A documented two-stage discovery/shortlist research method.
- Claude Code and generic agent instructions.
- An executable local CLI: `init`, `plan`, `check`, `report`, `triage`.
- Claim/source reference checks, timezone-aware timestamps, unknown-data handling and transparent subjective scoring.
- Hard constraints, duplicate warnings/errors, Maps access disclosure, and a synthetic test suite.
- Zero-cost browser research protocol: Google Maps first, TheFork and Tripadvisor cross-checks, with per-platform review coverage and paraphrased review samples checked by the CLI ([protocol](docs/browser-research.md)).

The CLI's provenance checks inspect references and declared data, not source truth. It cannot prevent an agent from fabricating a source or assigning a poor score. Its output is a research aid, not proof that a venue is open or a table is available.

## Public/private boundary

Do not commit personal profiles, precise private whereabouts, dietary/health information, visit feedback, restaurant research exports, API keys or account data. The ignore file is an aid, not a complete privacy guarantee: review every file before publication. Only synthetic examples are included here.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). The repository has no verified users, downloads or ecosystem impact to report at this stage. Do not claim adoption or affiliation with Anthropic, Google or any restaurant platform.

MIT license. This project does not grant rights to third-party reviews, photos, menus or platform data.
