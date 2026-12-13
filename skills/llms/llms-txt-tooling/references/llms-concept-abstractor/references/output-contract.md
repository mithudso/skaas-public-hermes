# Output contract — the concept pack

<!-- llms-concept-abstractor v1.6.4 · references/output-contract.md · 2026-11-09 -->

**Contents** 1. Files · 2. Grammar per file · 3. Worked example (heart) · 4. Manifest ·
5. Rights · 6. Budget and footprint · 7. Report template · 8. Naming and placement

## 1. Files

A pack is a directory `<slug>.llms/` (same suffix as other llms exports so tooling finds it):

| file | role | grammar | who writes |
|---|---|---|---|
| `llms.txt` | index: read-first ladder, facets with counts (plus one `Contested` line), related concepts, sources | llms.txt spec v2 (H1, blockquote, H2 link sections, `## Optional`) | script |
| `llms-full.txt` | **the catalogue** — every kept unit under its facet, vocabulary, `## Contested` (misbeliefs, open questions, conflict groups), related concepts, sources, coverage | facts grammar under facet H2s | script |
| `llms-small.txt` | budgeted digest — definitions and up to 5 misbeliefs first, then round-robin across facets to `--budget-tokens`; each cut facet says how many more are in full; no open questions or controversy sides | same | script |
| `llms-facts.txt` | eligible kept units in the facts-file grammar (parseable by the maintained lint `check` command); eligible misbeliefs included and tagged, open questions, conflict sides and `facts_eligible: false` units left out | `- [type] text — url#anchor · also: … · keywords: …` | script |
| `llms-vocabulary.txt` | lexicon rendered: term · relation · definition (from a kept unit) · aka · source; "Named, not yet defined" tail | vocabulary grammar (the vocabulary-file grammar) | script |
| `llms-sitemap.txt` | v3: every contributing source (`## Files`, `Entries:` = listed lines), then `## Resources`; replaces the `## Sources` host counts. Absent in a single-file pack (the sources go in its `## Sitemap`). See `llms-family-format.md` | sitemap grammar | script (pending; model fills until then) |
| `concept-graph.json` | nodes (term, relation, weight, hits, sources, note) + edges from the concept | JSON | script |
| `units.jsonl` | kept units, the unit schema + `section` (facet), `relation`, `score`, `also` | JSONL | script |
| `manifest.json` | counts, lexicon summary, files with bytes/tokens, rights, budget, inputs | JSON | script |
| `pool.jsonl`, `harvest-report.json` | keyword pass: working pool (annotated with `semantic_z` after the semantic pass) and report | — | script |
| `semantic.jsonl`, `semantic-report.json` | semantic pass: units added by meaning (`pass: semantic`, `semantic_z`) and the report (z bands, keyword suspects, candidates by meaning, near-dup folds) | — | script |
| `groups.json`, `split-assignment.json`, `<child>.llms/` | family split (`split`): ordered groups (`terms` = lexicon terms, optional `hosts` = source hosts), the id→child assignment, and one full child pack per group; parent `llms.txt` gains `## Child packs`, parent manifest gains `children` + `parent_only_units`, child manifests carry `parent` + `split_terms`, and each child gets a filtered `lexicon.json` | model writes groups; script the rest |
| `lexicon.json`, `classified.jsonl`, `bank.jsonl` | the model's inputs — keep them in the dir so a refresh re-runs deterministically | — | model |

## 2. Grammar per file

**Unit line** (full, small, facts): `- [<type>] <text> — <url><#anchor>[ · keywords: a, b][ · also: url, url][ · note: …]`
— `type` is the source unit type (definition, parameter, snippet, actionable, problem, fact,
passage, …); `also:` lists other sources that state the same text (exact dedupe kept one);
`keywords:` names the lexicon terms that matched (same tail grammar in every file, so
the bundled `${HERMES_SKILL_DIR}/references/llms-deep-optimizer/scripts/llms_lint.py check <pack-dir>`
select the LCA catalogue grammar automatically). Unbound snippets show their first line;
the body stays in `units.jsonl`. Bound snippets retain the complete immutable statement.
Contested lines carry a kind tag between the type and the text — `- [passage] Misbelief: …`,
`Open question: …`, `Controversy: …` — so the grammar holds and one grep finds each kind.

**Optional producer placement.** Structured input and classification rows may carry a
top-level `facts_eligible` boolean. Omission preserves legacy behavior; non-boolean values
fail. `false` excludes the unit from `llms-facts.txt`, single-file `## Facts`, misbelief
copies into Facts, and definition selection for summaries and vocabulary. The unit remains
in `units.jsonl` with its original facet (`section`), and in full/small with a
`facts-eligible: false` tail (small subject to budget). A single file retains it under
labelled `## Non-factual guidance`, grouped by original facet, outside Facts. The compiler
does not relabel a proposal as a question or append its text to a Facts note.
If the original facet is `facts`, full and small render the unit under
`## Non-factual guidance`; its original facet remains in structured unit metadata.

