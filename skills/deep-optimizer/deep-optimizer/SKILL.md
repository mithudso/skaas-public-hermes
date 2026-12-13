---
name: deep-optimizer
description: "Route optimization work to the right deep optimizer, or plan a resumable sweep of a folder or session. Use for 'which optimizer fits these files'."
version: "1.5.4"
author: LLMS-Explorer Contributors
license: MIT
platforms: [macos, linux]
tags: [routing, optimization]
---

> **Output rules:** Skip preamble and recaps. When delivering fixes, output diffs/edits directly. Required structured outputs (convergence tables, findings tables) are not preamble; keep them.

# deep-optimizer — convergence-loop optimizer family ROUTER

## Triggers and scope

Route mixed-artifact optimization work to the matching deep-optimizer family member, or plan a resumable folder/session sweep. TRIGGER: "which optimizer fits these files", "run deep optimizer", "sweep this folder", "optimize everything changed this session". Covers whole applications, defensive security, technical SEO, commands, code, prose, prompts, skills, agents, evals, SQL, MongoDB MQL, UI, graphics, llms files and trading strategies. SKIP: a single known artifact uses its specialist: application-deep-optimizer; security-deep-optimizer; seo-deep-optimizer; command-deep-optimizer; code-deep-optimizer; writing-expert (references/document-critique.md); prompt-deep-optimizer; skill-optimizer; agent-deep-optimizer; deep-eval-optimizer; deep-query-optimizer; deep-mongodb-mql-query-optimizer; ui-deep-optimizer; design-deep-optimizer; llms-deep-optimizer; deep-strategy-optimizer. Whole-tree skill taxonomy uses skill-tree-architect.

Use it for:

- Which optimizer should review these mixed files?
- Sweep this folder with the matching optimizers
- Optimize all files changed in this session

**Run in the active harness.** Invoke this skill by name or load its pinned guide.
Resolve helper scripts and references relative to the loaded package. A slash
alias is shorthand where the harness supports it. Use its native tools, or run
review passes sequentially when delegation is unavailable or unauthorized.
Use the active model and record any explicitly selected override. When an optional integration is missing,
record the affected check as unavailable and preserve its evidence requirements.

The optimizer family uses domain-specific multi-pass audits, verifies changes, and loops to a supported exit.

**Check the write mode.** Most members can fix editable targets in place. `prompt-deep-optimizer` reports the rewrite and writes the target only under its opt-in `--write` flag — a production prompt is usually a string embedded in source, so an unrequested write lands in the middle of a code file. Check the Writes column before assuming a run changed anything on disk.

| Sub-hub | Domain | Alias | Writes | Key gates |
|---|---|---|---|---|
| `application-deep-optimizer` | Whole-product outcomes, capabilities, end-to-end journeys, simplification, operations and automation | `/application-deep-optimizer` | editable authorized targets; report-only otherwise | 240 methods in 30 domains; impact-grounded Medium+ implementation; current no-edit sweep, running acceptance and independent review |
| `command-deep-optimizer` (when installed) | Commands, pipelines, short sequences and individual application tasks | `/command-deep-optimizer` | recommendation and bounded verification | equivalent results and effects, evidence on the named target |
| `code-deep-optimizer` | Source files & repos (any language/framework) | `/code-deep-optimizer` | in place | build/lint/tests verify gate; 18 passes |
| `ddo` | Improve an editable spec, RFC, runbook or KB | `/ddo` | fixes in place by default | invokes document-critique, verifies edits and runs the convergence loop |
| `document-critique` | Findings-only prose review | load by skill ID | report only | one diagnostic pass set with grounded findings and edit proposals |
| `prompt-deep-optimizer` | Production prompts shipped in code | `/prompt-deep-optimizer` | **report only; `--write` opt-in** | 16 passes; injection guard; algorithm pick; `pdo_tools.py selfcheck` executed gate; evidence grading (EXECUTED/ISOLATED/SIMULATED) |
| `skill-optimizer` | `SKILL.md` files | `/skill-optimizer` | in place | 16 passes A–P; Pass H trigger eval; registry sync |
| `agent-deep-optimizer` | Agent definitions and delegation contracts (plugin-owned agents read-only) | `/agent-deep-optimizer` | in place | 16 passes A–P; `ado_tools.py schema` deterministic gate; 10+10 delegation eval; optional native load check and routing verification |
| `deep-eval-optimizer` | Skill evaluation suites | `deep-eval-optimizer` | in place | 12-pass evaluation audit and optional measured execution |
| `deep-query-optimizer` | SQL queries (Postgres/MySQL/SQLite/SQL Server) | `/deep-query-optimizer` | in place | EXPLAIN/EXPLAIN ANALYZE verify; index DDL |
| `deep-mongodb-mql-query-optimizer` | MongoDB MQL finds, aggregation pipelines and write filters | `deep-mongodb-mql-query-optimizer` | in place; `--read-only` reports | result-equivalence check; explain-based verify when authorized; index recommendations |
| `design-deep-optimizer` | Graphic/brand & UI/UX screens | `/design-deep-optimizer` | in place | 11-pass critique; WCAG verify; code-backed fixes |
| `ui-deep-optimizer` | Existing interface visual design, workflows and interaction | `/ui-deep-optimizer` | editable targets; report-only otherwise | 70 methods; immediate Medium+ repairs per pass; fresh rendering and complete no-edit sweep |
| `security-deep-optimizer` | Defensive security of codebases and deployed websites, identity, access and operations | `/security-deep-optimizer` | editable authorized source or passive report | Frozen source/deployment scope, separate evidence layers, current no-edit sweep and independent review |
| `seo-deep-optimizer` | Organic search eligibility, discovery, presentation, content and measurement | `/seo-deep-optimizer` | editable authorized targets; report-only otherwise | One method per pass, immediate Medium+ repairs, current no-edit sweep and independent evidence |
| `deep-strategy-optimizer` | Trading strategies, indicators, their cards & backtests | `deep-strategy-optimizer` | in place | 310 passes, one per evaluation method, in 10 families (adds optimization levers); strategy/indicator applicability filter; project test + figure-verification gate; opt-in held-out promotion |
| `llms-deep-optimizer` | `llms.txt` / `llms-full.txt` / `llms-facts.txt` / family indexes; topical llms files from fact pools | `/llms-txt-tooling llms-deep-optimizer` | in place | 20 passes P0–P19; `llms_lint.py` deterministic gate; FTS5 keyword + vector + agent-usability probes |

