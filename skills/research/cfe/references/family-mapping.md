# Mapping a family

`${HERMES_SKILL_DIR}` is the directory of the `cfe` skill. This file covers Steps 1 to 3 of a run: the frame, the inventory and the gap set.

## The five neighborhoods

The map must cover five neighborhoods, or the gap set leans toward whatever you thought of first. Name concepts for each. Do not score yet.

| Neighborhood | Probe questions | Example for "vector databases" |
| --- | --- | --- |
| Parent (super-domain) | What is this a special case of? Which field owns it? | AI datastores; information retrieval |
| Siblings | Same parent, same level: the alternatives and peers | knowledge graphs; inverted-index search; feature stores |
| Children (sub-concepts) | What does it break into? | HNSW; IVF-PQ; hybrid search; quantization; metadata filtering |
| Adjacent (cross-over) | Which neighboring fields touch it here? | embedding models; RAG orchestration; re-ranking; evaluation harnesses |
| Frontier (emerging) | What is new, contested or rising in the last 12 to 18 months? | late-interaction retrieval; GPU-native indexes; learned indexes |

Rules for the map:

- Name 5 to 12 candidates per neighborhood. Five is the floor, and a frontier can only be called saturated on a map that met it.
- Aim for MECE within a neighborhood. Overlapping candidates waste scoring.
- A concept that belongs to more than one neighborhood is cross-cutting. Flag it: it often scores high on Interest because of its fan-out.
- Never leave the frontier empty. If you cannot name frontier concepts from memory, that is a signal to let the research surface them and to re-expand (Step 7).
- Write 5 to 10 competency questions: what a person who knows this family well could answer. Each question must later resolve to a covered concept or a gated claim.

Write the map to `research/cfe-<slug>/family.md`:

```markdown
# Family: <subject>
Round 0. Date: <date>

## parent
- <candidate> : <one line>
## siblings
## children
## adjacent
## frontier

## Competency questions
| # | question | resolved by |
| --- | --- | --- |
| 1 | <question> | (filled later: a concept, or a claim id) |
```

## Inventory: what do we already have

Tag every candidate before scoring. The evidence is local and cheap to read:

- Finished research runs: `python3 ${HERMES_SKILL_DIR}/scripts/cvs_check.py coverage research/INDEX.md --json` tags each run `HAVE` (closed as COMPLETED and no older than 90 days), `STALE` (COMPLETED and older), or `GAP` (closed with another status). A run that was never closed has no row and is not seen: close it with `finish` or leave it out of the evidence. If the file does not exist, no run was ever closed: every candidate that is not covered by an installed skill is a gap.
- Installed skills: `hermes skills list`, and the skill folders themselves for names that match.
- The user's own materials, if they named some.

Tags:

- **HAVE**: a fresh skill or finished run covers the concept. It is not a gap, unless a child sub-angle is missing, in which case the child is the gap and not the parent.
- **STALE**: covered, but the run is older than 90 days, or the skill depends on volatile facts that have since moved. A refresh gap: the Novelty axis is scored as the risk that the coverage has decayed.
- **GAP**: nothing covers it.

Two rules keep the tags honest:

1. **Expand aliases before tagging GAP.** For each candidate with no hit under its main name, search two or three variants: the long form of an abbreviation, the plural, the common synonym. Prefer distinctive multi-word variants. A short token matches inside unrelated words ("RAG" inside "storage"), so a short token alone is no evidence.
2. **Only a strong hit counts.** A strong hit is a skill name, run topic or run slug that contains the whole multi-word concept (or an alias of it), confirmed by reading the name. A word that merely overlaps is a weak hit: it never makes a candidate HAVE. When in doubt between HAVE and GAP, open the skill or the run and read what it covers.

Record the evidence for each tag in the inventory table so that the next round does not repeat it:

```markdown
| candidate | tag | evidence (a skill name, a run slug and date, or "none found; aliases tried: ...") |
| --- | --- | --- |
```

## The gap set

`GAPS = family - HAVE`. It holds every GAP and every STALE candidate, plus the frontier names. Frontier names that are not yet in the inventory are tagged `GAP` and keep `"neighborhood": "frontier"`. Nothing in the gap set is dropped silently: Step 4 scores all of it, and a skip is logged with its reason, because the logged skips are what later prove that the frontier was explored and not skimmed.

## Dedup before any research

Coverage can change during a run: research of one cohort may fill what a later cohort planned. Before dispatching a concept, confirm it is still a gap: check `research/INDEX.md` and the skills for the concept and its aliases again, for that concept only. Do not rescan the whole inventory in the middle of a run.
