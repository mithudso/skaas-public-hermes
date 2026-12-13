# Digest mode — worked example

Source: `mongodb-collation` (184 lines). Scored against SKILL.md §1: no index (false
— headers are specific and there's a numbered footnote list), undifferentiated
provenance (false — every claim cites a named MongoDB Manual page), one size only
(true, the only sign that applies), prose links not a graph (false — `→
mongodb-expert (references/deep-mongodb-mql-query-optimizer.md)` is already a real
target), scope drift (false — tightly scoped to collation). Score: 1/5. Not a dump;
digest mode is the candidate.

## The gate

Checked first, before writing anything: does a consumer exist? `mongodb-collation`
is a `mongodb` hub spoke referenced by sibling skills' SKIP clauses (`mongodb-expert`,
`mongodb-atlas-expert`), and MongoDB-family skill bodies are within
`gen-prose-index.mjs`'s corpus roots for semantic search. Both hold, so proceed. If
neither had held, this section would end here with "nothing to do."

## What went wrong the first time, uncorrected

An earlier full-mode conversion attempt (documentation error, not shipped) produced
this for the collation-document fact:

```
- The collation document's only required field is `locale`; every other field
  (caseLevel, caseFirst, strength, numericOrdering, alternate, maxVariable,
  backwards) is optional... [cited: Collation; cursor.collation(); Collation
  Locales and Default Parameters]
```

Two defects: the actual JS schema block never appears, only a paraphrase of its
field names, and the three citations are bare names, not the manual URLs a reader
would need to actually go verify them. Digest mode's rules exist specifically to
not do this again.

## Corrected: `llms-facts.txt` (excerpt, code and citations preserved)

````
verified-as-of: 2026-07-15 (source: mongodb-collation SKILL.md)

The collation document's only required field is `locale`; every other field is optional and may carry locale-specific defaults:
```javascript
{
  locale: <string>,          // REQUIRED (e.g. "en_US"); "simple" = binary
  caseLevel: <boolean>,      // default false
  caseFirst: <string>,       // "upper" | "lower" | "off"
  strength: <int>,           // ICU comparison level 1-5, default 3
  numericOrdering: <boolean>,// default false
  alternate: <string>,       // "non-ignorable" | "shifted"
  maxVariable: <string>,     // "punct" | "space"
  backwards: <boolean>
}
```
[cited: MongoDB Manual: Collation, https://www.mongodb.com/docs/manual/reference/collation/]

Strength 1 or 2 makes a string comparison case-insensitive; 3 (default) is case- and diacritic-sensitive. [cited: MongoDB Manual: Case-Insensitive Indexes, https://www.mongodb.com/docs/manual/core/index-case-insensitive/]

numericOrdering:true compares numeric strings as numbers ("10" > "2"); the false default compares them as strings. [cited: MongoDB Manual: cursor.collation(), https://www.mongodb.com/docs/manual/reference/method/cursor.collation/]
````

The schema is a fenced block, byte-identical to the source, not retyped as prose.
Every citation carries the URL the original footnote pointed to, not just its name.
The freshness stamp is the file's first line, not dropped.

## Corrected: `llms-small.txt` (budget digest)

```
verified-as-of: 2026-07-15

Collation: locale-aware string comparison/ordering, default locale:"simple"
(binary, case-sensitive). strength:1 or 2 = case-insensitive; numericOrdering:true
fixes "10" sorting before "2". Collation is set at collection/index/query level and
inherits down — the query's effective collation must exactly match the index's or
the index is silently skipped. Views do NOT inherit the source collection's
collation. Full schema, all citations, and the views/anti-pattern detail:
mongodb-collation SKILL.md.
```

Note the last line: the digest doesn't try to be self-sufficient on every edge
case — it names the one place (the source `SKILL.md`) to go for the parts it
compressed away, rather than silently implying it's the whole story.

## What digest mode does not produce here

No `llms.txt`, no `llms-full.txt`. `mongodb-collation`'s frontmatter (`whenToUse`,
`keywords`, `description`) is already the index a caller routes on; its `SKILL.md`
body, code blocks and all, is already the full file. Building either would be a
second, competing copy of something that already exists and is already correct.

## What this bought, concretely

Two things, neither available before: `mongodb-expert` can now cite one collation
fact by anchor instead of pointing at the whole 2,200-token file, and
`gen-prose-index.mjs`'s embedding pass has an atomic per-claim unit to index
instead of one large prose chunk — both real only because the two gate conditions
above actually held for this file. On a well-cited skill with no such consumer,
running this mode would produce the same two files with the same fidelity, and
they would simply sit unread.
