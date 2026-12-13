# Scoped evaluation inputs

`trigger-corpus.jsonl` is this source bundle's authoritative publication-safe
query and verdict history. `trigger-eval.json` is a disposable projection. Full
prior global history stays in the enclosing run's private evidence store.
`trigger-regression.json` is a separate hand-kept regression set; it is not
projected from the corpus. Predictions are not measured activation or held-out
promotion.

From this `evals/` directory, run `python3 project_triggers.py` to regenerate
the disposable projection. Add `--check` to verify parity without writing. The
helper needs no private files. Never edit `trigger-eval.json` as input.
Exit 0 means the projection was written or matches, 1 means `--check` found it
stale, and 2 means the corpus is missing or a row is invalid.

The helper replays the last record for each query and honors retirement. It
selects 10 positive and 10 negative queries without deleting source history.
Within each class it prefers the newest rows marked `selected_for_standard: true`,
then fills from the newest unmarked rows. Rows with `selected_for_standard: false` are ineligible.
The projection keeps the selected rows in latest-record source order. Fewer than
10 eligible queries in either class produces an explicit error.

`evals.json` contains realistic functional cases. Deterministic source checks and
isolated helper regressions do not establish successful live workflow behavior.
Structural and negative assertions require an independent prediction or an actual
isolated case run. Withhold author `expected_output` fields from independent judges.

`fixtures/config-drift-auditor.md` is a deliberately defective Claude Markdown
agent, and `fixtures/release-notes-writer.toml` is a Codex TOML agent with a broad
grant. Both are inputs to the functional evals: do not repair them. Neither sits
under an agents root, so neither registers as an agent.
