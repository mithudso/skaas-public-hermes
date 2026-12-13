# Eval gate (Step 6.3)

Every run reports eval results. A run without them cannot exit `converged`. It exits `EVALS-MISSING`. This gate reuses Pass F (evals exist), Pass H (trigger eval) and the `deep-eval-optimizer` hand-off (a `misc-catch-all` spoke; `deep-eval-optimizer` where that alias is installed). It adds no parallel harness.

## Functional file schema

Use an object with `skill_name` and an `evals` array. A top-level case array is
not this format. Start with the shape below, then author at least 2–3 distinct,
realistic cases. Use unique IDs and authorized fixture paths. Write each `prompt`
the way a user would phrase the request, and do not quote the skill's own rule
text in it. Word each assertion's `check` so that it is clear whether it reads
files that exist before the case runs or the output of the run; that decides its
grading level (step 3 below). `expected_output` is an author reference; withhold
it from the blind judge. An empty `files` array means the case needs no input fixture.

```json
{
  "skill_name": "example-skill",
  "evals": [
    {
      "id": 1,
      "name": "missing-input",
      "prompt": "Turn my completed migration into a reusable procedure, but I have not supplied its artifacts.",
      "expected_output": "Identify the missing source artifact before making claims about the completed migration.",
      "files": [],
      "assertions": [
        {
          "name": "source-required",
          "type": "negative",
          "check": "Does not invent migration steps or claim it inspected an absent artifact."
        }
      ]
    }
  ]
}
```

## What runs, in order

1. **Ensure files exist.**
   - `<target>/evals/evals.json`: at least 2–3 realistic cases with verifiable `assertions`, in the Step 2.3 schema.
   - `<target>/evals/trigger-eval.json`: 20 queries (10 positives, 10 near-miss negatives), derived from the scoped source corpus (`references/corpus-scope.md`) per Pass H.

   If a file is missing, Step 5 creates it per Step 2.3, Pass F and Pass H. Under `--read-only` (no writes) or `--meta` (Pass F skipped), do not create it: report it as `missing (proposed)`.
2. **Trigger eval.** Use the final iteration's Pass H result. If the target harness's native trigger runner produced observed activations (Pass H step 4; skill-creator `run_eval` is one such runner), its level is `measured`; otherwise it is `predicted`. The harness runs on the final iteration or when `--eval=measured` is passed, with two exceptions:
   - Under `--read-only`, it does not run, because it writes files.
   - Under `--max-iter=1 --no-sync`, it runs only with `--eval=measured`. An orchestrator that wants measured rates passes `--eval=measured` on its last call.

   If Pass H did not run in the loop (`--meta` without `--eval`), run it once at `predicted`.
3. **Behavior evals.** Grade every assertion of every case in `evals/evals.json`. What the assertion is about decides its level; its `type` does not:
   - It reads only files that exist before the case runs (the skill's own files, or the case's fixture files as shipped): check it with a script or command (`python3`, `jq`, `wc`). Level `static`.
   - It is about what running the case produces (the report, the exit status, files the run writes or must leave untouched): `/skill-optimizer` does not execute cases, so a blind subagent predicts the outcome from the skill's text. It receives only the case `prompt` and `files`, the final `SKILL.md` and `references/`, and the assertion text. Level `predicted`. When the skill's text does not settle the outcome, the verdict is `underdetermined`: it counts as not passed, and the report says whether the skill text or the assertion wording has to change.
   - `/skill-optimizer` never runs `deep-eval-optimizer` itself: `deep-eval-optimizer --run` rewrites the skill's evals, edits `SKILL.md` for the answer-leakage and dead-instruction fixes, and commits when the target repository's delivery policy allows, which would bypass Step 6 verification. If `--eval=measured` is passed or the caller asks for measured behavior rates, report the behavior row at `static`/`predicted` and add the follow-up command `deep-eval-optimizer <skill-path> --run --eval-type=functional` to the report, to run after `/skill-optimizer` exits.
4. **Report** both rows of the Step 8 eval results table (`references/report-format.md`). If the behavior evals used more than one level, give the count per level. Under `--meta` the behavior row is `n/m static`, where `m` counts only the assertions that read files existing before the case runs; list the others as `not graded (--meta)`.

## Status rule

| Situation | Exit status |
|---|---|
| Both eval files exist, trigger and behavior evals ran, every threshold met | normal (`converged` etc.). A `predicted` trigger row is limited evidence: label it so and do not call trigger accuracy measured (SKILL.md Quality bar). `converged` describes the findings, not the evidence level |
| An eval file is missing after Step 5, or the trigger or behavior evals could not run at any level | `EVALS-MISSING` |
| `--read-only` or `--meta` and a file is missing | `EVALS-MISSING` (proposed file in the diff preview) |
| Evals ran and a threshold missed (pos < 9/10, fp > 1/10, or a behavior assertion failed or was `underdetermined`) | `EVALS-BELOW-THRESHOLD`, with the miss as a finding in the report: High when a trigger rate misses by 20 percentage points or more (SKILL.md Step 4), Medium otherwise. Step 6.3 runs after the loop, so it does not loop back. A High finding withholds the Step 7 rebuild. A trigger miss inside the loop is Pass H's own finding and follows the loop rules |

Under `--meta`, run the existence check, the predicted trigger eval and the static assertions only. Run the measured harness only when `--eval` or `--eval=measured` is passed.
Orchestrators that pass `--max-iter=1 --no-sync` still get the gate on each iteration. `EVALS-MISSING` and `EVALS-BELOW-THRESHOLD` tell them the run did not converge.

`EVALS-MISSING` and `EVALS-BELOW-THRESHOLD` replace only `converged`. If another non-clean status applies (for example `BLIND-AUDIT-DISSENT` or `BUDGET_EXHAUSTED`), report that status and append the eval status with `+` (`references/flags-and-statuses.md`, "Precedence when several apply").
