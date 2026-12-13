# Evaluation: what llms files, indexes and CLAUDE.md facts save an agent

Evidence record. The measurement ran on Claude Code; paths and tool names below are those of that harness.

Date 2026-10-01. Source post: https://llms-explorer.com/blog/what-docs-llms-files-and-indexes-actually-save/
(scraped with Firecrawl 2026-10-01, published 2026-09-27). Raw data:
`<llms-explorer repo>/research/token-cost-2026-09/` (`results.jsonl`, `analyze.py`,
`questions.json`, `retrieval_hits.jsonl`, `gen_results.jsonl`), snapshot commit `e4e0a9e` (2026-10-01).

## Verdict

**Decision: (c), weighted to (b).** Push orientation and facts into context (CLAUDE.md), and keep
guidance about llms files as a zero-standing-cost skill, not as more CLAUDE.md text.

| Question | Answer | Confidence |
|---|---|---|
| Do repo agents open llms files when told to? | No. 1 read in 256 runs; 1 of 32 with an explicit pointer | High (about 85%) |
| Does CLAUDE.md in context cut cost on small repos? | Yes, 34-44% vs code only, CIs exclude zero, same sign in both repos, mechanism confirmed in the raw token counts | Moderate to high (about 75%) |
| Is the saving specifically from answer-bearing facts? | Not shown. Questions whose answers were not in CLAUDE.md saved as much (-45%) as ones that were (-43%); orientation (file roles) is a likely driver | Moderate: regex coverage, 12 runs per group |
| Would better guidance on which llms files to check (a) change repo-agent behavior? | Unlikely: the pointer test already failed 31 of 32, and the tested pointer named a digest with no facts, so (a) is under-tested, not refuted | Moderate (about 65%) |
| Do these results transfer to a global instruction file and large repos? | Unknown. The global file is policy text, not facts; the facts that matter are per repo | Low (about 40%) |
| Overall confidence in the recommendation | | Moderate (about 65%) |

## 1. Claim verification against the raw data

`python3 analyze.py` reproduces every table in the post (all 256 rows, 0 failed runs, 32 per condition,
16 per question). Bootstrap intervals recomputed independently (10,000 resamples of questions, seed 7) agree
with the post to within 1 point.

| Claim (post or brief) | Recomputed from the raw data | Status |
|---|---|---|
| CLAUDE.md loaded cut lookups 44%, comprehension 36% | G vs A: $0.0163 vs $0.0293 = -44% [-53, -35]; $0.0482 vs $0.0758 = -36% [-55, -13] | Confirmed |
| Brief says "36-44%" | Across G, H, I the range is 34-44% (lookup -44/-36/-37, comprehension -36/-34/-44). The post says 34-44% | Brief is a paraphrase of G only |
| Agent opened an llms file once in 256 runs | One run: id PX2, condition I, rep 2, reads `llms-small.txt` and `README.md`. C: 0 of 32. I: 1 of 32 | Confirmed |
| llms on disk saved nothing | C vs A lookup +11% [-19, +55], comprehension -6% [-30, +33]. C vs B (adds llms to docs) lookup +17% [-6, +53], comprehension +15% [0, +39] | Confirmed; point estimates lean costlier |
| Index did not pay on small repos | E vs A lookup -4% [-20, +16]; D vs A lookup +10% [-15, +44], D vs B +15% [-8, +45]; H made 1 index call in 32 runs; D and E made 40 and 42 | Confirmed |
| Cache writes were 60-63% of code-only cost | Lookup 60%, comprehension 63% | Confirmed |
| Comprehension: docs on disk -37% tokens but -18% cost; CLAUDE.md -5% tokens but -36% cost | 40,000 / 63,474 = -37%; 60,454 / 63,474 = -4.8%; costs -18% and -36% | Confirmed |
| Prices $2 / $4 / $0.20 / $10 per million fit all runs exactly | Max residual 2.8e-17 over 256 rows | Confirmed |
| hit@5 table | Recomputed from `retrieval_hits.jsonl`: BM25 6/12 and 7/12; nomic 9/12 and 8/12; mxbai 10/12 and 9/12; qwen3 8/12 and 10/12 | Confirmed |
| Per repo: CLAUDE.md -35% (JS), -52% (Py); index vs code +21% (JS), -25% (Py) | -35%, -52%; +21%, -25% | Confirmed |
| Break-even 37-50 lookups, 17-24 comprehension questions | $0.4787 and $0.6534 to write README + config (`gen_results.jsonl`) / $0.0130 and $0.0276 saved = about 37 to 50 lookups, 17 to 24 questions | Confirmed |
| Standing cost $0.0003 per cached turn, $0.006 per rewrite | 1,600 x $0.2/M = $0.00032; 1,600 x $4/M = $0.0064 | Confirmed arithmetic |
| "None of the 12 lookup answers appears in `llms-small.txt`" | The two digests are 838 and 813 bytes. Eleven lookups are absent. For M6 (four pyramid layers) the pyramid digest says "atomic records, topic tracks and profiles ... raw source", and all four of the question's grading regexes match it | Mostly confirmed; M6 is arguable. Conclusion unaffected: the file was opened in 1 of 32 runs |
| Model | `results.jsonl` records the alias `sonnet` for every row; the post names `claude-sonnet-5`. The exact id is not in the data | Unverified |