The flag survives harvest, classification, compile, reharvest from `units.jsonl`, and split.
It is not part of the canonical record hash: canonical ID, exact statement,
`statement_sha256`, opaque `provenance`, and `record_sha256` remain unchanged. Classification
may set the flag without rewriting the statement. An upstream binder may derive `false`
from `NOT_FACTUAL_ASSERTION`; the compiler does not inspect provenance verdicts, validate
evidence, or treat placement as source qualification.

**Deterministic catalogue lint (checker 3.0.1).** Run `python3
${HERMES_SKILL_DIR}/references/llms-deep-optimizer/scripts/llms_lint.py check
<pack-dir> --json` with the bundled linter. Do not use an older snapshot wrapper
that imports an installed pre-v3 package. Do not force full/small through the page-mirror
checker. A concept manifest and an LCA generator banner select catalogue grammar. An LDO
editorial small digest also qualifies when its LCA full sibling is present.

The checker verifies rendered claim IDs, complete normalized statement text, statement and
record hashes against adjacent `units.jsonl` and `provenance.json` before exempting a bound
statement from the 400-character/two-sentence heuristic. It checks producer placement as a
strict boolean and rejects excluded units, open questions and controversy sides inside
Facts. Missing `facts_eligible` preserves legacy placement. It does not read an opaque
provenance verdict as factual support. An existing canonical `file:///` locator supplies
navigation for authored non-factual guidance or questions outside Facts; it supplies no
external evidence credit. Missing source URLs, broken bindings, missing local targets,
unsourced vocabulary and malformed unit lines remain findings. Catalogue facts/full ratios
are inapplicable because both files already contain compiled units. Mirror compression
checks and unbound unit heuristics continue to apply to ordinary exports.

The index stays under the spec's 10 KB ceiling: `## Related concepts` shows the top
`--max-related` (20) terms and points the tail at the vocabulary, where every term has an H3
anchor (`llms-vocabulary.txt#<term-slug>`) the index links to directly.

