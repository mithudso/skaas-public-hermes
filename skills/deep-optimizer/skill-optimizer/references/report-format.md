# Step 8 report format

The exact shape of the `/skill-optimizer` Step 8 report. The `SKILL.md` body keeps a one-line pointer here to stay within the Pass J token budget. Output the sections in this order.

**Convergence table** (required):

| Iter | High | Medium | Low | Action |
|---|---|---|---|---|
| 1 | n | n | n | applied n fixes |
| 2 | n | n | n | applied n fixes |
| 3 | 0 | 0 | n | converged, stopped |

Beneath it, report Pass L's pre-loop sweep in a separate **Hygiene row** (`Hygiene: n fixed`); hygiene fixes are excluded from the Medium+ totals above. Add a **Pre-lint row** (`Pre-lint: n findings, c critical / h high folded into iteration 1` or `pre-lint: skipped (<reason>)`) for Step 2.4. When `--budget-minutes` was passed, a budget exit uses `budget, stopped` as the final-row Action and the report notes wall time.

**Findings table**, capped at 20 rows with the rest rolled up:

| Pass | Finding | Level | Action taken |
|---|---|---|---|

**Trigger-eval results** (Pass H):

| Metric | Result | Target | Pass? |
|---|---|---|---|
| should-trigger rate | n/10 | ≥ 9/10 | ✓ / ✗ |
| should-not-trigger rate | n/10 | ≤ 1/10 | ✓ / ✗ |

Label the table with the eval mode, either `eval: measured` or `eval: predicted (<reason>)`. Never conflate the two.

**Unified diff preview.** One fenced `diff` block per file modified, showing only the changed hunks (`diff -u baseline current` semantics; cap each file's diff at 80 lines and indicate truncation). Under `--read-only` the hunks are proposals: label each block `proposed (read-only, not applied)` and carry `mode: read-only (no writes)` in the one-line summary.

**Eval results** (Step 6.3), required in every run, including `--meta` and `--read-only`:

| Eval | Result | Level | Files present? |
|---|---|---|---|
| trigger (Pass H) | pos n/10, false-positive n/10 | measured / predicted | trigger-eval.json yes / no |
| behavior (evals.json) | n/m assertions, c/k cases | static / predicted / measured | evals.json yes / no |

A row with no results reads `missing (proposed)` under Result and `n/a` under Level. In the behavior row, count `underdetermined` verdicts as not passed and give their number.

Missing results (including a file missing under `--read-only` or `--meta`) mean exit `EVALS-MISSING`, and a missed threshold means exit `EVALS-BELOW-THRESHOLD`; neither is ever `converged`. With another non-clean status, append the eval status with `+`.

**Index discovery** (Step 1.7), one line: `index-discovery: colliders n, referrers n, copies n (verified v, lead only l)` or `index-discovery: degraded (<reason>)`.

**Location sync table** (Step 6.7), required in every run. Emit `NEWER COPY OVERWRITTEN: <path> v<x> updated <date>; backup <path>` only after an actual authorized overwrite of a newer copy and verification of its backup. For every preserved newer copy, report `preserved divergence` and its actual unchanged hash. Never imply an overwrite or invent a backup.

| Location | Kind | Before-hash | Action | After-hash |
|---|---|---|---|---|

Kinds: canonical, clone, copy, symlink, stub, remote, vendored, generated overlay, historical snapshot. Actions include verified sync, preserved divergence, report only, skipped (--no-sync), blocked (dirty), blocked (diverged), would sync, unreachable and lead only. Under `--read-only` no row reads verified sync: a destination that an authorized sync would change reads would sync, and every other row keeps its report-only action. Remote, plugin-managed and independently owned copies remain report-only unless separately authorized. Record the actual verified backup path for each permitted overwrite; do not invent a backup location or imply that the presence of a backup authorizes the write.

**llms-first** (Pass P), one line: `llms-first: present | added | n/a (<reason>)`.

**Routing verification** (Step 7), one row per skill written:

| Skill | Verdict | Indexed description matches file? | Surfaces for own intent? |
|---|---|---|---|
| <target-id> | indexed / stale / unroutable | yes / no | yes / no |

When the gate withheld the rebuild, the table carries `rebuild withheld: N High findings remain` for each withheld skill. A legacy `context.md` target carries `n/a (not indexable)`.

**Compress outcome** (Step 7.5), one line: `compress: done (n → m lines)` or `compress: skipped (<reason>)`. Omit the line entirely when `--compress` was not passed.

**Index refresh** (Step 7.6), one line: `index: refreshed (N skills)` or `index: skipped (<reason>)`.

**Degraded tally** (Step 7.7), one line naming each post-sync outcome that did not land, plus the resulting exit status. For example: `degraded: 2 of 4 post-sync outcomes missing (index skipped, routing stale), exit DEGRADED`, or `degraded: none, exit converged`.

**Model/effort recommendation** (Step 4.6), one line: `model: <id> · effort: <level> (tier: <matched tier>; <heuristic | caller-pinned>; ID source: <roster or documentation>; <written | report only>): <one-sentence rationale>`. When no roster or documentation is reachable, write `model: unresolved (tier: <matched tier>)` in place of the ID.

**Snapshot & rollback.** One line carrying the literal restore command, per the contract's pre-write snapshot guardrail: `cp "<state-dir>/backups/<skill>-<ts>/<filename>" "<path>"`, where `<state-dir>` is the resolved absolute path (`OPTIMIZER_STATE_DIR`, or the `optimizer` directory under `XDG_STATE_HOME`; the variable may be unset) and both paths are quoted.

**Telemetry.** Under `--read-only`, emit telemetry fields in the report without writing a ledger. Otherwise append telemetry rows per the canonical telemetry schema (the contract's Telemetry section; fail-safe, so a write error never blocks the run), and flag any wasted iteration (iteration 3 or later that closed zero Medium+ findings) in the summary.

**One-line summary.** "X high, Y medium, Z low findings across N iterations (profile: <small | standard>). M sections rewritten. Registry rebuild: <success | skipped | withheld: N High remain | failed>. Routing: <indexed | stale | unroutable>. Exit: <converged | EVALS-MISSING | EVALS-BELOW-THRESHOLD | <other status>+EVALS-MISSING | SYNC-PARTIAL | DEGRADED | …>." Append wall time when `--budget-minutes` was passed.

**Modified-sections list.** Every H2 in `SKILL.md` and every top-level key in `manifest.yaml` that was changed.

**Trigger-eval queries used**, collapsed by default and expanded only if the caller requests them.

If no Medium+ findings exist, omit the empty findings table and diff previews. Retain eval mode/results, routing verification, post-sync outcomes, degraded tally and exit status, plus snapshot/telemetry outcomes or explicit read-only omissions. A content-clean result never hides operational degradation.