## 2. Contrasts the post does not print (computed here)

Same bootstrap. Question-level resampling only: it does not capture run-to-run noise.

| Contrast | Lookup (12 q) | Comprehension (4 q) | Reading |
|---|---|---|---|
| G vs B: CLAUDE.md loaded vs docs on disk | -41% [-54, -29] | -22% [-36, -3] | The cleanest test of "in context vs on disk": the docs are identical, only delivery differs |
| I vs G: llms files + pointer vs CLAUDE.md alone | +14% [-10, +40] | -12% [-24, -4] | llms files added nothing on lookups. The comprehension gain is unexplained (1 run read an llms file); treat as noise on 4 questions |
| H vs G: index added | +14% [-10, +45] | +4% [-10, +24] | Index added cost, or nothing |

Facts versus orientation. The grading patterns applied to each repo's `CLAUDE.md` at HEAD (unchanged since
2026-09-26) show six lookups fully answered there (P1, P2, P3, P5, M3, M6) and six not (P4, P6, M1, M2, M4, M5).

| Lookup group | A code only | B docs on disk | G CLAUDE.md loaded | G vs A |
|---|---|---|---|---|
| Answer in CLAUDE.md (6 q, 12 runs per cell) | $0.0277 | $0.0266 | $0.0158 | -43% |
| Answer not in CLAUDE.md (6 q) | $0.0308 | $0.0290 | $0.0168 | -45% |

The saving does not depend on the answer being in CLAUDE.md. The post's explanation fits: CLAUDE.md names
the files and roles, so the agent searches less. For option (b) this means file roles and entry points
carry as much value as constants.

Noise floor. Within a (question, condition) cell the two runs differ by a median 15% of their mean. Any
single-cell or single-repo difference under about 15 points is noise: condition C costs +50% in the JS
repo and -21% in the Python repo.

## 3. Limits

The post's own: two small repos (a few hundred KB, author-written, unusually well documented); one model;
two runs per cell; questions and key written by the author, most answers also in the docs; a CLAUDE.md that
carries the facts asked about; one index design (40-line chunks, top 5, 800 characters, `mxbai-embed-large`).

Found here:
- Condition A removed every `*.md` including CLAUDE.md, so "A vs G" mixes content with delivery. B vs G is the clean contrast.
- The tested llms files were tiny digests (838 and 813 bytes). The test is "pointer to a map", not "grep the facts file". `llms-facts.txt` (2.3 and 2.6 KB) answers 4 of 12 lookups by the grading patterns (P1, P5, M3, M6) and was never offered as the first stop.
- The CI resamples questions, not runs, and each comprehension number rests on 4 questions.
- Cost depends on the cache TTL. The fitted $4 write rate is the one-hour cache; a five-minute write is cheaper, which shrinks the "writes are 60% of cost" share.
- Not tested: large repos, other models, thin CLAUDE.md files, a facts-first pointer, indexes over corpora above a few hundred KB.