## Routing

Identify the artifact type and route. Record the selected member's release; use its actual pass catalog for coverage counts. Resolve resources from that member’s package or folded guide. Load the member directly and forward the arguments when the alias is unavailable.

- **Whole application as a product** ("what should this app add/remove", end-to-end value, capability gaps, operating process or automation) → `application-deep-optimizer`. This takes precedence over code/UI routing when the user requests holistic application improvement. Narrow code, repo setup and interface requests retain their specialists.
- **Codebase or website defensive security** (end-to-end security, authentication, authorization, sessions, or tenant isolation) → `security-deep-optimizer`. Keep shared identity, source, deployment and policy boundaries together across files. A narrow control question can use its focused reviewer.
- **Site organic search** (technical SEO, discovery, search presentation, content and measurement) → `seo-deep-optimizer`. Route an across-site HTML/CMS/configuration audit here when the explicit goal is search. Keep whole-site scope intact instead of dispatching each file independently.
- **One command, pipeline, short sequence or specific application operation** → `command-deep-optimizer` when installed. Use the domain specialist for diagnosis and `ui-deep-optimizer` for changes to controls or user journeys.
- **Code (`.js`, `.ts`, `.py`, `.go`, `.rs`, `.java`, any source file or repo)** → `code-deep-optimizer`
- **Prose document (spec, RFC, README, runbook, KB article, weekly update)** → ddo for repairs or convergence. For an explicit findings-only review, invoke `document-critique` directly.
- **Production prompt (system prompt, agent instruction block, tool template in codebase)** → `prompt-deep-optimizer`
- **Skill file (`SKILL.md`)** → `skill-optimizer`
- **Subagent definition** (a Markdown agent definition, a Codex TOML custom agent, or another native agent manifest) → `agent-deep-optimizer`. Review its instructions and the target harness’s grants and precedence together.
- **Skill evaluation suite** → `deep-eval-optimizer`; if folded, load `misc-catch-all/references/deep-eval-optimizer/deep-eval-optimizer.md`.
- **SQL query** → `deep-query-optimizer`
- **llms file (`llms.txt`, `llms-full.txt`, `llms-small.txt`, `llms-facts.txt`, a `<stem>.llms/` export dir, a family index) or "build an llms file for <topic>"** → `llms-deep-optimizer`; if folded, load `llms-txt-tooling/references/llms-deep-optimizer/llms-deep-optimizer.md`. Route here for links/descriptions/facts/serving of the file itself; a `SKILL.md` about a site still goes to `skill-optimizer`. *Building* a concept pack (everything about X across docsets) is `llms-concept-abstractor` (`/llms-txt-tooling llms-concept-abstractor`), which hands the result here with `--ldo`.
- **MongoDB MQL / aggregation pipeline** → `deep-mongodb-mql-query-optimizer`; if folded, load `mongodb-expert/references/deep-mongodb-mql-query-optimizer/deep-mongodb-mql-query-optimizer.md`.
- **Existing UI/UX interface, workflow, screen, or HTML/CSS** → `ui-deep-optimizer`. Graphic/brand assets and asset-only visual critiques → `design-deep-optimizer`.
- **Trading strategy, indicator or scorecard, strategy card, or the backtest/research that measured it** → `deep-strategy-optimizer`; if folded, load `misc-catch-all/references/deep-strategy-optimizer/deep-strategy-optimizer.md`. Route here for "is this number real" or "is this signal real" (lookahead, cost path, overfitting, evidence floor, hit rate vs base rate); route to `code-deep-optimizer` for the same file's code health. Educational market questions go to `trading-and-investing`, not here.

## Sweep mode: `--sweep <folder|session>`

