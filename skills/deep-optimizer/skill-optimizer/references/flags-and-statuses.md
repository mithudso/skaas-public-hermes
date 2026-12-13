# Flags and exit statuses

Complete flag list and exit-status vocabulary for `/skill-optimizer`. The `## Invocation` section in `SKILL.md` keeps a few worked examples; this file is the authoritative catalog.

## Flags

| Flag | Effect | Defined in |
|---|---|---|
| `--meta` (aliases `--structural`, `--meta-only`, `--structural-only`) | Structural-only mode: wiring/registry/validation, skip content-quality passes | `## Structural-only mode`, `references/structural-mode.md` |
| `--read-only` | Run every pass, triage, and the report; write nothing anywhere (no target, wrapper, peer, changelog, rebuild, or index writes); single iteration (`--max-iter=1` implied); implies `--dry-run` in empirical mode; the read-only routing verify still runs. convergence-loop-runner's "dry run" input maps to this flag, not to `--dry-run` | Step 5, Step 6, Step 7 |
| `--eval` | With `--meta`, add the Pass H measured harness (opt-in). The Step 6.3 gate still runs the predicted trigger eval and the static behavior assertions without it | Structural-only mode, `references/eval-gate.md` |
| `--eval=measured` | Force the Pass H measured harness (the target harness's native trigger runner, Pass H step 4; skill-creator `run_eval` is one such runner) instead of predicted, and add the `deep-eval-optimizer <skill-path> --run --eval-type=functional` follow-up for measured behavior rates to the report. Evals themselves always run (cheapest level by default) | Pass H, `references/eval-gate.md` |
| `--rewrite-desc` | With `--meta`, also run Pass M (description rewrite) | Structural-only mode |
| `--no-sync` | Skip Step 7's registry rebuild and every Step 6.7 write: preimages, authorized syncs and clone delivery (discovery, hashing, the routing verify and the location table still run). Step 7.0's changelog line is still written; Step 7.6 runs its `--check` only | Step 6.7, Step 7, Step 7.6 |
| `--sync-anyway` | Override the rebuild-withhold when High findings remain | Step 7 |
| `--max-iter=N` | Hard ceiling on convergence iterations (the conditional raise to 5 never exceeds it; 5 absolute max) | Step 3 |
| `--budget-minutes=N` | Wall-clock budget; finish current iteration's writes on expiry, exit `BUDGET_EXHAUSTED` | Step 3, contract Budget section |
| `--model=<id>` | Pin the run-under model recommendation; skip the Step 4.6 heuristic. Step 5 writes it to frontmatter only for a host-specific target | Step 4.6, Step 5 |
| `--effort=<level>` | Pin the run-under effort recommendation (`low\|medium\|high\|xhigh\|max`), written under the same Step 5 rule | Step 4.6, Step 5 |
| `--compress` | Opt in to the Step 7.5 caveman-compress pass (**default off**; prefer Pass J extraction) | Step 7.5 |
| `--cross-model` | Run the optional Step 6.5 cross-model exit gate (default off) | Step 6.5, `cross-model-gate.md` |
| `--dry-run` | Empirical mode: run the gate but do not promote/persist the champion | Empirical mode, `champion-challenger.md` |
| `--no-promote` | Empirical mode: opt out of gated auto-promote (still evaluates) | Empirical mode, `champion-challenger.md` |

When driven by an outer loop, invoke with `--max-iter=1 --no-sync` per outer iteration and sync once after the outer loop converges (see `## Invocation → When driven by an outer loop`).

## Argument forms and unknown flags

- The target is a skill id, a `SKILL.md` (or legacy `context.md`/`manifest.yaml`) path, or the name of a command wrapper file (`<name>.md` in a harness's commands directory) with or without its leading `/`; a wrapper resolves to the skill it invokes (SKILL.md Step 1, wrapper resolution) and is linted for drift by Pass G.
- A flag not in the table above is an error, not a hint: stop before Step 1, print this table, and ask once. Never drop or reinterpret an unknown flag silently; a typo such as `--max-iters=2` would otherwise run a full-length loop.
- `--dry-run` is the empirical-mode flag (evaluate, do not promote); it does **not** suppress writes. `--read-only` does.

## Exit statuses

Orchestrators (e.g. convergence-loop-runner) read these terminal states:

| Status | Meaning | Set by |
|---|---|---|
| `converged` | Zero Medium+ findings on the final pass | Step 3 clean exit |
| `no-progress` / `stable` / `cycling` / `instability` / `iteration-cap` | A canonical non-clean convergence exit: no progress, stable rewrite, content cycling, loop instability or the iteration cap (see `shared/convergence-and-severity.md`) | Step 3 loop boundary |
| `BUDGET_EXHAUSTED` | `--budget-minutes` expired; current iteration's writes finished, then exit | Step 3 budget exit |
| `BLIND-AUDIT-DISSENT` | Step 6 blind re-audit still finds corroborated Medium+ after one extra iteration | Step 6 |
| `rebuild withheld: N High findings remain` | Step 7's rebuild withheld because High findings remained at budget exhaustion (`--sync-anyway` overrides) | Step 7 gate |
| `EVALS-MISSING` | `evals/evals.json` or `evals/trigger-eval.json` is missing after Step 5 (or missing under `--read-only` or `--meta`, which do not create it), or the trigger or behavior evals could not run at any level. A run with no eval results never reports `converged`. `EVALS-MISSING` replaces only `converged`; with another non-clean status, report that status plus `+EVALS-MISSING` (for example `BLIND-AUDIT-DISSENT+EVALS-MISSING`) | Step 6.3, `references/eval-gate.md` |
| `EVALS-BELOW-THRESHOLD` | Evals ran and a rate missed: trigger positives under 9/10, false positives over 1/10, or a behavior assertion that failed or was `underdetermined`. The miss is a finding in the report: High at 20 percentage points or more, Medium otherwise | Step 6.3, `references/eval-gate.md` |
| `SYNC-PARTIAL` | Step 6.7 left a required, authorized destination `blocked` (dirty or diverged clone) or `FAILED`; the selected source is correct and the named destinations are not yet identical. Preserved divergent, external and plugin-managed copies are reported separately and do not set this status | Step 6.7, `references/location-sync.md` |
| `DEGRADED` | Two or more post-sync outcomes did not land; content work stands but index/registration state is not known-good | Step 7.7 tally |
| routing `indexed` / `stale` / `unroutable` | Per-skill routing verdict against the registry or skill listing | Step 7 routing verify |

**Precedence when several apply.** The primary status is the Step 3 loop exit, replaced by `BLIND-AUDIT-DISSENT` when Step 6 sets it. `EVALS-MISSING`, `EVALS-BELOW-THRESHOLD`, `SYNC-PARTIAL` and `DEGRADED` each replace `converged`. When the primary is any other status, or more than one of the four applies, join them with `+` in pipeline order (for example `SYNC-PARTIAL+DEGRADED` or `no-progress+EVALS-MISSING`). A run reports `converged` only when none of them applies. Under `--read-only` or `--meta`, eval files that are missing are reported through `EVALS-MISSING` alone: that finding does not count toward the Step 3 loop exit, so a run whose only finding is the missing files exits `EVALS-MISSING`.