## 4. Readers with no repo versus agents with grep

| Reader | Has grep over the repo | llms files help? |
|---|---|---|
| Claude Code, Codex, any agent in a checkout | Yes | Not measured to help. Grep is the index. The facts belong in CLAUDE.md / AGENTS.md |
| Agent using web fetch or Firecrawl on a site | No | This is what llms files are for. Not measured. `https://llms-explorer.com/llms.txt` returns `content-type: text/markdown` and `x-markdown-tokens: 431` (HEAD, 2026-10-01), so a reader can price the fetch first |
| Chat model given one pasted file | No | Same. Paste `llms-small.txt` or a facts file that fits; `llms-full.txt` only if it fits |
| Agent with a corpus too big to grep | Partly | The index case. Not measured by the post; see its distiller measurement (248,761 tokens raw vs about 1,500 retrieved) |

A CLAUDE.md snippet cannot reach the second and third rows. For them the guidance has to live in the
published files and in on-demand skills such as `${HERMES_SKILL_DIR}/SKILL.md`.

## 5. Decision between (a), (b), (c)

- (a) Better guidance on which llms files to check. For repo agents the measured behavior is that the files
  are not opened even with a pointer (31 of 32 ignored it), and the measured sessions never read a category file.
  More text in CLAUDE.md is unlikely to change that and costs tokens on every turn. Guidance still has value
  for readers without a repo, and as a skill it costs nothing until loaded.
- (b) Highest-value facts into CLAUDE.md. This is the only delivery with a measured saving. The value is
  per repo: a file-role map, defaults, formulas, commands, gotchas, each with `path:line`, at or under 1,600 tokens.
  A global instruction file should carry the usage rules and a few size facts, not repo facts.
- (c) Both, in the narrow form above. Recommended. Ship (b) per repo first, starting with repos whose CLAUDE.md
  is thin (workflow only). Treat that as the test of the "thin CLAUDE.md saves less" hypothesis.

What would change the call: a rerun with an `llms-facts.txt` pointer (condition J below) that opens the
file in most runs and cuts cost; or a large-repo run where grep returns hundreds of hits.

## 6. A facts block for a repo's instruction file

The one delivery with a measured saving is facts in the instruction file that every session loads. A template for it, to fill in per repository. Keep the block under 1,600 tokens (estimate: characters / 4).

~~~markdown
## Key facts (verified YYYY-MM-DD; keep under 1,600 tokens; regenerate when llms-facts.txt changes)
Per-repo CLAUDE.md block of facts an agent would otherwise grep for, written as lines, never as pointers to files it must open:
- File roles: `<path>` — <role>; ...
- Defaults/constants: `<NAME>` = <value> (`<path>:<line>`)
- Exact formulas/contracts: <formula; header and value; error string>
- Commands: test `<cmd>` · run `<cmd>` · lint `<cmd>`
- Gotchas: <what fails and why; the fix>
Verify every line against source before committing it. A fact without a source `path:line` does not go in.
~~~

## 7. Cheap follow-up experiments (proposed, not run)

The harness costs about $0.02 to $0.07 per run, so one new condition over 16 questions x 2 reps is roughly $1.
Add to `run_matrix.py`:
- J: docs on disk + CLAUDE.md with a facts block generated from `llms-facts.txt` (block 3) vs G. Tests option (b) directly.
- K: llms files + a CLAUDE.md pointer to `llms-facts.txt` (not `llms-small.txt`) vs G. Tests option (a) properly.
- L: a thin CLAUDE.md (workflow only) vs G. Tests the thin-file hypothesis, and is the firecrawl case.
- Repeat at 4 reps per cell on a large repo (for example a second, larger repository) to test where grep stops being enough.

## 8. Reproduce

```
cd <llms-explorer repo>/research/token-cost-2026-09 && python3 analyze.py
```
