# Flags and exit statuses

Complete flag list and exit-status vocabulary for `/agent-deep-optimizer`. `SKILL.md` § Invocation keeps worked examples; this file is the authoritative catalog.

## Flags

| Flag | Effect | Defined in |
|---|---|---|
| `--meta` (aliases `--structural`, `--meta-only`, `--structural-only`) | Structural-only mode: frontmatter schema, name/precedence/collision, tool and reference resolvability, registry and routing wiring; skips content passes | `SKILL.md` § Structural-only mode |
| `--read-only` | One diagnostic iteration with no persistent writes or provider dispatch. Overrides `--seed`, `--smoke`, `--eval=measured`, empirical execution and sync writes | Steps 5–7 |
| `--eval` | With `--meta`, add the Pass O delegation eval (opt-in) | Structural-only mode |
| `--eval=measured` | Run the available ranking proxy and isolated prompt probe. Report missing evidence explicitly | Pass O |
| `--smoke` | Run the isolated, SHA-bound prompt probe | Pass O, Step 6 |
| `--seed` | With writable `--meta`, opt in to eligible Pass C peer deferral additions | Structural-only mode |
| `--agents-json=<path>` (also `--agents-json <file-or-inline>`) | Audit the named entry of a file-backed or inline JSON definition. Its `prompt` is the body. Changes require a writable file and a verified preimage; `ado_tools.py smoke --agents-json` accepts a file only | Step 1 |
| `--no-sync` | Skip Step 7's registry rebuild (routing verify still runs) | Step 7 |
| `--sync-anyway` | Override the rebuild-withhold when High findings remain | Step 7 |
| `--max-iter=N` | Hard ceiling on convergence iterations (the conditional raise to 5 never exceeds it; 5 absolute max) | Step 3 |
| `--budget-minutes=N` | Wall-clock budget; finish the current iteration's writes on expiry, exit `BUDGET_EXHAUSTED` | Step 3, contract § Budget contract |
| `--model=<alias-or-id>` | Pin the run-under `model` frontmatter value; skip the Step 4.6 heuristic | Step 4.6 |
| `--effort=<level>` | Pin the run-under `effort` value (`low\|medium\|high\|xhigh\|max`) | Step 4.6 |
| `--allow-rename` | Permit a coordinated name change when all required references can be updated inside the authorized write set | Pass B |
| `--scope=user\|project` | When the name resolves in both roots, choose which copy to optimize (default: the precedence winner) | Step 1 |
| `--cross-model` | Run the optional Step 6.5 cross-model exit gate (default off) | Step 6.5, `references/shared/cross-model-gate.md` |
| `--compress` | Opt in to compression of the staged body before final evidence checks (default off) | Step 6 |
| `--empirical` | Champion–challenger loop over the functional evals, executed through the target’s native runner (default off; requires `evals.json` with assertions) | § Empirical mode |
| `--max-budget-usd=<amount>` | Explicit positive spending ceiling for an empirical run | Empirical mode |
| `--dry-run` | With `--empirical`, evaluate without promoting the challenger or making other persistent changes | § Empirical mode |

When driven by an outer loop, invoke with `--max-iter=1 --no-sync` per outer iteration and sync once after the outer loop converges.

## Argument forms and unknown flags

- The target is an agent name (`research-contract-auditor`), a definition path (`~/.claude/agents/<name>.md`, `.claude/agents/<name>.md`), a plugin-scoped name (`plugin:agent`, always read-only), or an entry name with `--agents-json=<path>`.
- A flag not in the table above is an error, not a hint: stop before Step 1, print this table, ask once. Never drop or reinterpret an unknown flag silently.
- Reject `--dry-run` or `--max-budget-usd` without `--empirical`, and `--seed` without `--meta`, before any write. `--no-sync` and read-only override `--sync-anyway`.

## Exit statuses

| Status | Meaning | Set by |
|---|---|---|
| `converged` | Zero Medium+ findings on the final pass | Step 3 clean exit (after the blind re-audit) |
| `no-progress` / `stable` / `cycling` | A canonical non-clean convergence exit (`references/shared/convergence-and-severity.md`) | Step 3 loop boundary |
| `BUDGET_EXHAUSTED` | `--budget-minutes` expired; current iteration's writes finished, then exit | Step 3 budget exit |
| `NEEDS_EVIDENCE` | A required bundle, strict parser, independent review, empirical runner or receipt is unavailable | Steps 2–6 |
| `BLIND-AUDIT-DISSENT` | Step 6 blind re-audit still finds corroborated Medium+ after one extra iteration | Step 6 |
| `BLOCKED` | Ownership, authority, or required coordinated changes prevent promotion | Steps 1–6 |
| `SHADOWED` | The target is not the precedence winner for its name; content work withheld | Step 1 / Pass B |
| `rebuild withheld: N High findings remain` | Step 7's rebuild withheld (`--sync-anyway` overrides) | Step 7 gate |
| `DEGRADED` | Two or more post-sync outcomes did not land; content work stands but registration state is not known-good | Step 7.7 tally |
| routing `indexed` / `stale` / `unroutable` | Per-agent registry verdict | Step 7 routing verify |
| smoke `ready` / `off-script` / `failed` / `blocked` | Isolated prompt probe result (`ado_tools.py smoke`) | Step 6 |