For "run X on every file in this folder" and "run the optimizers on everything created this
session". The router enumerates, routes each file to its member, and keeps a resumable ledger;
the members still own their own loops. Engine: `scripts/sweep.py` (stdlib; `--help` for usage).

1. **Plan.** Resolve the packaged `scripts/sweep.py` from the installed or release-pinned skill. For a folder, run `python3 <helper> plan --folder <DIR>`. For a Git session run `python3 <helper> plan --session` inside its checkout. Session scope includes the dirty tree and branch commits; `--base REF` or `--since TIME` sets the commit scope. Record the printed ledger path for every subsequent command. Quote every path in the shell (`<helper>`, `<DIR>`, `<LEDGER>`, `<path>`): any of them can contain a space. A folder uses `<DIR>/.sweep/ledger.json`, a session uses `<git root>/.sweep/session.json`. Show the counts, including skipped files and their reasons. Use `--map .ext=member` for an explicit route override, or `--prose findings` for findings-only prose while keeping specialized Markdown routes.
2. **Dispatch.** Run `python3 <helper> next --ledger <LEDGER> --n 4`. Each claim includes its relative path, member, invocation and claim ID. Resolve paths against the ledger's root. Dispatch the claimed members within the caller's concurrency and delegation limits. Batch code rows into one scoped code review when they share a repository. Serialize ledger commands; only the member work runs concurrently.
3. **Record.** For a completed member run, record the SHA-1 git blob hash of the final bytes when its gates pass (`git hash-object --no-filters -- "<absolute-file>"`; without `--no-filters` git applies end-of-line and clean filters, and `done` rejects the hash). Run `python3 <helper> done --ledger <LEDGER> <path> --claim <CLAIM> --status done --verified-sha <RESULT_SHA> --findings N --note "<member status>"`. A content mismatch leaves the row open. Record blocked or incomplete work with `--status failed` and its outstanding gate in `--note`.
4. **Resume.** Run `python3 <helper> status --ledger <LEDGER>`. After confirming that prior workers have stopped, `reset --ledger <LEDGER>` releases interrupted claims. Re-run `plan` with the original scope, mapping and prose mode. Completed rows survive when both the verified result hash and route still match. Changed contents or a new route require another review. A failed row stays visible until an explicit `retry --ledger <LEDGER> <path>`; acquire a fresh claim with `next` before dispatch. Report its original failure first.
5. **Report.** Give final status counts, open paths and each member's outcome. The member owns its convergence loop. An ambiguous implicit ledger requires an explicit folder, session or ledger selector.

Routing in the plan: `SKILL.md` -> `/skill-optimizer`; `agents/*.md` or `.codex/agents/*.toml` -> `/agent-deep-optimizer`; `*.sql` -> `/deep-query-optimizer`; `llms*.txt`
or `*.llms/` -> `/llms-txt-tooling llms-deep-optimizer`; `prompts/` or `*.prompt*` -> `/prompt-deep-optimizer`; `strategy_cards/*.md` -> `deep-strategy-optimizer`;
`evals/evals.json` or `evals/trigger-eval.json` -> `deep-eval-optimizer`; images -> `/design-deep-optimizer`; `.html`, `.css` -> `/ui-deep-optimizer`; source code -> `/code-deep-optimizer`; other
editable prose (`.md`, `.txt`, `.rst`) -> `/ddo`; `.docx` and `.pdf`, or any prose under `--prose findings`, -> `document-critique` (findings only).

A plan never picks `application-deep-optimizer`, `security-deep-optimizer`, `seo-deep-optimizer`, `command-deep-optimizer` or `deep-mongodb-mql-query-optimizer` by file type. The first four take a whole product, site or task, and MQL has no file extension of its own. Run them on the target directly, or send a file type to one with `--map .ext=member` (the plan accepts any member named in the table).

A plan lists regular files only. A symlink, named pipe, socket or device is not planned: a link can lead outside the folder, and reading a pipe blocks. The plan prints how many it passed over. `--base REF` must name a commit; `--base` and `--since` do not combine.

## Cross-hub map

| Hub | Owns |
|---|---|
| `deep-optimizer` | This router — all optimizer siblings |
| `mongodb-expert` | `deep-mongodb-mql-query-optimizer` (MQL/aggregation optimizer) |
| `software-engineering-patterns` | `a one-shot code review` (one-shot diff review, not a convergence loop) |
| `skill-tree-architect` | Whole-tree taxonomy rebalance (not a per-artifact optimizer) |
| `agent-asset-parity-auditor` (agent) | Roster-wide missing / ignored / stale-copy agent audit (not a per-artifact optimizer) |

## Outside this pack

This guide names skills and tools that this pack does not ship. Each one is optional. When it is not installed, do that part of the work yourself with the tools you have, or tell the person that it is out of scope. Do not stop because it is missing.

- Skills: `agent-asset-parity-auditor`, `deep-eval-optimizer`, `deep-mongodb-mql-query-optimizer`, `deep-strategy-optimizer`, `misc-catch-all`, `mongodb-expert`, `skill-tree-architect`, `software-engineering-patterns`, `trading-and-investing`, `writing-expert`.
