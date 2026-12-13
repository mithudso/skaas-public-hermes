# Run state, resume and the report

`${HERMES_SKILL_DIR}` is the directory of the `cfe` skill.

## The run folder

A cfe run keeps its state in files, so that a stopped run resumes and a finished run can be audited. The folder is `research/cfe-<slug>/` under the workspace. The slug is the subject in lower case letters, digits and hyphens. Values that you put into commands go in single quotes, and a name that came from a page is rewritten as plain words first: an unquoted address or name can run a command (see "Shell safety" in the evidence contract of the `dr` skill).

| file | holds |
| --- | --- |
| `LOCK` | who runs this folder and since when. Made by `cvs_check.py lock`. |
| `state.json` | `status`, `round`, `phase`, `updated`, the options of the run (`threshold`, `maxRounds`, `dryRun`, budget) |
| `family.md` | the map of five neighborhoods, the inventory table, the competency questions |
| `scores.json` | the scored gaps, with decisions, in queue order |
| `rounds.jsonl` | one line per cohort: round, cohort, concepts researched and failed, claims gated, new child concepts |
| `report.md` | the final report |

The `dr` runs of the cohorts are separate folders next to this one: `research/<slug>-c<n>/`.

## Lock

At the start: `python3 ${HERMES_SKILL_DIR}/scripts/cvs_check.py lock research/cfe-<slug> --holder '<a label that is unique to this session, such as its session id>'`. The label is required. Exit 0 means that you hold it. Exit 1 prints `LOCK-HELD`: another session works on this family (a second session that picked the same label is held too). Report that and stop. A lock goes stale after two hours, so at the start of each round renew it with the same command and `--renew`; it exits 1 when the lock is gone or is another session's, and then you stop. A lock older than two hours is taken over, and the output says so. At the end, on every exit: `python3 ${HERMES_SKILL_DIR}/scripts/cvs_check.py unlock research/cfe-<slug> --holder '<the same label>'`.

## Checkpoint and resume

Write `state.json` after every step that changes the plan: the map, the inventory, the scores, each cohort, each round. A step is complete only when its file is written.

On start, if `state.json` exists, the run is resumable. Ask once, with `clarify`, whether to resume or to start fresh. The default is to resume. Resume at the phase that `state.json` names: read `family.md` and `scores.json`, read `rounds.jsonl` to see which cohorts finished, run `dr_gate.py status` on a cohort folder that was interrupted (the `dr` skill resumes its own run with `init` on the same folder), and go on from there. For a fresh start, release your own lock first (`cvs_check.py unlock`), move the old folder to `research/cfe-<slug>-<date>/` (it is kept, not deleted) and the old cohort folders `research/<slug>-c<n>` to `research/<slug>-<date>-c<n>`, so that a new run cannot meet an old cohort (`dr_gate.py init` refuses a folder that holds another topic, and resumes one that holds the same topic: look at its `resumed` field), and take the lock again on the new folder. Never move a folder whose lock another session holds.

A cohort that was interrupted is resumed, not restarted: its sources and gated claims are kept.

## dryRun

With `dryRun`, run Steps 0 to 5: the lock, the map, the inventory, the scores, the queue. Write the files and report the plan: how many concepts would be researched, in how many cohorts, what the threshold excludes, and which concepts are STALE. Research nothing and install nothing. Close with the status `DRY-RUN`. On an unfamiliar subject a dry run first is recommended, so that the user approves the scope before the spend.

## Optimization of what changed

After the last round, for each skill that the run created or changed, run the `skill-optimizer` skill if it is installed: it checks the description, the routing and the evals. After any rewrite by an optimizer run `render` of the `dr` skill again over the changed files: every factual sentence keeps its claim id. If `skill-optimizer` is not installed, run `hermes skills list` and open every file that the skills name, and say that the deeper audit was not run.

If the budget stopped the run (`BUDGET_EXHAUSTED`), skip this step and list it as owed work.

## The report

The reply to the user, and `research/cfe-<slug>/report.md`. Eight sections, in this order. Give the full path of every file that you name.

```
1. Status
   <status> and the reason. Rounds used of the cap, cohorts, wall time, the options that you used
   (threshold, maxRounds, budget). For BUDGET_EXHAUSTED, the unresearched queue (below).

2. The map
   Subject, then the candidates of the five neighborhoods (counts, and the names of the cross-cutting
   ones), then the competency questions and how each resolved.

3. Coverage
   Before the run: HAVE, STALE, GAP counts. After the run: what changed.

4. Scored candidates
   The ranked table: concept, rel, use, nov, int, via, cvs, decision, one-line reason. Every skip
   appears with its rule. The output of `cvs_check.py check` (it must pass).

5. Research done
   Per cohort: run folder, concepts researched and failed, claims gated and dropped, sources and
   origins, disagreements found, who reviewed the claims and the prose (the labels), any floor that
   was waived and why. Installed hub skill and the reference files added to it.

6. Saturation evidence
   The rate of each round, the evidence that each empty round was harvested from, the blind gate
   result (or "blind gate: in-context"), the verdict and which condition ended the run.

7. Hand-offs and gaps
   Concepts that failed and why. Corroborated gaps that remain open (for SATURATION-DISSENT, the list).
   The unresearched above-threshold queue with scores, for BUDGET_EXHAUSTED, and the advice to re-run.

8. Not verified
   What was not checked: sources that were incomplete, the skills that the optimizer did not see,
   facts that are volatile and their dates.
```

## Quality rules

1. **A skip is evidence only with its reason.** Record the score and the reason of every candidate.
2. **Saturation needs a measured rate.** "I ran out of ideas" is not a stop condition.
3. **An empty round must be grounded in evidence of the run.** Memory alone is not a probe.
4. **Budget exhaustion is not saturation.** Say which it is.
5. **The map bounds the result.** Coverage saturation says nothing about concepts the map never named. Say so.
6. **Do not research what you already have.** Dedup against coverage before every cohort.
7. **Scores come from the script.** `cvs_check.py apply` and `check` compute and verify them, and the report quotes them. Round rates are plain division, written out with their numbers.
