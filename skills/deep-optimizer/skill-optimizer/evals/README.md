# Scoped evaluation inputs

`trigger-corpus.jsonl` is this repository source's authoritative publication-safe
query and verdict history. `trigger-eval.json` is a disposable projection.
Original global history stays in the private run snapshot. Predictions are not
measured activation or held-out promotion.

From a clean checkout, run `python3 ${HERMES_SKILL_DIR}/evals/project_triggers.py` to
regenerate the projection. Add `--check` to verify parity without writing.
Exit 0 means the projection was written or matches, 1 means `--check` found it
stale, and 2 means the corpus is missing or a row is invalid.

The corpus must be tracked for those commands to work. This repository tracks it
through the `.gitignore` exception `!**/evals/trigger-corpus.jsonl`, which overrides
its `*.jsonl` rule, so a plain `git add` stages it. A repository that ignores
`*.jsonl` without that exception drops it silently: add the exception (or
`git add -f evals/trigger-corpus.jsonl`) and confirm with
`git ls-files evals/trigger-corpus.jsonl`. Rows marked
`selected_for_standard: true` form the standard 10/10 audit; unmarked rows are
recorded history that the projection leaves out while ten marked rows exist per class.

The helper replays the last record for each query and honors retirement. It
selects 10 positive and 10 negative queries without deleting source history.
Within each class it prefers the newest rows marked `selected_for_standard: true`,
then fills from the newest unmarked rows. Rows with `selected_for_standard: false` are ineligible.
The projection keeps the selected rows in latest-record source order. Fewer than
10 eligible queries in either class produces an explicit error.

Append or retire source rows before regenerating; do not edit the projection as
input. The functional file uses `{ "skill_name": "...", "evals": [...] }`.
Its author `expected_output` fields must be withheld from independent reviewers.

## Fixture skills

The skills under `fixtures/` are inputs of the cases in `evals.json`, not skills to use.
Each one is stored as `SKILL.fixture.md` instead of `SKILL.md`, and the cases name that file.
A service that finds skills by their entry file, such as a SKaaS repository that serves this
pack from GitHub, would take a nested `SKILL.md` for a skill of its own and publish it.
