# Resources and tooling — what supports the `llms-deep-optimizer` guide

<!-- llms-deep-optimizer · references/resources-and-tooling.md · 2026-08-30 -->

Everything the passes call, read or cite, with what each is for. The passes run on the bundled `scripts/llms_lint.py`,
direct file reads and ordinary search tools. Generator, indexer and server tools that other guides name are optional
and live outside this package; when one is absent, report the affected check as unavailable.

**Contents**
1. Bundled scripts
2. Source files and stores
3. Knowledge references (skills)
4. External links
5. Sibling skills and where to defer

## 1. Bundled scripts

Resolve the packaged v3 linter and its companion Python modules from this release. For the folded install, use the scripts directory beside this spoke’s references directory. Record any unavailable optional check.

| Script | Command shapes | Role |
|---|---|---|
| `scripts/llms_lint.py` | `detect F` · `check F [--kind K] [--check-links] [--fix] [--json]` · `full F` · `facts F [--mirror M]` · `hygiene F --fix` | every deterministic pass (P0 P1 P2 P3-det P5 P6 P7 P9-det P14 P16); `check --json` findings `{pass, attr, severity, line, msg, fixable}` (plus `fixed` after `--fix`), per-pass subcommands `{pass, severity, code, message, line, fixable}`; `--fix` applies only H1, I5, N4, C3 and C1; `check` exits 1 on an unfixed High; the per-pass subcommands exit 0 whatever they find, so read their JSON; `python3 -B -m unittest discover -s scripts` runs its tests from this package's directory |
| `scripts/llms_acquire.py` | module API only, no CLI: `split_llms_full(text)` · `strip_index_blockquote(text)` | grammar parsing (P0 P6) in this package |
| `shared/convergence_check.py` | iteration N vs N−1 | the family's edit-distance/cycling detector — never estimate by hand |

`firecrawl` / `exa` (when connected): fresh page fetch for a dead link before declaring it
BLOCKED; the agent's own web tool is the zero-credit fallback.

## 2. Source files and stores

| Path | What |
|---|---|
| `<mirror-dir>/<stem>.md` | banner mirror (`====/URL:/====` blocks) — the internal canonical page format |
| `<mirror-dir>/<stem>.llms/{llms.txt,llms-full.txt,llms-small.txt,llms-facts.txt,manifest.json}` | an export (target of most runs) |
| `<mirror-dir>/<stem>.refine/` (`clean/`, `reference/`, `units.jsonl`) | refine intermediates; `units.jsonl` is the facts source of truth |
| `references/shared/convergence-and-severity.md` | the family contract (severity, exits, guardrails, telemetry) |
| `$OPTIMIZER_STATE_DIR/evals/llms/<key>.eval.jsonl` | persisted P12 questions + verdicts |
| `$OPTIMIZER_STATE_DIR/backups/<key>-<ts>/` | pre-write snapshots + `run-stub.jsonl` checkpoint |
| `$OPTIMIZER_STATE_DIR/optimizer-telemetry.jsonl` | one row per run (family schema; `kind` = `llms`) |

## 3. Knowledge references (skills)

`document-formats` hub, `references/`:
- `llms-txt.md` — spec v2, grammars, discovery headers, consumers, known gaps.
- `llms-txt-generation-tooling.md` — generator catalogue; why extractive descriptions win.
- `llms-txt-ecosystem-evidence.md` — adoption + log evidence; the 50k-token ceiling; the 42% steering figure.
- `llms-txt-recreation-and-aggregation.md` — acquisition ladder, lenient parsing, family pattern, rights.

Also: `concept-family-explorer` (map a family before building its file), `deep-research` (its `references/deep-research-methods.md`:
source grading when a fact pool is being assembled), `document-critique` (blockquote prose only).

## 4. External links

- Spec: https://llmstxt.org (v2, 2026-08-10) · https://github.com/AnswerDotAI/llms-txt
- Live exemplars: https://developers.cloudflare.com/llms.txt (family shape) · https://docs.anthropic.com/llms.txt · https://code.claude.com/docs/llms.txt
- Validators: `llms-txt-validator` (npm), `llmstxt-validator` (pypi) — strict rules folded into P1 as `validator-only` Lows
- Directories: https://llmstxt.site (counts column) · https://directory.llmstxt.cloud
- Evidence: Ahrefs llms.txt log study (May 2026); Google Search Central on llms.txt; Lighthouse agentic audit
- Method: https://www.llms-text.com/blog/how-to-create-llms-txt · https://gitdoc.ai/blog/llms-txt-ai-readable-documentation

## 5. Sibling skills and where to defer

| Situation | Defer to |
|---|---|
| The target is a SKILL.md or a folded hub spoke | `skill-optimizer` (`/skill-optimizer`) |
| The target is a prompt inside the generator (`units`, polish) | `prompt-deep-optimizer` (`/prompt-deep-optimizer`) |
| The target is a prose document (design doc, spoke reference) | `ddo` (Document Deep Optimizer, `/ddo`) |
| A page has moved / needs re-crawl | fetch it again with the agent's web tool |
| Family membership is unknown | `concept-family-explorer`, then `dr` for gaps |
| Facts are stale at the concept level | `dr --refresh <concept>` |
| The fact pool needs source grading before it becomes a file | `deep-research` (`references/deep-research-methods.md`) |
