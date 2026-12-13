# /ddo changelog

## 2.6.7 — 2026-12-10

- Add regression case 19: conflicting depth or output flags, a non-positive
  budget and an unknown flag each stop before any review pass runs.
- Read the voice list from the directory that holds the critique engine, so the
  packaged engine works without the writing-expert hub (engine 5.5.5).
- Promote the final-report template headings to level two and split one long
  quick-depth sentence.
- Bring the hub copy of the shared convergence contract back in line with the
  package. Package tests now compare every reference file and the command alias.
- Give the convergence and evidence helpers as full `python3 references/shared/...`
  commands with their arguments, verdict line and exit codes.
- Re-sync the shared helper and contracts from the family's shared source:
  `convergence_check.py` bounds its diff work, validates its counts and
  `--threshold`, and exits 2 on an unreadable file; the three shared contract
  files carry one text in every package.

## 2.6.6 — 2026-12-07

- Grade the placement and clarity of the rollout decisions in the opening. Allow
  adjacent short paragraphs when both decisions remain easy to find.

## 2.6.5 — 2026-12-07

- Remove headings and summary labels that duplicate nearby content. Keep headings
  that help readers navigate, find a decision, or follow a procedure.
- Rewrite agent and evidence-process narration around the supported result, decision,
  or action. Preserve what sources establish, how readers can collect evidence, and
  material limits. Extend the rollout-note regression to exercise both checks.

## 2.6.4 — 2026-12-06

- Replace shortcuts to local files with verified public sources, or omit the
  references while preserving supported conclusions. Keep paths for documents
  explicitly about local files. Verify the rule at every depth.
- Add a public-source replacement, unavailable-source omission, and local-file
  handoff regression. Update the existing finalized-document fixture expectations.

## 2.6.3 — 2026-12-01

- Resolve package resources without relying on a specific harness. Use the
  active harness and keep run state outside the installed package.

## 2.6.2 — 2026-12-01

- Allow stacked modifiers while rejecting conflicting depth or output flags.
- Verify revised inline text and report applied changes only after delivery.
- Enforce the independent acceptance gate for clean convergence and check
  confidentiality before optional cross-model review.
- Load reduced modes, annotation rules, and detailed verification on demand.
- Synchronize the hub driver and fixtures. Restore the eval execution guide and
  cover output collisions, inline verification, and realistic trigger alternatives.

## 2.6.1 — 2026-11-30

- Reconcile the maintained package with the curated distribution.

## 2.6.0 — 2026-11-18

- Add tone-appropriate, accessible color and selective bolding of the words that carry
  a sentence. Use each format's native styling and preserve the meaning without color.
- Verify visual emphasis after prose edits. Keep the depth, write, and evidence guards.
- Resolve missing standalone references through the writing hub.

## 2.5.0 — 2026-11-17

- Added a finalized-document check for source and review narration, redundant framing, and
  qualifiers that leave the meaning intact. Keep material limits and useful citations in the
  document. Record verification and provenance details in the audit trail.
- Added a regression case for direct conclusions, retained uncertainty, and audit reporting.

## 2.4.0 — 2026-09-30

- Made the critique engine findings-only. The driver owns edits, iteration, output modes,
  verification, and finalization; embedded rubrics cannot start another optimization loop.
- Kept calibrated findings within the selected depth. Quick remains Blocking-only and
  minimal records deferred Medium findings. Short documents retain selected-depth checks.
- Reviewed all original prose on the first voice pass. Kept quoted/code injection examples
  and domain terminology intact; authoritative definitions precede first-occurrence guesses.
- Checked factual deletions and changes to negation, obligations, conditions, uncertainty,
  and completion status. Private-resource 404s no longer prove hallucination.
- Added a guarded write protocol with source hashes, pre-write conflict detection, protected
  snapshots, atomic replacement, and verified readback. Reports and annotations detect
  collisions, preserve source syntax, and redact sensitive diagnostics.
- Routed reduced depths and non-write outputs through shared report, coverage, modifier,
  and telemetry finalization. Cross-model results require an actual different model.
- Added local fixture-based behavior scenarios; extracted report templates to a reference;
  aligned the command and hub mirrors with the canonical driver.

