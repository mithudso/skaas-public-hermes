# Skill-optimizer analytical passes (A–P)

Extracted from `SKILL.md` (the skill body kept a concise Pass index + this pointer to stay under the Pass J ~10k-token budget). This file is the authoritative definition of the 16 analytical passes, the dispatch rules, and the Hub-and-spoke awareness rules that govern Passes I, N, and O. The Step 3 dispatch reads it to build each subagent bundle; the frozen-pass-definitions rule (SKILL.md "Meta-optimization note") applies to this file too when the target is skill-optimizer itself.

## Dispatch rules

- **Agent-type selection.** Inspect the available-agents list; prefer `general-purpose` or `Explore` for read-only analytical work, or a domain reviewer (`code-reviewer`, `security-reviewer`) when relevant.
- **Subagent budget.** Each subagent receives only its bundle's passes; one tool-call round-trip per bundle per iteration.
- **N/A handling.** An error or empty result records an N/A row, with no mid-iteration retry; an N/A bundle blocks the clean ("no Medium+ findings") exit until that bundle is re-run.
- **Sequential fallback.** Two consecutive failures for the same bundle ⇒ run that bundle's passes sequentially in the main context. No nested dispatch, ever.

#### Pass A — Correctness

Internal contradictions and external reference errors:

- Rules that contradict each other within the same file
- Examples that don't follow the stated rules
- Tool, MCP, or skill names that don't exist (verify against the skills, agents and tools your harness lists, such as the current `available-skills` reminder; a name that none of them lists is dead)
- Wrong file paths
- Broken cross-references to other skills or prompts
- Logic that would cause infinite loops (e.g., "always include X" + "never include X")
- Steps that reference undefined terms or variables
- **Family freshness check**: when the target is one of the four convergence-contract family skills (prompt-deep-optimizer, skill-optimizer, ddo/document-critique, prompt-helper-optimizer), read the dated verification stamps (a `verified-as-of` line or a `Historical mapping-table check` note) of the shared references it cites (`references/shared/convergence-and-severity.md`; `prompt-helper-optimizer/references/prompt-optimization-algorithms.md`). A stamp older than 90 days is a **Medium** finding ("volatile claims unverified for N days"), resolvable in-loop by emitting a BLOCKED/operator-action row ("operator: re-verify via deep-research"); a stale stamp never forces a re-research detour inside the convergence loop, and a stamp is never updated without actually re-verifying the stamped section's claims.

#### Pass B — Inconsistency check

- Scope claimed in the introduction that the instructions don't actually cover
- Keywords in the manifest that don't match the skill's actual purpose
- A rule in one section that contradicts a rule in another section that isn't already a Pass A contradiction (subtle priority conflicts, ordering mismatches)
- Section labels that don't match their content (e.g., "Quick Rules" containing 30 items)

#### Pass C — Formatting

- Heading hierarchy (no H4 under H2 without an H3)
- Bullet consistency (mixed `*` and `-` markers, mixed `1.` and `-` markers in the same list)
- Table alignment and completeness (no empty cells, consistent column count)
- Missing blank lines before headings (deterministic character-level whitespace hygiene, covering trailing whitespace, stray blank lines, tabs, and non-printing characters, is **Pass L**)
- Code blocks that should use backtick fencing
- YAML frontmatter syntax (parseable, no tabs, no unquoted strings starting with `:`)

#### Pass D — Clarity

- Vague qualifiers without criteria ("often", "sometimes", "as appropriate", "where relevant"): replace with a decision rule
- Instructions with no example that need one (any non-trivial procedural step must include either a concrete example or a link to one in `references/`)
- Jargon introduced without definition
- Sections that repeat the same point in slightly different words

#### Pass E — Optimization

- Rules that could be expressed as a table instead of a paragraph
- Long prose sections that could be shortened without losing meaning
- Sections in a suboptimal order ("when not to use" buried at the bottom; "process" before "invocation")
- Redundant steps that could be merged

#### Pass F — Feature gap

