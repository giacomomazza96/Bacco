# BACCO — Restaurant Scout

**Discover first. Verify next. Recommend last.**

An early open-source workflow for evidence-first restaurant research, with a working Python CLI that proposes discovery queries, audits a source ledger and generates transparent comparison reports.

**Status: early prototype (v0.1), newly published, not independently evaluated.** It does not search the web itself. No live restaurant database, Google Maps integration, booking service, LLM connection or automatic learning is bundled. See [scope and limitations](docs/method.md).

[Italiano](README.it.md) · [Agent instructions](AGENTS.md) · [Data format](docs/data-format.md)

## Quick start — Python 3.10+, no runtime dependencies

From this directory, run:

```sh
python3 skills/bacco/scripts/bacco check examples/research-demo.json
python3 skills/bacco/scripts/bacco plan examples/research-demo.json
python3 skills/bacco/scripts/bacco report examples/research-demo.json
python3 -m unittest discover -s tests -v
```

All example restaurants, evidence and URLs are fictional, clearly labeled DEMO. No network calls or paid services are involved.

To keep the module available outside its directory, optionally install it in your own virtual environment with `pip install -e .`. This optional packaging step may download build tooling; it is not necessary for the commands above.

## Use with Claude (plugin)

The repository is a Claude plugin: `.claude-plugin/plugin.json` plus the `bacco` skill in [skills/bacco/](skills/bacco/SKILL.md), which bundles its own offline CLI (`skills/bacco/scripts/bacco`, Python 3.10+, standard library only).

- **Claude app (Customize → Plugins → upload):** download the release zip, or build it with `git archive --format=zip -o bacco-plugin.zip HEAD`. GitHub's "Download ZIP" wraps everything in a `Bacco-main/` folder; if the upload rejects it, use the `git archive` zip, which has `.claude-plugin/` at the top level.
- **Claude Code:** `claude --plugin-dir /path/to/Bacco`, or open this folder and ask Claude to follow `skills/bacco/SKILL.md`.

Then ask, e.g. *"best carbonara within a 45-minute walk of X"*, or run `/bacco`. The skill sees 40+ places on Maps through compact in-page extraction, ranks them offline with its `triage` command (walk-time range, review-count shrinkage, press citations), then verifies the top 10 with dish-filtered reviews. Target: ~30k tokens per research. Requires a browser tool such as Claude in Chrome for direct Maps access; otherwise it falls back to screenshots and standard search. Research files go in `private/` under your working directory.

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
