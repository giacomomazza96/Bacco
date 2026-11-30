# Contributing

Please describe the research problem, propose a small change and use synthetic data in examples and tests. Do not submit user preferences, visit records, copied reviews/photos, credentials or copyrighted datasets without permission.

Run `python3 -m unittest discover -s tests -v` and the demo CLI commands (`python3 skills/bacco/scripts/bacco check examples/research-demo.json`) before submitting changes. If you change the plugin layout, also run `claude plugin validate .`. Tests should protect unknown-data handling, evidence attribution, hard constraints and honest reporting. A schema check cannot certify restaurant quality or web-source accuracy.

Useful future work: provider interfaces, better source staleness handling, evidence-grounded explanations, privacy-preserving feedback and tests of missed-candidate discovery. These features are proposals, not implemented capabilities.
