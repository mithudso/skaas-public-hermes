---
name: llms-usage-guidance
description: "Rules for using llms files and search indexes, and for where project facts should live to cut cost. Use before opening a large llms.txt."
version: "1.2.2"
author: LLMS-Explorer Contributors
license: MIT
tags: [llms-txt, cost]
---

# llms usage guidance

`${HERMES_SKILL_DIR}` is this skill's own directory. Hermes fills it in when it loads this file, and not in the guides under `references/`: there it means the same directory.

## Triggers and scope

Evidence-based rules for USING llms files (llms.txt, llms-small.txt, llms-full.txt, llms-facts.txt) and search indexes, and for where project facts should live so they cut cost. Source: a 256-run agent measurement (llms-explorer, 2026-09-27), re-verified against its raw results. Facts loaded into context via CLAUDE.md cut cost 34-44%; llms files on disk were opened once in 256 runs and saved nothing; indexes did not pay on small repos. TRIGGER: deciding whether or which llms file to open first; about to Read a large llms*.txt or *_llms.md; fetching a site's llms.txt with no local repo; choosing between llms files, CLAUDE.md / AGENTS.md or an index for project facts; asked to write or trim a CLAUDE.md or AGENTS.md facts block; asked whether llms files or indexes are worth building. SKIP: generating or auditing llms files -> llms-txt-tooling / llms-deep-optimizer; running semantic search -> local-semantic-search; memory stores -> memory-to-llms-txt.

An agent that has the repo greps it, and a file it never opens saves nothing. Facts already
in context are the only measured saving. Pick the path by reader, size the file before
opening it, and keep new material out of the conversation.

The numbers in this skill come from runs on Claude Code. Hermes loads the project's `AGENTS.md` into every session the same way, but the result was not re-measured on Hermes.

## 1. Pick the path by reader

| Reader | Do this | Evidence |
|---|---|---|
| Agent with a repo and Grep/Read | search and read the code and docs. Do not open an llms file as a first move. Facts that matter belong in the instruction file your harness loads every session (`AGENTS.md` in Hermes; the measurement used `CLAUDE.md` in Claude Code). | Measured: 1 llms read in 256 runs; 0 of 32 without a pointer; 1 of 32 with an explicit pointer |
| Agent or chat model with no repo (web fetch, one pasted file) | Fetch `/llms.txt`, check its size, follow only the 1-3 links the question needs. Use `llms-small.txt` when context is tight. Use `llms-full.txt` only if it fits. | Not measured. It is the files' stated purpose; the blog says so. |
| Agent memory (decisions, lessons, risks, session history) | Query the configured project memory and tracking (see section 3). | Not measured by the blog |
| Corpus too big to grep (docset, mirror) | Use any local keyword or semantic index. | Not measured by the blog; its index was tested only on two repos of a few hundred KB |

## 2. If you must open an llms file

1. Size first. Local: `wc -c <file>`. Remote: `curl -sI <url>` and read `x-markdown-tokens`
   (verified on `https://llms-explorer.com/llms.txt`, 431 tokens, 2026-10-01). Tokens are about bytes / 4.
2. `llms-facts.txt`: grep it for the term. One sourced fact per line. Never Read it whole when large.
3. `llms.txt`: the index. Read it when under about 5k tokens, then fetch only the page you need.
4. `llms-small.txt`: a map, not a fact store. The two blog repos' digests were 813 and 838 bytes
   and held none of the 12 lookup answers. Check the size anyway: a large corpus's `llms-small.txt` can be tens of KB.
5. `llms-full.txt`: search it. Read it whole only when the size check says it fits.
6. `llms-sitemap.txt` (format v3, replaces `llms-filemap.txt`): every page or file, then `## Resources`. Grep it to find which file to open. A subject small enough for one file (at most 32,000 bytes) has no siblings: its `llms.txt` holds `## Facts`, `## Sitemap` and `## Resources` inline, so read it whole after the size check. Spec: `references/llms-family-format.md` of the `llms-txt-tooling` skill.

## 3. Agent memory

Use the configured project’s memory recall and tracking tools for decisions,
risks and open work. When SKaaS is available, read the scoped excerpts and confirm
their applicable source and revision. Follow the project’s current authority and
privacy rules. Record missing history as an evidence gap.

## 4. Where facts should live (authoring)

- Put defaults, file roles, exact formulas, commands and gotchas, each with a source `path:line`,
  in the repo's `AGENTS.md` (`CLAUDE.md` in Claude Code). Keep the block at or under 1,600 tokens (the size
  measured). Generate it from `llms-facts.txt`, then verify each line against source.
- Lead that block with corrections of common wrong beliefs (`Misbelief: X. Actually: Y`). A
  model gets these wrong from its own prior, so they save the most per token. Every
  llms-writing skill writes them to `llms-facts.txt`; copy them into that block first. Controversies and open questions stay in the llms files: they are not answers.
- Keep llms files for readers without the repo, and serve them with a token-count header.
- Build an index when the corpus outgrows grep, not by default. Below a few hundred KB it added
  tool definitions and result payloads, and once returned a confident wrong neighbor.
- A thin `AGENTS.md` (workflow only, no facts) is expected to save less. Untested.

## 5. Cost arithmetic

Rates the blog fitted exactly to all 256 runs (residual 3e-17): $2 input, $4 cache write, $0.20
cache read, $10 output per million tokens, one-hour cache. Check the rates for the model in use.
- Reading a file of N tokens costs about N x $4/M once, then N x $0.20/M on every later turn.
- A 1,600-token CLAUDE.md costs $0.0003 per cached turn and $0.006 per cache rewrite.
- Mean lookup was $0.029 with code only and $0.016 with CLAUDE.md loaded. One 20k-token read costs
  $0.08, about three code-only lookups.
- Watch cache-write tokens, not total tokens: they were 60-63% of code-only cost.

## 6. Limits of the evidence

Two small, well-documented repos by the author; one model; two runs per cell; author-written
questions; a CLAUDE.md that held the answers. Transfer to large repos, other models and thin
CLAUDE.md files is untested. Details, the verification table, the a/b/c decision and a draft
CLAUDE.md snippet are in `references/evaluation.md`.

## Outside this pack

This guide names skills and tools that this pack does not ship. Each one is optional. When it is not installed, do that part of the work yourself with the tools you have, or tell the person that it is out of scope. Do not stop because it is missing.

- Skills: `local-semantic-search`, `prompt-cost-estimator`.