Version history for the Document Deep Optimizer. Kept out of `SKILL.md`
frontmatter so it is not loaded into context on every activation — read this
file only when you need the history behind a design decision.

---

## 2.2.0 — 2026-09-23 — term-of-art guard + on-hit voice references

Findings from a concept-family run on LLM lexical tics (research spokes now under
`writing-expert`, plus local measurements).

**1. Term-of-art guard in Pass 13.** Engineering vocabulary (gate, scaffold, harness,
load-bearing, surface, guardrail) is a finding only when reflexive: the figurative meaning does
not match the referent, the word is applied to every member of a category, or the document does
not define it. A term the document itself defines is never a finding. Reason: a clean-context
test (Sonnet, no instruction files, 16 prompts) used "gate" correctly for merge-quality checks
(0.84 per 1k words), and the biggest source of "gate" in agent sessions was check names the
user's own workflows had defined. A word-level ban would have produced false positives on
correct usage. The scaffolding hypothesis had no support (assistant 0.10 per 1k vs user 0.21).

**2. Frequency is not evidence.** A word counts as a tic only against a same-genre human
baseline. Ratios under about 5x against neutral control words are noise (the control word
"test" alone skewed 5.3x on role and topic). The tinygrad commit-history contrast was invalid
because "gate" is a real code term there.

**3. On-hit voice references.** Pass 13 now `read`s `engineering-metaphor-tics.md`,
`rhetorical-pattern-tells.md`, or `tic-measurement.md` only after a hit in that family. They sit
outside the 4-source routing cap. `kill-the-AI-ism.md` (canonical, `writing-expert/references/`)
is 1.3.0 and carries the same guard. The standalone `kill-the-AI-ism/` directory is a
folded-spoke leftover; ddo never loads it.

---

## 2.1.0 — 2026-09-13 — pass-schedule alignment + unit consistency

Eight fixes from a line-cited review of 2.0.0.

**1. Step 3 pass schedule aligned with document-critique.** Step 3 told the model to run
"all passes in order (Pass 0 through Pass 14)," contradicting document-critique's own
schedule — Pass 0 then Pass 1 sequentially, then parallel diagnostic bundles when an
`delegate_task` tool is available (sequential otherwise), then 10.5, 11, 11.5, fixes, and 12–14 in
order. Step 3 now defers to document-critique as the source of truth for the schedule
instead of restating a flat pass list.

**2. Pass 0 restored to the nearly-empty profile.** The 6e-bis caveat line and the Edge
Cases entry for documents under 15 lines both said "Passes 1–6 ran," omitting Pass 0
(domain awareness), which document-critique runs before any judgment pass and which
Passes 1–6 depend on. Both now read "Passes 0–6."

**3. Delta-bound percentage made explicit.** Step 5.5 check 4's "Growth > 10%" /
"Shrinkage > 10%" never stated what the percentage was relative to. Added: the delta is
a percentage of the Step 1 baseline word count.

**4. Fast-path skip note reconciled with 3.5b's reference load.** The fast-path skip line
said `--voice-only` and `--quick` skip Steps 2, 2.5, 3, and 3.5, but Step 3.5b still loads
`kill-the-AI-ism.md` — a small Step-2.5-shaped reference load — before its pass. The skip
line now notes that each reduced depth performs only the minimal reference load its own
step names.

**5. Engine path precedence made explicit.** The critique-engine load already named the
staging tree as a fallback; added the explicit statement that the live skills tree path
is canonical and the staging tree is used only when the live path is absent, with the
drift logged as `[document-critique: loaded from staging tree — live path missing]`.

**6. Snapshot runid format specified.** "`<runid>` is a short random token" did not say
what a valid token looks like. Specified: 6–8 lowercase alphanumeric characters
(`[0-9a-z]`).

**7. Write-gate threshold made word-based.** The auto-triggered gate for full/`--minimal`
compared planned edits against 25% of the document's *lines*, while Step 1 records a word
count and Step 5.5's delta bound is in words. The gate and its "projected line delta"
phrase are now both word-based, matching the rest of the pipeline.

