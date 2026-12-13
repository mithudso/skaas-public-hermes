# Step 4.6 mechanics: model and effort recommendation

The full Step 4.6 procedure. `SKILL.md` keeps a summary and the pointer here; this file is authoritative.

## What this step produces

A best-guess model and effort level the target skill should *run under*, reported in Step 8. Step 5 writes `model` and `effort` keys only for an explicitly host-specific target (see Rules). This is advisory: an orchestrator dispatching the skill can honor the recommendation, but it does not change how `/skill-optimizer` itself runs.

## Tier table

Classify the target by dominant cognitive load. Read its `description`, domain, pass or step count, and whether the work is read-only lookup, generative judgment, or multi-step orchestration. Pick the **lowest** tier that covers the work; do not over-provision a mechanical skill onto a frontier model.

The table names **tiers, never model IDs.** IDs move, and a hardcoded ID here goes stale silently, then contradicts the skill's own frontmatter. Resolve the tier to a current ID from the target harness's installed roster or current official documentation, per the rules below; when neither is reachable, record `model: unresolved (tier: <tier>)`.

| Skill character | Signals | Model tier | `effort` |
|---|---|---|---|
| Mechanical / deterministic | byte or format hygiene, lookups, index reads, single-file structural validation, no judgment | small / fast | `low` |
| Routine transform, light judgment | templated drafting, straightforward retrieval or summarization, simple classification | mid | `medium` |
| Analytical / judgment-heavy | diagnosis, review or audit, optimization, schema or API design, multi-pass reasoning | flagship | `high` |
| Long-horizon / high-stakes agentic | end-to-end solvers, convergence loops, multi-agent orchestration, correctness-critical work | flagship | `xhigh` |
| Frontier reasoning explicitly required | the hardest novel reasoning a task genuinely needs | frontier-reasoning | `xhigh` |

## Rules

- **Default when uncertain:** flagship tier with `high` effort as this skill's conservative heuristic for intelligence-sensitive work; provider defaults vary by model. Never guess below this tier for a skill that makes judgments.
- Resolve model IDs and effort from the target harness’s installed roster or current
  official documentation. Leave model and effort in host configuration for portable
  packages. Preserve explicit pins and omit recommendations whose mapping is unknown.
- Write model or effort keys only in a source that explicitly targets a native
  harness supporting those fields. A provider’s accepted values do not carry over
  to another harness.
- **Caller override wins.** `--model=<id>` and `--effort=<level>` pin the value and skip the heuristic. Validate the override (real ID, valid effort level) and record that it was caller-set.
- This step is deterministic enough to run in `--meta` mode, since it reads only frontmatter and the roster, and it runs in every artifact-size profile.

Record the chosen pair, the tier matched, the source (`heuristic` or `caller-pinned`), and a one-sentence rationale for the Step 8 report.
