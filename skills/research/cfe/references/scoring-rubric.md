# Concept viability score (CVS)

`${HERMES_SKILL_DIR}` is the directory of the `cfe` skill. Every candidate in the gap set is scored on five axes of 0 to 5, and the axes become one number. The point is that the decision to spend a research run on a concept can be audited: a reader can see why a concept was chosen and why another was skipped.

A program does the arithmetic. Fill in the five axes and a one-line reason for each row, and run `python3 ${HERMES_SKILL_DIR}/scripts/cvs_check.py apply research/cfe-<slug>/scores.json`. It computes every score, applies the hard gates and the threshold, writes the decisions back and sorts the rows into queue order. `check` verifies a file whose numbers were written by hand or by someone else. Never verify a weighted sum by eye.

## The five axes

### 1. Relevance (rel)

How close the candidate is to the core of the subject. Treat the subject as a query and the candidate as a document: how high would a good ranker put it? Distance in the map is a useful proxy: a child is closer than a concept three hops away.

- 5: a core sibling or child; anyone who works on the subject meets it constantly.
- 3: one domain away; clearly related, not central.
- 1: a distant cross-over; relevant only in edge cases.
- 0: shares a keyword and nothing else.

### 2. Usefulness (use)

How much real work would improve if the concept were known and skilled: decisions made better, errors avoided, time saved.

- 5: unblocks or de-risks frequent work where a mistake is costly.
- 3: clear value in a recurring but narrower situation.
- 1: nice to know; it rarely changes an outcome.

### 3. Novelty (nov)

How absent the concept is from the inventory. It is not how new the idea is to the world: a well-known concept with no coverage here scores high.

- 5: no skill, no run, no neighbor covers it.
- 3: partly covered; a sub-angle or a refinement is missing.
- 1: largely covered; it would be a marginal addition.
- 0: a duplicate of fresh coverage. The decision is SKIP.

For a STALE concept, score Novelty as the risk that the existing coverage has decayed: how much of it is likely wrong now.

### 4. Interest (int)

How likely the concept is to be used again and again, and to lead to more questions. Think of fan-out: does it connect to many other concepts?

- 5: a hub concept that spawns many children and invites exploration.
- 3: moderately generative; a few natural follow-ons.
- 1: terminal; learn it once and you are done.

### 5. Viability (via)

Whether the concept can be researched into something useful. Research needs three or more citable independent sources and a scope that fits one reference file. Penalize concepts that are too broad to saturate and ones that are too thin to source.

- 5: well documented, sources are abundant, the scope fits one file.
- 3: researchable, but the scope needs splitting or the sources are uneven.
- 1: speculative, proprietary or unbounded; research would struggle.
- 0: no public sources. The decision is SKIP, with that reason.

## Composite and gates

```
CVS = 0.25 * rel + 0.25 * use + 0.20 * nov + 0.15 * int + 0.15 * via        (0 to 5)
```

A concept must first be relevant and useful before novelty and interest matter, and an unviable concept cannot be researched however attractive it is.

- **Viability gate:** `via` of 1 or less is SKIP whatever the score. Research that cannot find sources is wasted budget.
- **Novelty gate:** `nov` of 0 is SKIP: it is a duplicate. Hard gates beat the threshold. A duplicate that slipped past the inventory can clear the threshold on score alone, and the gate is what stops it.
- **Threshold:** default 3.2. Raise it toward 3.8 to be selective when budget is tight; lower it toward 2.6 to cast a wide net on a subject that is little explored. The script accepts only that range.
- **Decisions:** `RESEARCH` (a GAP at or above the threshold), `REFRESH` (a STALE concept at or above it), `SKIP` (below the threshold, or a gate failed). Record the score and the reason of every candidate: a skip is saturation evidence only if it says why.

## Tie-breaking

When scores tie, the queue order is: higher viability first (a cheaper, surer win), then higher relevance (it keeps the family coherent), then higher interest (fan-out compounds later runs), then the name. The order governs the queue, not the decision. Group tied related concepts into one cohort so that they share sources.

## The score file

`research/cfe-<slug>/scores.json`:

```json
{
  "subject": "data observability",
  "threshold": 3.2,
  "rows": [
    {"concept": "Data contracts", "tag": "GAP", "neighborhood": "children",
     "rel": 5, "use": 5, "nov": 4, "int": 4, "via": 5,
     "reason": "core of the field; no coverage; specifications and vendor docs exist"}
  ]
}
```

Fields: `concept` (the name, unique), `tag` (`GAP` or `STALE`), `neighborhood` (`parent`, `siblings`, `children`, `adjacent`, `frontier`; optional), `cohort` (a label for concepts that share their best sources; optional), the five axes, and `reason`. The script adds `cvs`, `decision` and `rule`.

Commands:

| command | does |
| --- | --- |
| `apply <file> [--threshold T]` | computes `cvs`, `decision` and `rule`, sorts the rows, writes the file |
| `check <file>` | verifies recorded scores and decisions, the reasons and the order; exit 1 on any mismatch |
| `queue <file> [--cohort-size 8] [--json]` | prints the research queue in cohorts, and the skips with their rule |

Cohorts group the concepts that share their sources, so that one run can reuse what it has already read. The group is the row's `cohort`, or else its neighborhood. A group larger than the cohort size is split, and every part is processed. Groups are ordered by their best score.

## Worked example

Subject: data observability. Ranked by score (the output table is always ranked):

| concept | rel | use | nov | int | via | cvs | decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Data contracts | 5 | 5 | 4 | 4 | 5 | 4.65 | RESEARCH |
| OpenLineage and column lineage | 5 | 4 | 5 | 4 | 4 | 4.45 | RESEARCH |
| Data downtime SLOs | 4 | 5 | 4 | 3 | 4 | 4.10 | RESEARCH |
| Feature drift observability | 3 | 4 | 5 | 5 | 2 | 3.80 | RESEARCH (via 2 passes the gate) |
| Anomaly detection on metrics | 4 | 4 | 2 | 3 | 5 | 3.60 | RESEARCH |
| Semantic layer | 4 | 4 | 0 | 3 | 5 | 3.20 | SKIP (novelty 0: a duplicate) |
| General DevOps observability | 2 | 3 | 3 | 2 | 5 | 2.90 | SKIP (below 3.2) |

"Data contracts" and "column lineage" lead the queue. "Semantic layer" is a duplicate that slipped past the alias expansion into the scored set: its score of 3.20 clears the threshold, and the novelty gate skips it anyway. That is the gate's real job, the last defense against an inventory miss. "General DevOps observability" is relevant but below the threshold, a deliberate skip that is logged.