- Common use cases not covered by current instructions
- Edge cases mentioned but not handled
- Missing "when not to use" / pass-through criteria
- Missing output format guidance when the deliverable shape matters
- Missing context-awareness rules (checking what's already established before adding sections)
- **Evals are part of every run** (`references/eval-gate.md`). Missing evals are a **Medium** finding here, fixed in Step 5, and the run cannot exit clean without eval results (`EVALS-MISSING`).
- **Missing or deficient evals:** Skill lacks an `evals/` directory or functional test cases in `evals/evals.json` (missing realistic task prompts, expected outputs, or verifiable assertions). Flag as a **Medium** finding with drafted appropriate evals tailored to the skill's domain and workflows.

#### Pass G — Frontmatter / manifest audit

For Markdown skills, this audits the YAML frontmatter at the top of `SKILL.md`. For manifest-based skills, this audits `manifest.yaml`. Either way, check:

- **Description quality.** Flat, dry descriptions under-trigger. A good description starts with what the skill does, lists concrete triggers (`TRIGGER:` clause), and explicit non-triggers (`SKIP:` clause). Compare against the `description` field on up to 5 sister skills found with `rg` over the skill roots and flag if the target's is notably weaker.
- **`whenToUse` array specificity.** Vague entries ("MongoDB tasks") reduce match precision. Each entry should be a concrete user phrasing.
- **Tag duplication across the registry.** Search the skill roots with `rg` for each tag; if ≥ 2 other skills share ≥ 3 of the target's tags, flag a collision (handled in Pass I; link the finding there).
- **Category correctness.** `mongodb`, `developer`, `custom`, `meta` are the canonical categories.
- **Version + updated date.** Both should bump when content changes.
- **`related_skills`.** Should list peer skills the caller would want as context (don't leave empty when peers exist).
- **`whenNotToUse` / SKIP clauses.** Mature skills have these. Their absence is a Medium finding.
- **Wrapper drift.** For each owned native alias wrapper that invokes the target (located in Step 1), compare its `description` against the skill's lead clause and the current registry backend, its argument hint against `references/flags-and-statuses.md` (a hinted flag that does not exist is **High**; a catalog flag missing from a hint that presents itself as complete is Medium), its `model`/`effort` keys against the skill's, and any step summary against the `## Process` pipeline line. Drift is **Medium**; a wrapper naming a retired backend (for example a step that syncs to a registry that no longer exists) is **High**. The wrapper belongs to the target's write set (Step 5), not to Pass O.

#### Pass H — Trigger-accuracy eval

Measure whether the description actually fires correctly. This is the single most impactful pass because mis-triggering is the dominant skill failure mode.

1. **Replay the source corpus first.** Resolve its ownership and path with `corpus-scope.md`. Replay applicable existing queries before adding a fresh 10-positive/10-negative audit set. Append query verdicts with description SHA-256, skill version and evaluation level. Preserve history and retire scope-invalid queries with a dated reason. Derive `<target>/evals/trigger-eval.json` from these source rows; never read that disposable projection as the input corpus. A repository run preserves user-level corpora without writing to them.
2. Generate the 20 realistic queries (one-line user phrasings, not abstract task descriptions). This ≈20-query shape with near-miss negatives matches the official agentskills.io eval methodology; apply its 60/40 train/validation split when iterating a description more than once, to prevent description overfitting:
   - 10 **should-trigger**: varied phrasings of the skill's intent, including casual, terse, and uncommon wordings
   - 10 **should-not-trigger**: near-miss adjacent queries that share keywords but actually need a different skill (e.g., for `mongodb-encryption`: "encrypt a SQLite database" or "set up TLS on my Atlas cluster")
3. **Inner iterations (predict).** Under `--read-only`, every iteration uses predictions: do not persist verdicts, project eval files, move installed skills, or invoke a harness that creates command stubs. Write-mode rules below do not override this gate. For each query, predict (using only the description + frontmatter) whether the skill would trigger. The prediction model is: "given this description, would the target harness include this skill in a recommendation set?" Report honestly that these verdicts are same-model trigger predictions, not harness-observed activations; the fixed replayed corpus makes before/after comparable, not objective.
4. **Final iteration (or `--eval=measured`; not under `--max-iter=1 --no-sync` without `--eval=measured`): measure** with the target harness’s native activation evidence:
   1. Use a scratch project with the final candidate, its complete resources,
      and the projected corpus. Pin its guide hash. Isolate same-name copies using
      the target harness’s project or test profile. Keep live installations intact.
   2. Use the target runtime’s native trigger runner or an equivalent observed
      selection harness. Record the runtime, model, command or mechanism, candidate
      hash, query IDs, raw outcomes and errors. Count only observed activations.
      A manually loaded skill or an exact-name registry hit cannot establish the
      natural-language trigger rate.
   3. Run up to three trials per query within the budget. A query counts as
      triggering when at least half its successful trials activate that exact
      candidate. If isolation, runtime, authentication, or positive control fails,
      record measurement unavailable. Treat partial and failed trials separately
      from misses. Fall back to labeled predictions and withhold a measured verdict.
5. Compute the exit-gate numbers over the replayed + fresh set: trigger rate on the 10 positives (target ≥ 9/10) and false-positive rate on the 10 negatives (target ≤ 1/10). Label the result `eval: measured` or `eval: predicted (<reason>)` in the Step 8 trigger-eval table — never conflate the two.
6. If either threshold misses, file a Medium finding against the description with a recommended rewrite (High when the miss is 20 percentage points or more, per the Step 4 table). A measured miss is a standing Pass M finding; re-measure only after a description rewrite and within `--max-iter` (no unbounded measured reruns). Rewrite grounding: directive phrasing ("Use this skill when…") measured 100% activation vs 77% for passive descriptions; explicit anti-triggers are the highest-impact false-positive cut. Ceiling: prose alone cannot fix under-triggering on conversational prompts lacking domain anchors (~44–56% measured miss rate) — when the eval still misses ≥ 9/10 after a strong rewrite, recommend a supported routing hook or moving genuinely always-on content into the target’s project instructions rather than further description churn.

Pass H is bundle B3, run independently when a fresh reviewer is available and authorized, or inline with its evidence limits.

#### Pass I — Cross-skill collision

A skill that triggers when a peer should fire (or vice versa) is broken even if its internal text is perfect.

0. Start from the Step 1.7 collider list (`references/index-discovery.md`): file-search hits are leads; confirm each with Read before it becomes a finding.
1. Extract the target's top 10 trigger keywords from its description + `whenToUse` + `triggers`.
2. For each, run `rg -l` over the skill roots and count the matching skills. A skill that matches many of the target's trigger phrases genuinely competes for them, which is the signal this pass is after.
3. Flag any peer that:
   - Shares ≥ 3 trigger phrases (high overlap)
   - Shares ≥ 5 manifest keywords
4. For each collision: recommend either (a) tightening the target's description to disambiguate, (b) adding a `SKIP:` clause that explicitly defers to the peer, or (c) handing the peer-side edit to Pass O, which actively seeds the reciprocal deferral. Pass I *detects and recommends*; the peer-side write happens in Pass O.

#### Pass J — Length budget and progressive disclosure

**Measure two surfaces separately — they have different costs and different budgets.** A skill's frontmatter is loaded into the skill listing **every session, whether or not the skill fires**. Its body is loaded **only when the skill is invoked**, once per run. Conflating them mis-prices both. Budget in tokens, not lines — line counts are gameable (dense ~90-char lines pass a 500-line check while weighing ~10k tokens).

**J.1 — Always-loaded surface (primary; this is the real context cost).** The `description` is billed on every session, multiplied by every installed skill. On a tree of ~350 skills at ~300 tokens each that is ~100k tokens of ambient context before any work starts, which is why this budget is the one that matters.
- `description` ≤ **1000 chars** (legacy export format hard cap; Pass M enforces the same number — keep them consistent). Over that is a High finding.
- The rest of the frontmatter earns its place or goes. A `changelog` block is the usual offender: it is version history with no bearing on execution, and it is billed every session. Recommend extraction to `references/CHANGELOG.md`, pointed to by `metadata.changelog_ref` (the file Step 7.0 prepends to).

**J.2 — On-invocation surface (secondary; an adherence budget, not a context budget).** The body costs tokens once per invocation, against a run that may itself span many turns and subagents. Its real risk is **instruction adherence** — long procedures get skipped — not ambient context pressure.
- Soft budget **~6k tokens** (estimate: bytes ÷ 4, via `wc -c`). Over it, identify sections that are reference material (long tables, exhaustive enumerations, version matrices, full code examples) and recommend moving them to `references/<topic>.md` with a pointer from the main file.
- **Overage is justifiable and the justification is a valid resolution.** A procedurally complex skill whose body is load-bearing — pass definitions the run must execute, safety gates, flag semantics — may exceed the soft budget where cutting would remove operative content. Record `J.2: over soft budget, justified (<reason>)` and do not force extraction that would make the skill wrong. Extraction is only a win when the extracted section is genuinely not needed on a typical invocation.
- Hard ceiling **~10k tokens** stays a High finding: past that, adherence degrades regardless of how load-bearing the content is.
- Check for "earning its rent". If more than 50% of the skill body is text the model wouldn't need on a typical invocation, flag the over-spend. Dormant skills bill real tokens (one measured 7-hour session: 18% of session tokens from skills, 11% from never-fired skills); for manual-only skills recommend `disable-model-invocation: true`.

#### Pass K — Anti-AI-ism enforcement

Skill prose is operator-facing. Same bar as `writing-expert`. Banned (case-insensitive, but accept inside code blocks and proper nouns):

`delve`, `delving`, `leverage`, `leveraging`, `robust`, `paradigm`, `seamless`, `seamlessly`, `it's important to note`, `it's worth noting`, `in today's [anything]`, `unleash`, `harness the power of`, `cutting-edge`, `state-of-the-art`, `comprehensive guide`, `comprehensive overview`, `a wide range of`, `a myriad of`, `tapestry`, `landscape of`, `realm of`, `at the heart of`, `crucial role`, `pivotal role`, `transformative`.

Also flag:
- Em-dash density > 1 per 100 words in prose (structural separators in headings are exempt)
- Bullet lists where every bullet starts with a gerund or every bullet is the same length (machine-generated tell)
- Three consecutive sentences starting with the same word

#### Pass L — Whitespace and character hygiene

Deterministic, character-level cleanup. Pass C owns structural formatting (heading hierarchy, table shape, blank-line-before-heading); this pass owns the byte-level hygiene a diff viewer would flag. Pass L runs as a deterministic **pre-loop hygiene sweep** (the B4 slot re-verifies it): every finding is an unambiguous auto-fix, applied immediately and reported in a separate **Hygiene row**, **excluded from the Medium+ totals** the convergence exits and any orchestrator's instability check read — matching the canonical mapping (skill-optimizer Nit = "whitespace pass L", handled by deterministic hygiene passes, not the loop). It still runs under `--meta`. **Exception:** a literal tab inside YAML frontmatter breaks parsing and is a **High** finding counted inside the loop:

- **Trailing whitespace**: any space or tab at end of a line. Strip it.
- **Extra blank lines**: more than one consecutive blank line in the body collapses to a single blank line; no blank lines inside YAML frontmatter; exactly one trailing newline at end of file (no leading blank lines before `---`, no multiple trailing newlines).
- **Tabs for indentation**: Markdown body indentation uses spaces; any literal tab in the YAML frontmatter is a hard YAML error (raise to **High**).
- **Non-printing / invisible characters**: zero-width space (U+200B), zero-width joiner/non-joiner (U+200C/U+200D), non-breaking space (U+00A0) where a normal space is intended, byte-order mark (U+FEFF), and other C0/C1 control characters. Remove or replace with the intended ASCII character.
- **Line endings**: flag CRLF (`\r\n`); normalize to LF.
- **Stray space runs**: two or more spaces inside prose (not in tables or code blocks). Collapse to one.

Verification command (run before declaring the sweep clean). Use a single portable python3 one-liner, because `cat -A` fails on this Darwin host (BSD cat) and `-P` is unsupported by the system `/usr/bin/grep`; the harness's grep shim cannot be relied on in subagent, cron, or other-host runs:

```bash
python3 -c "import sys,re; [print(n, repr(ln)) for n, ln in enumerate(open(sys.argv[1], newline=''), 1) if re.search('[ \t]+(?=\r?\n|\$)|\t|[\u200b-\u200d\u00a0\ufeff\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]|\r\n', ln)]" "${HERMES_SKILL_DIR}/SKILL.md"
```

It flags trailing whitespace, tabs, the invisible-character set (U+200B–U+200D, U+00A0, U+FEFF, C0/C1 controls), and CRLF in one pass, with each hit's true line number (it splits lines only on line endings). A clean file prints nothing.

Strict frontmatter parse (SKILL.md Step 6 item 5). Run the first form; use the second only where `js-yaml` does not resolve. Both exit non-zero with a parse error on an unquoted `: ` inside a single-line scalar. `js-yaml` is resolved from `$HOME`, so the result does not depend on the working directory (a bare `require('js-yaml')` fails outside `$HOME`). A system `python3` may have no PyYAML (`ModuleNotFoundError`); install it in a virtual environment of your own first.

```bash
node -e 'const f=require("fs"),y=require(require.resolve("js-yaml",{paths:[process.env.HOME]}));const m=f.readFileSync(process.argv[1],"utf8").match(/^---\r?\n([\s\S]*?)\r?\n---/);if(!m)throw new Error("no frontmatter");y.load(m[1]);console.log("js-yaml: frontmatter ok")' "${HERMES_SKILL_DIR}/SKILL.md"
python3 -c 'import sys,re,yaml; m=re.match(r"---\r?\n(.*?)\r?\n---", open(sys.argv[1], newline="").read(), re.S); yaml.safe_load(m.group(1)); print("PyYAML: frontmatter ok")' "${HERMES_SKILL_DIR}/SKILL.md"
```

#### Pass M — Description optimization

Pass G *audits the manifest for presence and correctness*; this pass *rewrites the `description` to its strongest form*. The description is the single highest-signal field for triggering — it is matched first and is often all a picker shows. Optimize it to this structure and file a **Medium** finding (with the rewritten text) whenever the current description misses any element:

- **Lead clause** states what the skill does in one self-contained sentence (it must read correctly even when truncated).
- **Scope line** names the concrete sub-topics / surfaces the skill owns, front-loading the highest-signal keywords (matching is keyword-weighted and front-biased).
- **`TRIGGER:` clause** lists concrete, varied user phrasings (casual, terse, uncommon), not abstract task categories.
- **`SKIP:` clause** is present (the detailed SKIP/when-to-use rewrite is Pass N; Pass M only ensures the description carries a SKIP clause at all).
- **Length budget**. Keep the description scannable: soft warning at ~600 characters (flag and tighten if scanability suffers or `TRIGGER:` is buried past the first ~250 characters); hard ceiling **1000 characters** (the legacy export format import cap; see *legacy export format export compatibility* below); exceeding the hard ceiling is always a **High** finding, matching Pass J and the main severity table.
- **Body alignment.** The description must not promise scope the body does not deliver (a true scope contradiction is escalated to Pass A).

**legacy export format export compatibility (hard cap).** Skills are exported to legacy export format, which rejects descriptions over **1000 characters** and requires strict-YAML frontmatter containing `name` and `description`. The 1000-char cap also keeps entries safely inside Claude Code's listing budget, which truncates each entry at 1,536 chars and drops lowest-priority descriptions under `skillListingBudgetFraction`. Pass M enforces both:

- **≤ 1000 characters, no exceptions.** Condense without losing routing data, in this order: (1) collapse exhaustive `TRIGGER:` phrase lists to the most distinctive exemplars, keeping casual/terse/uncommon variety and cutting near-synonyms; (2) compress prose scope lines to keyword-dense fragments; (3) shorten `SKIP:` entries to `→ skill-id` form but **never delete a SKIP edge** (every deferral pointer survives). Hub-and-spoke aware: a hub description routes (its spokes' detail lives in `references/`), so hubs compress by trimming trigger enumerations, never by dropping a spoke's SKIP/route pointer; spoke descriptions compress by leaning on their hub for shared context.
- **Relocation fallback.** If the description genuinely cannot reach 1000 characters without losing trigger semantics, move the overflow TRIGGER/SKIP detail into a `## Routing detail` section at the top of the SKILL.md body and keep the description as the condensed routing summary — data relocates, never deletes.
- **Strict YAML.** The frontmatter must parse under a strict YAML parser (js-yaml, or PyYAML `safe_load` where js-yaml is not installed; not just Claude Code's loose reader). Single-line descriptions containing `X:` patterns (e.g. `TRIGGER:`) must use a block scalar (`description: >-`) or be quoted; `name` and `description` keys are mandatory.

The rewrite this pass produces is the candidate that **Pass H re-tests on the next iteration**; treat a Pass H positive-rate miss as a standing Pass M finding until the eval clears.

#### Pass N — SKIP and when-to-use optimization

A dedicated rewrite of the routing surface: the `SKIP:` clause, the `whenToUse` array, and the `triggers` list. Pass G flags their *absence*; Pass H *measures* their accuracy; Pass I finds *collisions*; this pass *rewrites them to fire correctly*. File **Medium** findings (with replacement text) for:

- **`whenToUse` specificity.** Every entry is a concrete one-line user phrasing; no abstract entries ("MongoDB tasks"); no near-duplicates; fewer than 3 concrete entries is a finding; the set should span the distinct intents the skill serves and align with Pass H's should-trigger set.
- **`SKIP:` precision.** Each excluded case names the specific peer skill to use instead (`→ <skill-id>`), not a bare "use another skill". Every adjacent skill that could plausibly mis-fire gets an explicit deferral, and those near-misses should align with Pass H's should-not-trigger set.
- **Real targets.** Every `SKIP:` target and every `related_skills` entry must resolve to a real skill (verify against the skills your harness lists plus the hub manifests; route a non-existent target to Pass A as a correctness error).
- **Reciprocity.** When a peer should defer back to this skill but does not, hand the edge to Pass O (the peer-side write happens there, not in this pass, which rewrites only the target).
- **`triggers` alignment.** The short `triggers` list stays consistent with the `whenToUse` phrasings and the description's `TRIGGER:` clause.

#### Hub-and-spoke awareness (governs Passes I, N, and O)

The skill ecosystem uses **hub-and-spoke consolidation** to keep the always-on index small: large concept families are folded into a **hub** skill, and each former standalone "spoke" lives as `<skills-root>/<hub>/references/<spoke>.md` — fully available on demand but **not** a top-level (indexed) skill. The source of truth for which skills are folded and into which hub is the set of manifests that the skill library's consolidation scripts keep (spoke → owning hub), with their `HUB-STRATEGY.md`, if you have them. A skill may also be temporarily promoted "hot" (standalone, indexed) by the auto-tiering engine; tier state is transient, so reason about *resolvability*, not current tier.

Every routing pass must account for this:

- **Resolvability, not existence.** A skill `id` is valid if it is **either** a top-level installed skill **or** a known spoke in a hub manifest. A folded spoke is *available via its hub*, never "missing" — do not flag it as a dangling reference or recommend recreating it.
- **Reference by `id`, never title.** The kebab-case `id`/`name` is the only stable, unique, invocation-resolvable handle; titles get rewritten and can collide.
- **Cold-spoke referents take the hub-aware form.** When any pass writes a pointer to a folded spoke, use `→ <hub-id> (references/<spoke>.md)` rather than a bare `→ <spoke>` that would not resolve to an indexed skill. (The tiering layer's `referents.mjs --repair` normalizes hot/cold forms over time, but each pass should still emit the correct form.)
- **Pass I (collision).** A collision between the target and a *folded spoke* is really a collision with that spoke's **hub**, so recommend tightening or deferring against the hub (and, within the hub, the specific `references/<spoke>.md`), not the bare spoke.
- **Pass N (target routing surface).** When the target should defer to a folded spoke, write the hub-aware form; when the target should defer to a hub, point at the hub `id`.
- **Pass O (peer seeding).** Seed edges into the **hub** that owns a topic, not into a `references/*.md` file, because reference files are passive (their provenance banner already neutralizes stale pointers, and the hub's routing table is the authoritative surface). Never edit a reference file as a "peer."
- **If the target being optimized is itself a hub**, treat its **routing table** and **cross-hub map** as first-class routing surfaces to keep accurate (every routing-table row must resolve to an existing `references/<spoke>.md`); if the target is a reference file, leave referent repair to `referents.mjs` and do not hand-edit its pointers.

#### Pass P — Look for llms files first

Check that the target carries the standard `## Look for llms files first` section when it works on a repo, docs site, docset, research domain, memory store or skill tree. Missing section on an applicable skill: **Medium**; add it. Section added to an exempt skill: **Medium**; revert it (Low would leave it, because `/skill-optimizer` skips Low). Pure style or formatting skills, llms producers and thin wrappers are exempt and recorded `llms-first: n/a (<reason>)`. The standard text, applicability lists and fix rules live in `references/llms-first-section.md`. Bundle B1.

#### Pass O — Cross-pollination / peer seeding

This is the **only pass permitted to edit *peer* skill files**. Pass I *detects* overlap; Pass N *rewrites the target's* routing surface; Pass O *actively seeds the routing mesh*: it writes bounded, additive deferral references into neighboring skills so that whichever skill the lookup surfaces first hands off to the right one. The motivating case: a customer issue on Atlas change streams surfaces the broad `atlas-diagnostics-expert`, but the specific answer lives elsewhere and the deliverable is a written reply; both handoffs should already be encoded in the skills.

Seed three kinds of edge:

1. **Downward (specificity gradient).** When a broad hub would be surfaced for a narrow sub-topic, seed a defer line *in the hub* pointing to the more specific peer. Example: seed `atlas-diagnostics-expert` with `SKIP: change-streams design / resume tokens / pre- and post-images → mongodb-expert (change streams) or mongodb-atlas-expert`.
2. **Upward.** When the target is the specific skill, ensure the broader hub(s) defer down to it; seed the hub if that edge is missing.
3. **Lifecycle handoff (phase gradient).** When the target's job ends where another phase begins, seed a handoff to the next-phase skill. Example: once the change-streams answer is known, the diagnostic skill defers the customer-facing write-up to a writing skill — `content-and-marketing-writing` (customer-support / manifest-based ticket replies and escalation handoffs) or `technical-writing-craft` (KB articles, runbooks, product docs). The lifecycle is **diagnose → resolve → communicate**.

Procedure:

1. Build the candidate peer set from Pass I's overlap results plus a specificity comparison: for each top keyword, rank the surfaced skills by scope breadth (hub vs specialist) from their descriptions and identify which is more specific for that keyword.
2. For each missing edge (downward, upward, lifecycle), determine the single deferral line to add. The seed lands in the peer's **routing-active surface**: the frontmatter `description` `SKIP:` clause for Claude Code skills, the `manifest.yaml` description for legacy-format skills — the only surfaces where a deferral affects index-time routing, since the router indexes descriptions. If the seed would push the peer's description over the 1000-char legacy export format cap, use Pass M's relocation fallback (a `## Routing detail` body section) on the peer instead; the relocated line still counts as the single bounded seed line under the one-line-per-peer rail. Note that a relocated seed leaves the description unchanged, so it does **not** alter that peer's routing — file it as the bounded seed it is, but do not expect Step 7's routing verify to reflect it.
3. **Resolve-check every seeded `→ <id>` before writing it (mandatory).** Always reference a skill by its `id` (kebab-case `name`), never its human title — the `id` is the only stable, unique, invocation-resolvable handle (titles get rewritten and can collide). Confirm the `id` resolves to one of:
   - **(a) a top-level installed skill** — present in the available-skills list or found by `rg` over the skill roots; seed the bare `→ <id>`; **or**
   - **(b) a folded hub spoke** — resolve the owning hub’s registered reference and confirm it exists. The bare `→ <id>` would not resolve to an indexed skill, so seed the **hub-aware form** `→ <hub-id> (references/<id>.md)` instead.

   If the `id` resolves to **neither**, do **not** seed it — it is a dangling reference. (This is the cold/hot indirection the tiering system manages; `referents.mjs --repair` will normalize forms across later promote/demote, but Pass O must never introduce a dangling pointer in the first place.)
4. Apply the edit to the peer under the peer-write rail below. File one **Medium** finding per seeded edge.
5. Record every peer touched for the Step 6 re-verify and the Step 7 re-sync.

Severity: a missing downward or lifecycle edge that would route the wrong skill to answer is **Medium**; a cosmetic or already-covered edge is **Low** (skip).

**Peer-write rail (authoritative — SKILL.md Step 5 defers here).** Every peer edit must obey all of the following:

- **Additive only.** Append a single deferral line (one `SKIP:`/defer entry, `→ <skill-id>`); never delete or rewrite existing peer content, and never change the peer's purpose, description lead clause, or category. Sole permitted non-additive change: a semver patch bump + `updated` date on the peer — required to record the content change, consistent with Pass G's "both should bump when content changes".
- **Snapshotted.** Before a peer's first edit, copy it to the run's central backup dir (`$OPTIMIZER_STATE_DIR/backups/<skill>-<ts>/`) — peer writes are the least recoverable.
- **Bounded.** At most one seeded line per peer per run, and total peer growth ≤ 5% of the peer's line count; if a peer needs more, file it for its own `/skill-optimizer` run instead.
- **Idempotent.** If the deferral already exists (same target + topic), make no edit and downgrade the finding to Low.
- **Gated.** Skip any peer the caller marked read-only or under active development; never seed an edge to a skill that resolves to neither a top-level skill nor a known hub spoke (resolve-check, procedure step 3 — verify against the available-skills list and the hub manifests; always seed the `id`, never the title); never create a mutual-hard-SKIP cycle (A defers to B for topic X *and* B defers to A for the same topic X). Report each skipped peer in Step 8 with the line it would have received and the gate that stopped it; the edge stays open for that peer's own `/skill-optimizer` run.
- **Tracked.** Record each peer path edited so Step 6 re-verifies it and Step 7's routing verify covers it. Step 7 rebuilds the whole index in one command, so peers need no separate re-sync — only a verdict each.
