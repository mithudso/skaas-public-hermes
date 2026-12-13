# Structural-only mode (`--meta`)

The runbook for `/skill-optimizer <target> --meta` (aliases `--structural`, `--meta-only`, `--structural-only`). This mode does the *plumbing* (placement, wiring, registry, file and folder hygiene) and leaves the *content* alone. Use it after a hub consolidation, after moving or renaming a skill, before a registry rebuild, or any time the question is "is this skill wired up and registered correctly?" rather than "is this skill's prose any good?".

It **orchestrates** the target repository’s existing registry scripts, when configured, and fills the gaps none of them own; it does not reimplement their logic. The net-new checks live in the target repository's deterministic `meta-validate.mjs` (in the skill library's consolidation scripts, `meta-validate.mjs`, if you have them). This runbook drives that script rather than duplicating it.

## What runs vs what's skipped

| Runs in `--meta` | Skipped (run plain `/skill-optimizer` for these) |
| --- | --- |
| **A′**, the resolvability sliver of Pass A (every reference resolves) | A (content contradictions), B (inconsistency), C (formatting) |
| **G**, frontmatter and manifest validity | D (clarity), E (optimization), F (feature-gap) |
| **I**, cross-skill collision (drives O) | J (length / trim), K (anti-AI-isms) |
| **L**, whitespace and character hygiene | **H**, the measured trigger harness → opt-in `--meta --eval`. The eval gate (existence, predicted trigger, static behavior) still runs |
| **N**, SKIP / `whenToUse` / `triggers` plus real-target resolution | **M**, description prose rewrite → opt-in `--meta --rewrite-desc` |
| **O**, peer seeding (routing mesh) | **P**, llms-first section (content) |
| **Step 1.7** index discovery · **Step 4.6** model and effort recommendation · **Step 6.3** eval gate (cheapest level) · **Step 6.7** location sync | |
| **tool-search discoverability** (read-only, below) | |
| **Step 6** verify · **Step 7** registry rebuild and routing verify | |
| **Step 7.6** SKILLS-INDEX refresh (still runs; frontmatter and version changed) · **Step 7.7** degraded tally | |
| **gap-lints** via `meta-validate.mjs` (below) | |
| **offline pre-lint** via `${HERMES_SKILL_DIR}/scripts/skill_optimizer_offline.py` (SKILL.md Step 2.4; single-file mechanical checks) | |


`--meta` composes with `--no-sync` and `--max-iter`. Because the kept passes are mostly deterministic, the convergence loop usually settles in one iteration.

## The closed resolvability guarantee (A′)

Skipping Pass A as *content quality* must not drop reference **resolvability**, which is meta-work. In `--meta`, the union of **A′ + N + O + the dangling-row lint** is the closed guarantee that *every* `SKIP:` target, every `related_skills` entry, every hub routing-table row, and every seeded `→ <id>` edge resolves to a real top-level skill or a known hub spoke (the family manifests of the consolidation scripts, if you have them). A target that resolves to neither is a dangling reference and therefore **High**. Route the fix the same way Pass A would; it is a correctness error even though the rest of A is skipped.

## Orchestration sequence

Run the packaged pre-lint for any target. Run registry commands below only in an owning repository that ships them, and run the `node` commands from the directory that holds those scripts (the directory of the consolidation scripts, if you have them). A bare script name fails with `Cannot find module` from any other directory.

1. **State.** `node detect-candidates.mjs --json` to know hub/spoke membership for the target.
2. **Gap-lints.** `node meta-validate.mjs <target> --json` (see below) plus the zero-token pre-lint `python3 ${HERMES_SKILL_DIR}/scripts/skill_optimizer_offline.py <target> --json` (SKILL.md Step 2.4). Read both findings sets into the convergence set; the pre-lint is skipped with a reason, never failed, when the script is absent.
3. **Kept passes.** Run A′, G, I, L, N, O against the target, with Pass O's peer writes under the peer-write rail in `passes.md`. These are the judgment passes the linter cannot do.
4. **Referent normalization.** `node referents.mjs --repair` to inspect proposed cold/hot `→ <hub> (references/<spoke>.md)` normalization without writes. This helper scans the whole tree and has no target filter; never pass `--apply` inside `/skill-optimizer`. Report needed normalization as a `skill-tree-architect` handoff instead of mutating unrelated skills.
5. **Cross-hub wiring (hub targets only).** Inspect the target's provenance banner and cross-hub map against its family manifest. `fix-crosshub-generic.mjs <family>-manifest.json` rewrites every hub and spoke in that family; do not run it inside a single-target `/skill-optimizer` audit. Hand required family-wide regeneration to `skill-tree-architect`.
6. **Register.** Step 7: run the owning repository's documented registration, if it has one, then verify routing per `sync-protocol.md`. Runs unless `--no-sync` (see below).
7. **Confirm clean.** Re-run `node meta-validate.mjs <target> --json` and confirm 0 High.