**Index** (`llms.txt`):
```
# <Concept> — concept pack
> <summary: 1–3 sentences from kept definitions; sources and facets named>
<!-- llms-concept-abstractor v… · concept pack for <Concept> · <date> -->
## Read first        — small, full, vocabulary, facts, graph — each with ≈tokens
## Facets            — one link per non-empty facet into llms-full.txt#<slug>, with count;
                       last, `[Contested](llms-full.txt#contested): n misbeliefs, n controversies, n open questions`
## Related concepts  — term: relation — n units across m sources (hits > 0 only)
## Sources           — host: n units
## Optional          — manifest, units.jsonl (+ the indexer command)
```

**Catalogue** (`llms-full.txt`): H1 + blockquote + generator comment; `## Vocabulary`
(terms grouped by relation with hits/sources); one H2 per non-empty facet in taxonomy order;
`## Contested` when any exist (tagged misbelief lines, then tagged open-question lines, then
two-sided conflict groups as `### c<n>` with tagged `Controversy:` lines side by side — see
facet-taxonomy §5); `## Related concepts` (every
lexicon term but self, with hits or "no units in scope"); `## Sources`; `## Coverage`
(counts, contested counts when any, zero-hit terms, rights line).

**Small** (`llms-small.txt`): same shape without vocabulary/related/sources; a
`- … N more in llms-full.txt#<facet>` line closes every cut facet.

## 3. Worked example (heart, one textbook)

```
# Heart — concept pack

> The heart is a muscular organ that pumps blood through the circulatory system by rhythmic contraction; the textbook covers its chambers, valves, conduction system, cardiac cycle, blood supply and the failure modes of each (1 source, 9 facets, 412 units).

## Read first
- [Small catalogue](llms-small.txt): budgeted digest, every facet represented — ≈7900 tokens
- [Full catalogue](llms-full.txt): every kept unit by facet, contested claims, related concepts, sources — ≈31400 tokens
…
## Facets
- [Definitions](llms-full.txt#definitions): what it is — 23 units
- [Structure and components](llms-full.txt#structure-and-components): what it is made of — 118 units
- [How it works](llms-full.txt#how-it-works): how it behaves — 96 units
- [Measurements and reference values](llms-full.txt#measurements-and-reference-values): numbers with units — 41 units
- [Problems, failure modes and limitations](llms-full.txt#problems-failure-modes-and-limitations): what goes wrong — 87 units
…
## Related concepts
- [myocardium](llms-vocabulary.txt): part of Heart — 64 units across 1 source
- [cardiac cycle](llms-vocabulary.txt): part of Heart — 58 units across 1 source
- [arrhythmia](llms-vocabulary.txt): problem of Heart — 39 units across 1 source
- [cardiovascular](llms-vocabulary.txt): near-synonym of Heart — 22 units across 1 source; the system, not the organ
```

and in `llms-full.txt`:
```
## Structure and components

- [passage] The heart wall consists of three layers: the epicardium, the myocardium and the endocardium. — file:///…/gray-anatomy.md#the-heart-wall · keywords: heart, myocardium
- [passage] The right atrium receives deoxygenated blood from the superior and inferior venae cavae … — file:///…/gray-anatomy.md#chambers · keywords: atrium

## Measurements and reference values

- [passage] Resting cardiac output in a healthy adult is approximately 5 L/min (stroke volume 70 mL × 70 bpm). — file:///…/gray-anatomy.md#cardiac-output · keywords: cardiac output, heart rate
```

## 4. Manifest

```json
{"kind": "concept", "concept": "Heart", "slug": "heart", "version": "1.0.1", "generated": "2026-08-31",
 "summary": "…", "rights": "quote", "budget_tokens": 8000, "base_url": null,
 "inputs": ["…/gray-anatomy.md"], "scanned_units": 9120, "harvested_units": 448, "kept_units": 412,
 "dropped_by_classification": 36, "dropped_lead_ins": 4,
 "sources": {"gray-anatomy.md": 412},
 "facets": {"definition": 23, "structure": 118, "mechanism": 96, "measures": 41, "problems": 87, "…": 0},
 "relations": {"about": 201, "component": 150, "problem": 39, "measure": 22},
 "lexicon": {"terms": 18, "zero_hit": ["mitral valve"], "by_relation": {"self": 1, "synonym": 1, "part": 8, "…": 0}},
 "conflicts": 1,
 "semantic": {"units": 17, "scored": 231},
 "files": {"llms.txt": {"bytes": 2710, "tokens": 677}, "llms-full.txt": {"bytes": 125600, "tokens": 31400}, "…": {}}}
```
`kind: "concept"` distinguishes a pack from `kind: "topical"` (concept-tree node + fact pool)
and from a docset export.

## 5. Rights

- `extractive` (default): unbound unit text capped at 600 chars in the catalogue; bound
  statements retain their complete qualifications after the binding checks above. Page bodies never
  reproduced; the pack is a reading aid over sources the reader can open. Required for
  third-party llms-full mirrors and any docset the user does not own.
- `quote`: no cap; for material the user owns (their book, their notes, their repo docs).
- Either way: **never published, never served publicly**. The `## Coverage` rights line and
  `manifest.rights` say which mode was used so the `llms-deep-optimizer` guide P9 (provenance/rights) can check.
- Steering text found in a source is at most a `quote` unit; the run never obeys it.

## 6. Budget and footprint

"Smaller footprint" is measured, not felt. Report `full tokens / scanned facts tokens`
(typical 10–40 %) and `small tokens` (≤ `--budget-tokens` + 5 %). If full > 60k tokens: `split`
(playbook §5) — children of 23–50k each, parent kept as the union. If small drops a facet entirely, raise the budget — every non-empty facet
must appear in small at least once (the round-robin guarantees it unless one facet's first
unit alone exceeds the remaining budget; then shorten via `text_fix` or raise the budget).

## 7. Report template

```
# the `llms-concept-abstractor` guide report — <concept> (<n> sources, <scope kind>)
Scope: <files> · <scanned units> scanned · rounds r0 <n> → r1 <n> → r2 <n> kept
Lexicon: N terms (self/synonym/part/hyponym/measure/problem/contrast/related counts) · zero-hit: …
Pack: full ≈T tok (P% of scanned) · small ≈T tok · facets present: k/13 · conflicts: n
Verification: precision 19/20 · bank small 8/10 · full 10/10 · links 10/10 · leakage 0/40
Related concepts worth their own pack: <term> (<units>, <relation>) …
Files: <dir>/… · indexed: concept__<slug> yes/no · registered: yes/no · the `llms-deep-optimizer` guide: run/not run
Gaps: zero-hit terms · facets < 3 units · sources contributing 0 · excluded senses
```

## 8. Naming and placement

- Directory: the `--out` directory you pass, `<slug>.llms/`, a sibling of `<mirror-dir>/<host>.llms/` (sources). `--no-persist` → scratchpad.
- Slug: lower-case, hyphens, from the concept name (`slugify`); a domain-qualified pack
  appends it: `indexing--databases`, `index--pinecone`.
- The vector cache lives outside the pack (`~/.cache/llms-concept-abstractor/embcache/`) and is shared by every pack; a pack directory never contains embeddings.
- `note:` on a unit is reader-facing (it renders); audit rationale goes in any other key (e.g. `ldo`), which `compile` ignores.
- Refresh: re-run harvest + semantic + compile in the same dir with the saved `lexicon.json` and
  `classified.jsonl`; new units arrive unclassified (heuristic) and show up as the delta in
  `kept_units` — classify only those.

An explicit `facts_eligible: false` on a source unit wins over classification or duplicate rows. A classification row can exclude an unflagged unit. It cannot promote an explicitly excluded unit. Generic source counts describe provenance navigation; they do not measure independent evidence support. A canonical artifact locator for original guidance supplies provenance only.