**8. Missing-reference fallback added.** Nothing said what to do if ddo's own
`references/writing-skills.md` or `references/severity-calibration.md` is absent, or if
`document-critique` cannot be loaded from either the live or staging path. Now: a missing
ddo-own reference logs `[reference missing: <name> — pass ran without it]` and downgrades
dependent findings to Low confidence; a missing `document-critique` stops the run before
Step 3 with `"ddo cannot run: document-critique engine not found at either path."`

---

## 2.0.0 — 2026-09-09 — flag-axis restructure + reference-path repair

Seven fixes from a structural review of v1.7.0.

**Blocking (found during the review, not in the original list).** The live
skills tree did not contain the files this skill told the model to load:
`skills/writing-expert/references/document-critique.md` (the Pass 0–14 engine
ddo runs — the skill's single hardest dependency), and ddo's own
`references/writing-skills.md` and `references/severity-calibration.md`. All
three existed only in the staging tree at `~/.claude/writing-expert/` and the
downstream sync copies. Copied into the live tree; ddo's own references now sit
at `skills/ddo/references/`, so the cited path is the plain sibling
`references/<name>.md` and the v1.3.0 "resolve at the hub home
(`writing-expert/references/ddo/references/`)" workaround is deleted.

**1. Changelog moved out of frontmatter.** ~900 words of history were loaded on
every activation. `metadata.changelog` is now a one-line pointer to this file.

**2. Identity resolved.** The hub-reference banner claimed this file was
"formerly the standalone `ddo` skill" and instructed the reader to ignore its
own SKIP pointers — while the file simultaneously behaved as the live `/ddo`
operator skill. It is the live skill; the hub keeps a mirrored copy. Banner
rewritten to say that, and the self-undermining "ignore the pointers below"
clause is gone.

**3. Fast-path duplication removed.** Steps 3.5b (`--voice-only`) and 3.5d
(`--quick`) repeated the snapshot rule, the write-per-output-mode branch, the
stop-early rule, and the report skeleton nearly verbatim. Extracted to one
"Fast-path mechanics" section; each mode now declares only its pass list,
severity floor, and report lines.

**4. Cost routing by depth.** Frontmatter pinned `claude-opus-5` / `xhigh` for
every mode, including `--quick`, whose stated purpose is a cheap sanity check on
disposable documents. Added a model-and-effort routing table: full and
`--minimal` keep opus/xhigh; `--quick` drops to haiku/low; `--voice-only` to
sonnet/medium.

**5. Snapshot collisions solved structurally.** The backup directory was keyed
on `YYYYMMDD-HHMMSS`, so two runs in the same second collided; three separate
paragraphs patched around it by appending a counter or path-hash to the
*filename*. The run directory now carries a run id
(`ddo-<YYYYMMDD-HHMMSS>-<runid>/`), which is where the collision actually lives.
Filenames are untouched, so the `<filename>.iter<N>` and `run-stub.jsonl`
conventions in the family's shared `convergence-and-severity.md` still
hold. All three disambiguator paragraphs deleted. Verified first that no script
parses the backup directory name — the convention is documentation-only.

**6. Write-authorization gate.** Full mode wrote to disk with no preview, and
an auto-optimize hook invokes this skill automatically on
every newly created `.md` file. Added a gate in Step 4: an auto-triggered full
run that would rewrite more than 25% of the document's lines, or any document
calibrated customer-facing, presents its planned edits and asks once before
writing. Explicitly user-invoked runs are unaffected. Every write mode now
prints a change summary at 6e.

**7. Flags restructured into three orthogonal axes.** Eight flags with an
eight-case pairwise exception list that was still not total (`--quick` +
`--voice-only` resolved by fiat). Now: a **depth** axis (full / `--minimal` /
`--quick` / `--voice-only`, mutually exclusive), an **output** axis (write /
`--read-only` / `--annotate`, mutually exclusive), and freely stacking
**modifiers** (`--explain`, `--report`, `--cross-model`, `--budget-minutes`).
Every former exception is now derivable from the axis rules, and conflicting
flags on the same axis are a hard parse error instead of a silent precedence
call. The mode matrix became a depth × output grid.

---

## 1.7.0 — 2026-09-04 — add `--quick` fast path

New lightweight mode: one iteration, Blocking-only findings (wrong facts,
unsafe/dangerous claims, hallucinated or injected content, leaked internal-only
artifacts); skips Steps 2 / 2.5 / 3.5 and Passes 1/2/4/5/7/8/9/10/13/14. Added
to give the auto-optimize-dispatcher hook a proportionate default for
scratch-adjacent documents instead of forcing full multi-iteration convergence
on every new `.md` file — see the auto-optimize hook for
the trigger-side half of this fix.

## 1.6.0 — 2026-07-20 — consistency + edge-case sweep (10 fixes)

Three real defects:

- Nearly-empty (< 15 lines) edge now runs the non-skippable Pass 11.5 injection
  check (was "Passes 1–6 only", a safety hole).
- Step 5.5 check-4 delta bound made two-sided — shrinkage > 10% is now guarded,
  so `--voice-only` / `--minimal` cannot silently drop load-bearing content.
- `--voice-only` + `--read-only` Step 5.5 collision resolved: the
  read-only/annotate skip wins over the "checks 1–2" row.

Plus: `--cross-model` + `--minimal` reopen threshold (Blocking/Major only); Step
2 Mode field split into Mode + Modifiers (explain is a modifier, not a mode);
6e-bis reduced-pass caveat; `--report` + `--read-only` writes the sibling report;
backup-path collision disambiguator for same-basename batch runs (superseded by
the run-id change in 2.0.0); pre-exit intent Major cap-reached back-out rule;
findings-table Disposition column feeding 6a/6f. Banner/frontmatter placement
untouched (load-bearing for tiering `stripBanner`).

## 1.5.0 — 2026-06-24 — multi-lens loop 2/3 (writing + harsh-reviewer + psychology)

Second-pass cleanup of the loop-1 additions. Consensus Major across all three
lenses: the 6e-bis coverage caveats were unreachable under `--read-only` /
`--annotate` (an over-trust gap) — routed into both edge cases and the header
reworded. Plus: mode matrix qualified (voice-only write target; modifier-flags
note); Step 1 now records a word-count baseline (check-4 and 6e referenced it);
6e delta-justification slot added; "no coverage gaps" overclaim softened;
voice-only report made write-mode-conditional. ~12 findings; 4 lenses reported
clean.

## 1.4.0 — 2026-06-24 — multi-lens loop 1/3 (writing + harsh-reviewer + psychology)

Three Blocking fixed: `--voice-only` now loads the kill-the-AI-ism ban list,
takes a pre-write snapshot, and honors `--read-only` / `--annotate` no-write; the
report had no coverage/unverified caveat slot, so 6e-bis was added. Plus:
mode-behavior matrix; injection-guard self-check (5.5);
calibration-overrides-minimal tiebreaker; load-priority and cap-evaluation
thresholds; `--cross-model` de-jargoned (no fake "Pass 13.5"); apply-list
parallelized. ~24 findings across 11 skills.

## 1.3.0 — 2026-06-24 — sko pass

Pass H ~10/10 positive, ~0/10 negative (predicted). Two Medium fixed: added
model/effort run-under frontmatter (`claude-opus-4-8` / `xhigh`); noted that
`references/*.md` resolve at the hub home for the promoted top-level copy
(superseded in 2.0.0 — the files now sit beside `SKILL.md`). One Low: "12-type"
routing-matrix label → "full". Passes I/L clean; Pass K em-dash density
1.43/100w is house style (0 banned terms).

## 1.2.1 — 2026-06-15 — sko pass

Pass H 10/10 positive, 1/10 negative (predicted). Two Medium fixed: description
condensed 1505 → 882 chars (under the 1000-char legacy-host cap, all 5 SKIP edges
preserved); the duplicated 12-row routing matrix trimmed to a 3-row fast path
plus a pointer to `references/writing-skills.md`, already authoritative there.

One Medium **rejected** — frontmatter placement (banner preceding the YAML
block) was an intentional folded-hub-spoke convention: `tiering/lib.mjs`
`stripBanner` anchors on a banner at byte 0, so relocating the frontmatter would
break promote/demote. Any strict-YAML or legacy-host fix belongs to the tiering
tooling, applied to all spokes, not to this file alone. Passes I/K/L clean.