## The deterministic gap-linter: `meta-validate.mjs`

The checks no other script owns. Logic lives in the script; this is the index:

- **file/folder and naming.** `SKILL.md` present; frontmatter `name` equals the directory basename; `name` is kebab-case; a hub owns a `references/` dir.
- **manifest schema.** The owning `*-manifest.json` parses and matches `{ family, hubs: { <hub>: { spokes: [...] } } }`; each spoke's `referenceFile` follows `references/<spoke>.md`.
- **spoke-copy-exists-before-delete.** Every manifest spoke has its `references/<spoke>.md` copy. A missing copy is **High**, because deleting that spoke's standalone dir would lose it. Rebuild with `build.mjs` first.
- **dangling routing rows.** Every hub routing-table row points to an existing reference file, and every reference file appears in the routing table (orphan check).
- **circular SKIP (same-topic).** Flags a mutual `A ↔ B` SKIP only when both directions share a topic token, which is a true loop. Healthy cross-topic sibling deferrals are not flagged.
- **tier-config presence.** A hub's family manifest is listed in `tiering/tier-config.json` under `manifests[]`. Fix with `node meta-validate.mjs <hub> --register-tier --apply`, an idempotent insert and the only thing the linter writes.

Invocation: `node meta-validate.mjs <skill-id-or-path> [--json] [--register-tier --apply]`. Read-only by default; exits 1 on any High finding, 2 on a usage error.

## Read-only tool-search / discoverability check

"Is this skill findable for its own intent?", kept as a light read-only check. The heavy 20-query eval is Pass H and the prose rewrite is Pass M, both opt-in.

1. Confirm the `description` carries both a `TRIGGER:` and a `SKIP:` clause and leads with what the skill does.
2. Confirm every `triggers` entry and `whenToUse` phrasing resolves to a real intent the body delivers (no orphan triggers).
3. Search the harness's skill listing for the skill's own top intent phrasing and confirm the skill surfaces in the top results; if the harness has no skill search, skip this step. This is the same probe Step 7's routing verify runs, so a miss here predicts an `unroutable` verdict there.

If the skill ships MCP tools or a large deferred-tool surface, hand the deep audit to `ai-mcp-sdk-prompting` (`references/mcp-tool-search-optimizer.md`); this check only confirms basic findability.

## Registration still runs

Registry registration is a kept capability, so **Step 7 runs in `--meta`** and is **not** a dry run. `--meta` changes the description and version, which is exactly what the router indexes, so the rebuild matters here as much as in a full run. Apply the complete Step 7 gate in `sync-protocol.md`: withhold the rebuild under `--no-sync`, residual High findings, an existing service/index pause, or a write outside authorized ownership and scope. `--sync-anyway` overrides only residual High findings; it grants no authority and does not lift pauses. These gates also apply in `--meta`. Under `--no-sync` or a withheld rebuild, the routing verify still runs read-only and reports `stale` or `unroutable` without retrying.

## Report shape

Compact. Drop the per-query Pass H trigger-eval table unless `--eval` was passed, and the description-rewrite diff unless `--rewrite-desc` was:

- **Skipped passes.** One line: `skipped (--meta): A (content), B, C, D, E, F, J, K, P`, plus H's measured harness and M unless `--eval` or `--rewrite-desc` was passed.
- **Validation table.** One row per `meta-validate.mjs` check and per pre-lint finding: `check | level | message | fixed?`. A finding that belongs to a skipped pass (an over-cap description belongs to J and M) reads `no (--meta)` under `fixed?`: `--meta` does not rewrite prose to clear it. Name the way out (`--rewrite-desc`, or a run without `--meta`). A High one withholds the Step 7 rebuild like any residual High.
- **Eval results.** The two-row table of `references/report-format.md`.
- **Routing edges.** N (target routing surface) and O (peer seeds) applied, by `→ <id>`.
- **Routing verification** (Step 7): `indexed` / `stale` / `unroutable` per skill written.
- **One-line summary.** `H high, M medium across structural checks. P peers seeded. Tier: <registered|absent>. Registry rebuild: <success|skipped|withheld|failed>. Exit: <status per references/flags-and-statuses.md>.`

## Out of scope (delegates, not reimplements)

- **Hub placement decision** (is this family hub-worthy? which spokes?) → the consolidation toolchain plus `HUB-STRATEGY.md`, or the `skill-tree-architect` skill. `--meta` *validates* placement; it does not *decide* families.
- **Whole-tree audit, cross-hub placement, duplicate-copy reconciliation** → `skill-tree-architect`. A registry-wide reconcile is not a separate job here, since Step 7's rebuild already covers every installed skill in one command.
- **Deep MCP tool / argument discovery audit** → `ai-mcp-sdk-prompting` (`references/mcp-tool-search-optimizer.md`).
