# Templates

Three artifacts of a run. The scope file is written first and rewritten only when the boundary changes. The dossier and the report are compiled once, at the end, from claims that passed the final gate. The state of the run is the run folder itself (`manifest.json`, `sources/`, `claims/`, `verdicts.jsonl`): there is no separate state file to keep in step.

## 1. Scope: `research/<slug>/scope.md`

```markdown
# Scope: <concept>

IN: <one line: the concept's own mechanism, internals, history, variants, primary sources>
OUT: <one line: siblings, the parent domain, adjacent fields>
Neighbors that I expect to see (adjacent, hand off): <name>, <name>, <name>
Caps: maxPasses=6, budget=<none or minutes>
Started: <date>
```

## 2. Dossier: `research/<slug>/dossier.md`

Write it in plain prose, grouped by what the reader wants to know. Every factual sentence ends with the id or ids of the claims it rests on, in square brackets, as in `[slow-start-007]` or `[slow-start-007, slow-start-012]`. A sentence without a claim behind it does not go in. `render` checks the claim ids of the dossier and warns about a paragraph with a number and no id; it cannot see a fact that cites nothing and holds no number, which is what the blind prose check (`prose`) is for. The counts in the header lines are the one place where a number needs no claim; `render` may warn about them, and that warning can be ignored.

```markdown
# <Concept>: depth dossier

Run: <date>. Passes: <n>. Claims: <n> in scope, <n> adjacent (handed off), <n> dropped.
Verdict: SATURATED-DEPTH | BUDGET_EXHAUSTED | BOUNDARY-BREACH
Curve of new passages per pass: <n> <n> <n> ...

## Definition
## Mechanism
### <sub-part 1>
### <sub-part 2>
## History and how understanding changed
## Edge cases and failure modes
## Exceptions
## Disagreements
### <topic>: <side A> and <side B>
Both sides are stated with both ids in one pair of brackets, then what differs, which source is closer to the origin of the fact, and what would settle it.
## Primary sources
One line each: the address, what it is, which claims rest on it.
## What was not checked
Sources that were incomplete, claims that were dropped and why, questions that were not asked.
```

The claims behind each sentence, with their exact quotes and addresses, are in `research/<slug>/dossier-claims.md`, which `render --appendix` writes.

## 3. Report (the reply to the user)

```
Rabbithole: <concept>
Verdict: SATURATED-DEPTH after <n> passes (rates: 0.62, 0.31, 0.14, 0.03, 0.01)
Claims: <n> in scope passed the gate and review; <n> dropped; <n> adjacent handed off
Reviewers: claims by <labels, and whether any was the same session>; prose by <label> or none (<reason>)
Floor: met, or waived: <reason>
Sources: <n> (<n> origins, <n> primary); incomplete: <list or none>
Disagreements: <topic: side A and side B> or none found (searches run: <queries>)
Not checked: <list>
Dossier: <full path of dossier.md>
Run folder: <full path of research/<slug>>
Hand-off to cfe (adjacent concepts): <name>, <name>
Budget: <passes used of the cap> passes, <minutes> minutes
```

Report `BUDGET_EXHAUSTED` with the last rate and the questions that were not yet asked. Report `BOUNDARY-BREACH` with the adjacent concepts that took over the passes.
