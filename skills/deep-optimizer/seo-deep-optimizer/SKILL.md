---
name: seo-deep-optimizer
description: "Audit and improve a website's organic search performance, one evidence-based pass per SEO method, with verified repairs."
version: "1.0.0"
author: LLMS-Explorer Contributors
license: MIT
platforms: [macos, linux]
tags: [seo, audit]
---

# Deep SEO Optimizer

`${HERMES_SKILL_DIR}` is this skill's own directory. Hermes fills it in when it loads this file, and not in the guides under `references/`: there it means the same directory.

## Triggers and scope

Audit and improve a website's organic search performance with one evidence-based pass per SEO evaluation method. Repair confirmed Medium-or-higher findings in authorized source, verify each repair, and repeat to scoped convergence. TRIGGER: "run the deep SEO optimizer", "audit and fix this site's SEO", organic search discoverability, measurement or release regressions across a site. SKIP: an explanation or a single property diagnosis; one page's on-page check → firecrawl-seo-audit; AI-answer citation tactics → misc-catch-all (references/generative-engine-optimization/generative-engine-optimization.md); paid search; standalone visual review → design-deep-optimizer; interface repair → ui-deep-optimizer; whole-product review → application-deep-optimizer.

Use it for:

- Run the deep SEO optimizer on this website
- Audit and fix our site's organic search problems in source until no Medium findings remain
- Find and repair crawl, index, canonical and sitemap regressions after our migration
- Do a read-only organic search audit of this site and change nothing
- Resume the SEO optimizer from its ledger and get a current clean sweep

**Run in the active harness.** Invoke this skill by name or load its pinned guide.
Resolve helper scripts and references relative to the loaded package. A slash
alias is shorthand where the harness supports it. Use its native tools, or run
review passes sequentially when delegation is unavailable or unauthorized.
Use the active model and record any explicitly selected override. When an optional integration is missing,
record the affected check as unavailable and preserve its evidence requirements.

Improve organic search eligibility, discovery, presentation, measurement and
landing-page usefulness for the site and platforms in scope. Judge defects
against owner intent, readable policy and observed evidence.

Use `$seo-deep-optimizer <site URL or source path>` with optional `--read-only`,
`--scope=<hosts, templates, markets or search surfaces>`, `--max-iter=N`
(default 5 complete sweeps), `--budget-minutes=N` (optional), or
`--resume=<ledger>`. These options guide the agent workflow. The bundled Python
tool reads the catalog and verifies ledgers. It performs no website edits.

Read [the run contract](references/run-contract.md). Load the applicable
families from [the method catalog](references/methods.json). Use
`python3 ${HERMES_SKILL_DIR}/scripts/seo_check.py catalog --family C` for a bounded family
(`${HERMES_SKILL_DIR}` is this skill's folder; the tool finds its catalog there and runs from any directory),
or omit `--family` for the full inventory. The catalog has one distinct pass
per method, each with a Medium trigger, owned repair, acceptance test and
primary-source links. Each named field and engine method needs its own evidence.

## Look for llms files first

Before reading the site's source repository or docs site raw, look for its llms files and open them by size. If you have the repo, step 4 sets the order.
1. Locate the subject's `llms.txt` and any relevant documentation index.
2. Run `wc -c` first (or read `x-markdown-tokens` on a remote). Read a file whole only when it fits. Otherwise search it.
3. Use `llms-facts.txt` and `llms-sitemap.txt` for lookups. Treat `llms-small.txt` as a map, not a fact store.
4. If you have the repo, grep the code before you open an llms file. The code is the authority. Use maps to find the right file and verify every fact against its `path:line`.
5. Index and llms hits are leads. Confirm them with Read before you act.

## When not to use

- A conceptual SEO question or a diagnosis of one Search Console property: answer directly, with no edits.
- One page's titles, headings or markup: `firecrawl-seo-audit`.
- Getting content cited by AI answer engines: `misc-catch-all` (`references/generative-engine-optimization/generative-engine-optimization.md`).
- Paid search: not covered here. A visual-only review: `design-deep-optimizer`.
- A whole interface or product rather than its search presence: `ui-deep-optimizer`, `application-deep-optimizer`.

## Establish scope and evidence

Find the authoritative site source, expected search policy, checked environment,
approved hosts and a representative URL census. Record intended indexable,
alternate, excluded, retired and private examples, including relevant templates,
markets and devices. Derive the plan from actual routes and capabilities. Every
catalog entry gets a row. Core checks run in every scope. Use `N_A` for an
optional feature verified absent, and `OUT_OF_SCOPE` for an explicit exclusion
frozen before repairs. Use `UNAVAILABLE` or `PARTIAL` for missing prerequisites.

Apply fixes by default when the request establishes authority to edit the source.
Use one diagnostic sweep for a public URL without an editable source or an
explicit read-only audit. Perform independent work when evidence is unavailable
for other passes. Distinguish raw HTML, rendered DOM, deployment response,
search-engine index state, field measurements and business outcomes.

## Run each pass and repair in place

1. For each applicable method, read its current evidence and identify exact
   affected URLs or cohorts. Record sample bounds, source/config locator,
   observed behavior, acceptance test and severity. Deduplicate root causes by
   stable finding ID and retain all affected method IDs.
2. Fix every corroborated Critical, High or Medium finding as it is encountered
   in an editable scope. Snapshot relevant source and record the original
   reproduction before mutation. Edit the authoritative template, configuration,
   content, data or measurement source that owns the problem.
3. Rerun the same test against the revised source and rendered or served output
   as applicable. Check an affected case and a protected negative control.
   Keep a fix open when verification fails. Invalidate dependent passes after
   every accepted change. Retain fixed, blocked and Low/Nit rows in the ledger.
4. Repeat the passes after edits until a full no-edit sweep covers the frozen scope
   at one current fingerprint, with zero open Critical/High/Medium findings.
   Obtain a fresh independent re-audit before reporting `CLEAN`. A corroborated
   new finding goes back into the loop within the sweep budget.

## Report the observed result

Use the shared optimizer severity ladder and the stopping rules in
[the run contract](references/run-contract.md). Give one row per evaluation,
the current evidence and source identity, fixes and verification, residual
findings, search/field follow-up and the precise stopping reason. Report the
coverage you actually observed. Search eligibility, search appearance, traffic
and conversion outcomes each require their own evidence.

## Outside this pack

This guide names skills and tools that this pack does not ship. Each one is optional. When it is not installed, do that part of the work yourself with the tools you have, or tell the person that it is out of scope. Do not stop because it is missing.

- Skills: `firecrawl-seo-audit`, `misc-catch-all`.
